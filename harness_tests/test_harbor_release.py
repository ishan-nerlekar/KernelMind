"""The release check must call out a wrong fix that passes, a right fix that fails, the wrong reason, and a missing reward."""
import importlib.util
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location("harbor_release", Path(__file__).parents[1] / "tools/harbor_release.py")
hr = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hr)


def _trial(jobs, job, case, reward, failed=()):
    d = jobs / job / case
    (d / "verifier").mkdir(parents=True)
    result = {"task_id": {"path": f"/x/{case}"}, "verifier_result": reward is not None and {"rewards": {"reward": reward}}}
    (d / "result.json").write_text(json.dumps(result))
    if reward is not None:
        (d / "verifier/results.json").write_text(json.dumps({"failed_checks": list(failed)}))


def test_report(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(hr, "JOBS", tmp_path)
    task = next(t for t in hr.released() if t.id == "bgp-session-flap")
    for name, _, fix in hr.cases([task]):
        if fix and fix.should_pass:
            _trial(tmp_path, "a", name, 1)
        else:
            _trial(tmp_path, "a", name, 0, fix.expect_failures if fix else task.meta["starter_fails_on"])
    assert hr.report([task]) == 0
    control = next(n for n, _, f in hr.cases([task]) if f and f.kind == "control" and f.expect_failures)
    for i, (case, reward, message) in enumerate([
            (control, 1, "wrong fix passed"), (control, 0, "failed, but not on"),
            ("bgp-session-flap--reference-reference", 0, "correct fix failed")]):
        _trial(tmp_path, f"b{i}", case, reward)  # a later trial wins
        assert hr.report([task]) == 1
        assert message in capsys.readouterr().out
    _trial(tmp_path, "c", control, None)  # an error does not hide an earlier reward
    assert hr.load_results()[control][0] is not None
