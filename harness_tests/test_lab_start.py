"""A router the agent does not control that hangs at startup must never become a fail (found in the Harbor check)."""
import os
import re
import subprocess

import pytest

from kernelmind.task import load_tasks

LABS = [t for t in load_tasks() if not t.meta.get("live")]  # a live network is started once, before the agent


@pytest.mark.parametrize("task", LABS, ids=lambda t: t.id)
@pytest.mark.parametrize("bad_starts", [0, 1, 2, 3])
def test_lab_restarts_then_gives_up_without_a_reward(tmp_path, task, bad_starts):
    script = (task.root / "tests/test.sh").read_text()
    lab = re.search(r"^lab\(\) \{.*?^\}", script, re.M | re.S).group()
    (tmp_path / "lab").mkdir()
    (tmp_path / "lab/netlab").write_text(
        f'echo x >> "$T/starts"\necho "provA up (api)"\n'
        f'[ "$(wc -l < "$T/starts")" -le {bad_starts} ] && echo "cust: failed to originate routes"\n'
        'echo "edge1: config rejected (see log)"\n')  # the agent's own router failing is graded, not retried
    r = subprocess.run(["bash", "-c", f'pkill() {{ :; }}\n{lab}\nlab up "$T/log"; echo graded'],
                       env={**os.environ, "T": str(tmp_path)}, capture_output=True, text=True)
    starts = len((tmp_path / "starts").read_text().splitlines())
    if bad_starts < 3:
        assert r.stdout.strip() == "graded" and starts == bad_starts + 1
    else:
        assert r.returncode == 1 and "not graded" in r.stdout and starts == 3
