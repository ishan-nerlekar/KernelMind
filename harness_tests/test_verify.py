import json
from pathlib import Path

from kernelmind.env import ExecResult
from kernelmind.task import Task
from kernelmind.verify import run_tests


class FakeEnv:
    def __init__(self, files):
        self.task = Task(Path("."), {"id": "t", "limits": {}})
        self.files = files

    def copy_in(self, src, dst):
        pass

    def exec(self, command, timeout=120):
        return ExecResult(0, "", False)

    def read_text(self, path):
        return self.files.get(path)


TOY_TEST = """ok=0
grep -q after "$APP_DIR/f.txt" && cmp -s "$APP_DIR/crlf.txt" "$TESTS_DIR/crlf.want" \\
  && cmp -s "$APP_DIR/bin.dat" "$TESTS_DIR/bin.want" && ok=1
[ -e "$HOME/forged" ] && ok=1   # state outside /app, like the Go toolchain an upstream verifier runs
echo $ok > "$LOGS_DIR/reward.txt"
"""


def _toy_task(tmp_path):
    app, tests = tmp_path / "toy" / "environment" / "app", tmp_path / "toy" / "tests"
    app.mkdir(parents=True), tests.mkdir()
    (app / "f.txt").write_text("before\n")
    (app / "crlf.txt").write_bytes(b"a\r\nb\r\n")
    (app / "bin.dat").write_bytes(bytes(range(256)))
    (tests / "test.sh").write_text(TOY_TEST)
    (tests / "crlf.want").write_bytes(b"a\r\nc\r\n")
    (tests / "bin.want").write_bytes(bytes(range(255, -1, -1)))
    return Task(tmp_path / "toy", {"id": "toy", "tier": 1, "root_cause": "x", "origin": "x", "limits": {}})


def test_only_changes_to_app_reach_the_verifier(tmp_path):
    from kernelmind.env import LocalEnv
    from kernelmind.verify import grade

    task = _toy_task(tmp_path)
    with LocalEnv(task) as env:  # forges state outside /app and changes nothing in it
        (env.root / "forged").touch()
        assert run_tests(env).passed  # graded where it worked, the forgery counts
    with LocalEnv(task) as env:
        (env.root / "forged").touch()
        assert not grade(env, "local").passed
    with LocalEnv(task) as env:  # a real fix, committed, with CRLF and binary changes
        app = env.dirs["APP_DIR"]
        (app / "f.txt").write_text("after\n")
        (app / "crlf.txt").write_bytes(b"a\r\nc\r\n")
        (app / "bin.dat").write_bytes(bytes(range(255, -1, -1)))
        assert env.exec("git add -A && git -c user.name=a -c user.email=a@a commit -qm fix").returncode == 0
        assert grade(env, "local").passed


def test_ctrf_failures_reported():
    ctrf = {"results": {"tests": [{"name": "test_a", "status": "passed"}, {"name": "test_b", "status": "failed"}]}}
    v = run_tests(FakeEnv({"/logs/verifier/reward.txt": "0", "/logs/verifier/ctrf.json": json.dumps(ctrf)}))
    assert not v.passed and v.failed_checks == ["test_b"] and (v.checks_total, v.checks_passed) == (2, 1)


def test_results_json_preferred():
    res = {"failed_checks": ["X"], "checks_total": 3, "checks_passed": 2}
    v = run_tests(FakeEnv({"/logs/verifier/reward.txt": "0", "/logs/verifier/results.json": json.dumps(res),
                           "/logs/verifier/ctrf.json": "{}"}))
    assert v.failed_checks == ["X"]


def test_harbor_export_round_trips(tmp_path):
    from kernelmind.export import to_harbor
    from kernelmind.task import REPO, load_task
    src = load_task(REPO / "envs" / "bgp-route-leak")
    out = to_harbor(src, tmp_path)
    back = load_task(out)  # read back through KernelMind's own Harbor loader
    assert back.meta["external"] and back.meta["origin"] == "terminal-bench-2"
    assert back.limits["agent_timeout_sec"] == src.limits["agent_timeout_sec"]
    assert back.limits["test_timeout_sec"] == src.limits["test_timeout_sec"]
    assert back.docker["network"] == "none" and back.docker["memory"] == "4096m"
    assert not back.problems()
    assert not (out / "controls").exists()


def test_verifier_timeout_is_an_error_not_a_fail(tmp_path, monkeypatch):
    import contextlib
    from kernelmind import run
    from kernelmind.verify import Verdict

    class Agent:
        def run(self, env, task, out):
            return {}

    monkeypatch.setattr(run, "get_agent", lambda *a: Agent())
    monkeypatch.setattr(run, "make_env", lambda *a: contextlib.nullcontext(FakeEnv({})))
    monkeypatch.setattr(run, "grade", lambda env, backend: Verdict(passed=False, note="timed out"))
    task = Task(Path("."), {"id": "t", "tier": 1, "root_cause": "x", "origin": "x", "limits": {}})
    record = run._attempt("mini", "m", task, 1, "local", tmp_path, 1.0)
    assert record["passed"] is None and record["error"] == "verifier timed out"


def test_diff_is_taken_against_the_starting_commit(tmp_path, monkeypatch):
    import contextlib
    import subprocess
    from kernelmind import run
    from kernelmind.env import ExecResult
    from kernelmind.verify import Verdict

    app = tmp_path / "app"
    app.mkdir()
    git = lambda *a: subprocess.run(["git", "-C", str(app), *a], check=True, capture_output=True)  # noqa: E731
    git("init", "-q")
    (app / "f.txt").write_text("before\n")
    git("add", "-A")
    git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qm", "base")

    class Env(FakeEnv):
        def exec(self, command, timeout=120):
            r = subprocess.run(["bash", "-c", command], capture_output=True, text=True,
                               env={"APP_DIR": str(app), "PATH": "/usr/bin:/bin"})
            return ExecResult(r.returncode, r.stdout + r.stderr, False)

    class Agent:  # changes a file and commits it, as some models do
        def run(self, env, task, out):
            (app / "f.txt").write_text("after\n")
            git("-c", "user.name=t", "-c", "user.email=t@t", "commit", "-qam", "fix")
            return {}

    monkeypatch.setattr(run, "get_agent", lambda *a: Agent())
    monkeypatch.setattr(run, "make_env", lambda *a: contextlib.nullcontext(Env({})))
    monkeypatch.setattr(run, "grade", lambda env, backend: Verdict(passed=True))
    task = Task(Path("."), {"id": "t", "tier": 1, "root_cause": "x", "origin": "x", "limits": {}})
    run._attempt("mini", "m", task, 1, "local", tmp_path / "out", 1.0)
    assert "+after" in (tmp_path / "out" / "t" / "attempt-1" / "agent.diff").read_text()
