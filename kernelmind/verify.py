"""Apply fixes and run a task's hidden verifier inside an environment."""
from __future__ import annotations

import json
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .env import Environment, make_env
from .task import Fix


@dataclass
class Verdict:
    passed: bool
    failed_checks: list[str] = field(default_factory=list)
    checks_total: int | None = None
    checks_passed: int | None = None
    note: str = ""

    def to_dict(self) -> dict:
        return asdict(self)


def apply_fix(env: Environment, fix: Fix, timeout: int = 300) -> None:
    env.copy_in(fix.path, "/solution")
    r = env.exec('bash "$SOLUTION_DIR/solve.sh"', timeout=timeout)
    if r.returncode:
        raise RuntimeError(f"{fix.kind} '{fix.name}' solve.sh failed:\n{r.output[-2000:]}")
    env.exec('rm -rf "$SOLUTION_DIR"/*')


def grade(env: Environment, backend: str) -> Verdict:
    """Run the hidden tests on the work done in env.

    Own tasks: only the changes to /app count. They go as one git diff into a fresh environment from the same
    image, so nothing else changed where the agent worked (the Go toolchain, a process left running, a file outside
    /app) reaches the verifier. External (Terminal-Bench) tasks are graded where the agent worked, as their own
    harness does: their verifiers often check state outside /app. Live tasks too: what happened to the running network
    is graded, and it and its recording belong to root while the agent works as another user.
    """
    if env.task.meta.get("external") or env.task.meta.get("live"):
        return run_tests(env)
    if not env.base:
        raise RuntimeError("/app has no baseline commit to diff against")
    with make_env(env.task, backend) as fresh, tempfile.TemporaryDirectory() as tmp:
        r = env.exec(f'git -C "$APP_DIR" add -A && git -C "$APP_DIR" diff --cached --binary {env.base} '
                     '> "$LOGS_DIR/agent.diff"')
        if r.returncode:
            raise RuntimeError(f"could not record the changes to /app: {r.output[-500:]}")
        diff = Path(tmp) / "agent.diff"
        env.copy_out("/logs/verifier/agent.diff", diff)  # as a file: text mode would turn CRLF into LF
        if diff.stat().st_size:
            fresh.copy_in(Path(tmp), "/solution")
            r = fresh.exec('git -C "$APP_DIR" apply --binary "$SOLUTION_DIR/agent.diff" && rm -rf "$SOLUTION_DIR"/*')
            if r.returncode:
                raise RuntimeError(f"the changes to /app do not apply to a fresh copy: {r.output[-500:]}")
        return run_tests(fresh)


def run_tests(env: Environment) -> Verdict:
    """Copy the hidden tests in and run them. Reward 1 means pass, any other reward a fail. Our own verifiers write no
    reward when they could not grade, so for our tasks that is an infrastructure error."""
    task = env.task
    env.copy_in(task.root / "tests", "/tests")
    r = env.exec('mkdir -p "$LOGS_DIR" && bash "$TESTS_DIR/test.sh"', timeout=task.limits["test_timeout_sec"])
    reward = (env.read_text("/logs/verifier/reward.txt") or "").strip()
    if not reward and not r.timed_out and not task.meta.get("external"):
        raise RuntimeError("verifier wrote no reward: " + r.output[-500:])
    details = {}
    raw = env.read_text("/logs/verifier/results.json")
    if raw:
        try:
            details = json.loads(raw)
        except json.JSONDecodeError:
            pass
    if not details and (ctrf := env.read_text("/logs/verifier/ctrf.json")):  # Terminal-Bench / Harbor tests
        try:
            tests = json.loads(ctrf)["results"]["tests"]
            details = {"failed_checks": [t["name"] for t in tests if t.get("status") != "passed"],
                       "checks_total": len(tests), "checks_passed": sum(t.get("status") == "passed" for t in tests)}
        except (json.JSONDecodeError, KeyError, TypeError):
            pass
    note = "timed out" if r.timed_out else ("" if reward else "verifier wrote no reward: " + r.output[-500:])
    return Verdict(passed=reward == "1", failed_checks=sorted(set(details.get("failed_checks", []))),
                   checks_total=details.get("checks_total"), checks_passed=details.get("checks_passed"),
                   note=note)
