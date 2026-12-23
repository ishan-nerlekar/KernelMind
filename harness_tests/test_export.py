"""The Harbor wrapper: only the agent's changes to /app reach the verifier, diffed against the clean image's commit."""
import os
import subprocess
import tomllib

from kernelmind.export import WRAPPER, harbor_toml
from kernelmind.task import load_tasks

GIT = ["git", "-c", "user.name=t", "-c", "user.email=t@t", "-c", "commit.gpgsign=false"]


def _repo(path):
    path.mkdir()
    (path / "keep.txt").write_text("before\n")
    (path / "gone.txt").write_text("x\n")
    (path / ".gitignore").write_text("cache/\n")
    subprocess.run([*GIT, "init", "-q"], cwd=path, check=True)
    subprocess.run([*GIT, "add", "-A"], cwd=path, check=True)
    subprocess.run([*GIT, "commit", "-qm", "baseline"], cwd=path, check=True)


def _grade(tmp_path):
    tests = tmp_path / "tests"
    tests.mkdir()
    (tests / "test.sh").write_text(WRAPPER)
    (tests / "verify.sh").write_text('cd "$APP_DIR"; echo "$(cat keep.txt) $(ls | tr "\\n" " ")" > "$LOGS_DIR/seen"\n')
    logs = tmp_path / "logs"
    logs.mkdir()
    env = {**os.environ, "APP_DIR": str(tmp_path / "clean"), "LOGS_DIR": str(logs), "ARTIFACTS_DIR": str(tmp_path)}
    r = subprocess.run(["bash", str(tests / "test.sh")], env=env, capture_output=True, text=True)
    return r, logs / "seen"


def test_changes_reach_a_clean_copy(tmp_path):
    _repo(tmp_path / "clean")
    _repo(tmp_path / "agent")
    agent = tmp_path / "agent"
    (agent / "keep.txt").write_text("after\n")
    (agent / "gone.txt").unlink()
    (agent / "new.bin").write_bytes(bytes(range(256)))
    (agent / "cache").mkdir()
    (agent / "cache/x").write_text("ignored, as in kernelmind.verify.grade\n")
    subprocess.run([*GIT, "commit", "-qam", "the agent may commit; its history is not used"], cwd=agent, check=True)
    subprocess.run(["tar", "-C", agent, "--exclude=./.git", "-cf", tmp_path / "app.tar", "."], check=True)
    r, seen = _grade(tmp_path)
    assert r.returncode == 0, r.stderr
    assert seen.read_text() == "after keep.txt new.bin \n"


def test_no_changes_and_nothing_collected(tmp_path):
    _repo(tmp_path / "clean")
    r, seen = _grade(tmp_path)
    assert r.returncode == 1 and not seen.exists()  # an error, not a fail
    subprocess.run(["tar", "-C", tmp_path / "clean", "--exclude=./.git", "-cf", tmp_path / "app.tar", "."], check=True)
    r = subprocess.run(["bash", str(tmp_path / "tests/test.sh")], capture_output=True, text=True, env={
        **os.environ, "APP_DIR": str(tmp_path / "clean"), "LOGS_DIR": str(tmp_path / "logs"),
        "ARTIFACTS_DIR": str(tmp_path)})
    assert r.returncode == 0 and seen.read_text() == "before gone.txt keep.txt \n"


def test_harbor_toml_grades_elsewhere_and_offline():
    for task in load_tasks():
        m = tomllib.loads(harbor_toml(task))
        assert m["agent"]["network_mode"] == "no-network"
        if task.meta.get("live"):  # graded where the agent worked, so the agent must not be root there
            assert m["agent"]["user"] not in ("", "root") and m["verifier"]["user"] == "root"
            assert m["verifier"]["environment_mode"] == "shared" and m["environment"]["healthcheck"]["command"]
        else:
            assert m["verifier"]["environment_mode"] == "separate"
            assert m["verifier"]["environment"]["network_mode"] == "no-network"
        assert task.meta["summary"][:40] not in harbor_toml(task)  # it names the cause
