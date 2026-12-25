"""Execution environments.

Every environment exposes the same paths, so task scripts work unchanged in both:

    /app            the codebase the agent works on (APP_DIR)
    /tests          hidden verifier, copied in only after the agent finishes (TESTS_DIR)
    /solution       a fix script being applied during validation (SOLUTION_DIR)
    /logs/verifier  verifier output: reward.txt and results.json (LOGS_DIR)

DockerEnv is the real backend: no network (unless an external task needs it), capped memory/CPU/pids, fresh container per attempt.
LocalEnv runs on the host in a temp directory (network-isolated with unshare when possible).
It exists only for fast task development and CI without Docker; never run agents with it.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import uuid
from dataclasses import dataclass
from pathlib import Path

from .task import Task

PATHS = {"APP_DIR": "/app", "TESTS_DIR": "/tests", "SOLUTION_DIR": "/solution", "LOGS_DIR": "/logs/verifier"}


@dataclass
class ExecResult:
    returncode: int
    output: str
    timed_out: bool = False


class Environment:
    task: Task
    base: str = ""  # the commit /app started from; empty for external tasks without one
    user: str = ""  # who commands run as; empty for root. Set while an agent works, if the task asks for it

    def exec(self, command: str, timeout: int = 120) -> ExecResult: ...
    def copy_in(self, src: Path, dst: str) -> None: ...
    def copy_out(self, path: str, dst: Path) -> None: ...
    def read_text(self, path: str) -> str | None: ...
    def stop(self) -> None: ...

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self.stop()


def _run(cmd: list[str], timeout: int, **kw) -> ExecResult:
    try:
        p = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=timeout,
                           text=True, encoding="utf-8", errors="replace", **kw)
        return ExecResult(p.returncode, p.stdout)
    except subprocess.TimeoutExpired as e:
        out = e.output.decode("utf-8", "replace") if isinstance(e.output, bytes) else (e.output or "")
        return ExecResult(124, out + f"\n[timed out after {timeout}s]", timed_out=True)


def start_live(env: Environment) -> None:
    """Start what a live task keeps running from before the agent starts until after grading."""
    r = env.exec(env.task.meta["live"], timeout=300)
    if r.returncode:
        env.stop()
        raise RuntimeError(f"the live network did not start: {r.output[-1000:]}")


# ---------------------------------------------------------------- local

def _can_unshare() -> bool:
    if os.geteuid() != 0 or not shutil.which("unshare"):
        return False
    return subprocess.run(["unshare", "-n", "true"], capture_output=True).returncode == 0


# Runs inside the new network namespace: bring loopback up (as Docker's --network none does),
# then exec the real command. Uses ioctl so no `ip` binary is needed.
_LO_UP = (
    "import fcntl,os,socket,struct,sys\n"
    "s=socket.socket(socket.AF_INET,socket.SOCK_DGRAM)\n"
    "f=struct.unpack('16sh',fcntl.ioctl(s,0x8913,struct.pack('16sh',b'lo',0)))[1]\n"
    "fcntl.ioctl(s,0x8914,struct.pack('16sh',b'lo',f|1))\n"
    "os.execvp(sys.argv[1],sys.argv[1:])\n"
)


class LocalEnv(Environment):
    def __init__(self, task: Task):
        self.task = task
        self.root = Path(tempfile.mkdtemp(prefix=f"km-{task.id}-"))
        self.dirs = {k: self.root / v.lstrip("/") for k, v in PATHS.items()}
        for d in self.dirs.values():
            d.mkdir(parents=True, exist_ok=True)
        shutil.copytree(task.root / "environment" / "app", self.dirs["APP_DIR"], dirs_exist_ok=True)
        # The baseline commit every task image makes, so grading can diff against it here too.
        subprocess.run("[ -d .git ] || { git init -q && git add -A && "
                       "git -c user.email=kernelmind@local -c user.name=kernelmind commit -qm baseline; }",
                       shell=True, cwd=self.dirs["APP_DIR"], check=True, capture_output=True)
        self.base = subprocess.run(["git", "rev-parse", "HEAD"], cwd=self.dirs["APP_DIR"], capture_output=True,
                                   text=True).stdout.strip()
        self.prefix = ["unshare", "-n", "--", sys.executable, "-c", _LO_UP] if _can_unshare() else []
        self.live = {}
        if task.meta.get("live"):
            lab = task.root / "environment" / "netlab"
            self.live = {"LAB_DIR": str(lab), "LAB_STATE": str(self.root / "state"),
                         "LAB_SOCK": str(self.root / "netlab.sock"), "NETLAB": str(lab / "netlab")}
            start_live(self)

    def _host(self, path: str) -> Path:
        for key, mount in PATHS.items():
            if path == mount or path.startswith(mount + "/"):
                return self.dirs[key] / path[len(mount):].lstrip("/")
        raise ValueError(f"LocalEnv only maps {sorted(PATHS.values())}, not {path}")

    def exec(self, command: str, timeout: int = 120) -> ExecResult:
        env = {**os.environ, **{k: str(v) for k, v in self.dirs.items()}, "HOME": str(self.root), **self.live}
        return _run([*self.prefix, "bash", "-c", command], timeout, cwd=self.dirs["APP_DIR"], env=env)

    def copy_in(self, src: Path, dst: str) -> None:
        shutil.copytree(src, self._host(dst), dirs_exist_ok=True)

    def copy_out(self, path: str, dst: Path) -> None:
        shutil.copyfile(self._host(path), dst)

    def read_text(self, path: str) -> str | None:
        p = self._host(path)
        return p.read_text(errors="replace") if p.exists() else None

    def stop(self) -> None:
        if self.live and (pid := self.root / "state/serve.pid").exists():
            subprocess.run(["pkill", "-9", "-s", pid.read_text().strip()])  # the lab runs in a session of its own
        shutil.rmtree(self.root, ignore_errors=True)


# ---------------------------------------------------------------- docker

def _context_hash(path: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(path.rglob("*")):
        if p.is_file() and "__pycache__" not in p.parts:
            h.update(str(p.relative_to(path)).encode())
            h.update(p.read_bytes())
    return h.hexdigest()[:12]


def build_image(task: Task) -> str:
    context = task.root / "environment"
    tag = f"kernelmind/{task.id}:{_context_hash(context)}"
    if subprocess.run(["docker", "image", "inspect", tag], capture_output=True).returncode == 0:
        return tag
    cmd = ["docker", "build", "-q", "-t", tag]
    if base := os.environ.get("KM_BASE_IMAGE"):  # offline development only
        cmd += ["--build-arg", f"BASE_IMAGE={base}"]
    for _ in range(2):  # one retry: registry pulls fail transiently
        r = _run([*cmd, str(context)], timeout=1800)
        if not r.returncode:
            break
    if r.returncode and (pre := task.meta.get("prebuilt_image")):
        # The source build can rot (e.g. it clones a repository that no longer exists); the task's own
        # harness runs this published image, so fall back to it.
        if not _run(["docker", "pull", "-q", pre], timeout=1800).returncode:
            return pre
    if r.returncode:
        raise RuntimeError(f"docker build failed for {task.id}:\n{r.output[-3000:]}")
    return tag


class DockerEnv(Environment):
    def __init__(self, task: Task):
        self.task = task
        self.image = build_image(task)
        self.name = f"km-{task.id}-{uuid.uuid4().hex[:8]}"
        d = task.docker
        # --init: without it nobody reaps what an agent's background jobs leave behind, until the pids limit is reached
        cmd = ["docker", "run", "-d", "--init", "--name", self.name, "--network", d.get("network", "none"),
               "--memory", d["memory"], "--cpus", str(d["cpus"]), "--pids-limit", "2048"]
        if not task.meta.get("external"):  # audited tasks may need su/sudo, as under their own harness
            cmd += ["--security-opt", "no-new-privileges"]
        for cap in d["cap_add"]:
            cmd += ["--cap-add", cap]
        r = _run([*cmd, self.image, "sleep", "infinity"], timeout=120)
        if r.returncode:
            raise RuntimeError(f"docker run failed: {r.output}")
        self.exec("mkdir -p " + " ".join(PATHS.values()))
        r = self.exec('git -C "$APP_DIR" rev-parse HEAD 2>/dev/null')
        self.base = r.output.strip() if r.returncode == 0 else ""
        if task.meta.get("live"):
            start_live(self)
        if task.meta.get("external") and "tmux" in (task.root / "solution" / "solve.sh").read_text():
            # Harbor runs agents inside tmux, so tasks may assume it exists; best effort.
            self.exec("command -v tmux >/dev/null || (apt-get update -qq && apt-get install -y -qq tmux) >/dev/null 2>&1",
                      timeout=300)

    def exec(self, command: str, timeout: int = 120) -> ExecResult:
        envs = [x for k, v in PATHS.items() for x in ("-e", f"{k}={v}")]
        # External tasks run in their image's WORKDIR, as under their own harness; KernelMind's in /app.
        wd = [] if self.task.meta.get("external") else ["-w", "/app"]
        who = ["-u", self.user] if self.user else []
        return _run(["docker", "exec", *who, *wd, *envs, self.name, "bash", "-c", command], timeout)

    def copy_in(self, src: Path, dst: str) -> None:
        self.exec(f"mkdir -p {dst}")
        r = _run(["docker", "cp", f"{src}/.", f"{self.name}:{dst}"], timeout=300)
        if r.returncode:
            raise RuntimeError(f"docker cp failed: {r.output}")

    def copy_out(self, path: str, dst: Path) -> None:
        r = _run(["docker", "cp", f"{self.name}:{path}", str(dst)], timeout=300)
        if r.returncode:
            raise RuntimeError(f"docker cp failed: {r.output}")

    def read_text(self, path: str) -> str | None:
        r = _run(["docker", "exec", self.name, "cat", path], timeout=60)
        return r.output if r.returncode == 0 else None

    def stop(self) -> None:
        subprocess.run(["docker", "rm", "-f", self.name], capture_output=True)


BACKENDS = {"docker": DockerEnv, "local": LocalEnv}


def make_env(task: Task, backend: str) -> Environment:
    return BACKENDS[backend](task)
