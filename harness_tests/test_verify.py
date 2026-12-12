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
    monkeypatch.setattr(run, "run_tests", lambda env: Verdict(passed=False, note="timed out"))
    task = Task(Path("."), {"id": "t", "tier": 1, "root_cause": "x", "origin": "x", "limits": {}})
    record = run._attempt("mini", "m", task, 1, "local", tmp_path, 1.0)
    assert record["passed"] is None and record["error"] == "verifier timed out"
