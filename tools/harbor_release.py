"""Package the tasks whose graders are checked both ways as one Harbor dataset, and check that dataset under Harbor.

    python3 tools/harbor_release.py build                 # dist/harbor/networking (needs upstream/ snapshots built)
    python3 tools/harbor_release.py check [-n 4] [TASK..] # every fix, right and wrong, through `harbor run`; no model
    python3 tools/harbor_release.py report                # read the last check again

A task is released only if it meets the repository's own rule (Task.problems: at least three wrong fixes that must
fail) and has a correct fix written a different way. `check` runs the starter, the reference, every alternative and every control as
its own Harbor trial and compares each with what it must do. Rerunning `check` runs only the cases without a reward yet;
after changing a task, move results/harbor-check away first.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO))
from kernelmind.export import to_harbor  # noqa: E402
from kernelmind.task import Fix, load_tasks  # noqa: E402

DATASET = "kernelmind/networking"
OUT = REPO / "dist/harbor/networking"
CASES = REPO / "dist/harbor-check"
JOBS = REPO / "results/harbor-check"


def released() -> list:
    tasks = load_tasks() + load_tasks(root=REPO / "upstream")
    return [t for t in tasks if not t.problems() and any(f.kind == "alternative" for f in t.fixes())]


def build() -> None:
    shutil.rmtree(OUT, ignore_errors=True)
    tasks = released()
    if not any(t.meta["origin"] == "upstream-fix" for t in tasks):
        raise SystemExit("no upstream task has its repo snapshot: run tools/upstream_bugs.py build-all first")
    for t in tasks:
        to_harbor(t, OUT)
        shutil.copy2(REPO / "LICENSE", OUT / t.id / "environment/LICENSE.kernelmind")
    refs = "".join(f'\n[[tasks]]\nname = "kernelmind/{t.id}"\ndigest = "sha256:{"0" * 64}"\n' for t in tasks)
    (OUT / "dataset.toml").write_text(f'''[dataset]
name = "{DATASET}"
version = "0.3.0"
description = "{len(tasks)} network operations tasks: BGP labs, two of them live, and real CoreDNS, GoBGP and netlink bugs, with graders checked against right and wrong fixes"
keywords = ["networking", "bgp", "dns", "go", "debugging", "rl-environment"]
[[dataset.authors]]
name = "Ishan Nerlekar"
{refs}''')
    shutil.copy2(REPO / "docs/HARBOR.md", OUT / "README.md")
    print(f"{len(tasks)} tasks in {OUT}")


def cases(tasks) -> list[tuple[str, object, Fix | None]]:
    """(case directory name, task, fix); the starter has no fix."""
    return [(f"{t.id}--{kind}-{name}"[:120], t, fix) for t in tasks
            for kind, name, fix in [("starter", "unfixed", None)] + [(f.kind, f.name, f) for f in t.fixes()]]


def load_results() -> dict:
    """case name -> (rewards or None, trial directory, exception); the latest trial with a reward wins."""
    results = {}
    for p in sorted(JOBS.glob("*/*/result.json")):
        r = json.loads(p.read_text())
        name, rewards = Path(r["task_id"]["path"]).name, (r.get("verifier_result") or {}).get("rewards")
        if rewards or name not in results:
            results[name] = (rewards, p.parent, r.get("exception_info"))
    return results


def report(tasks) -> int:
    results = load_results()
    bad = missing = 0
    for name, task, fix in cases(tasks):
        if name not in results:
            missing += 1
            continue
        rewards, trial, exc = results[name]
        details = trial / "verifier/results.json"
        failed = json.loads(details.read_text())["failed_checks"] if details.exists() else []
        if not rewards:
            problem = f"no reward: {(exc or {}).get('exception_message', '?')[:160]}"
        elif fix and fix.should_pass:
            problem = "" if rewards["reward"] == 1 else f"correct fix failed {failed[:4]}"
        elif rewards["reward"] == 1:
            problem = "wrong fix passed"
        else:
            expected = fix.expect_failures if fix else task.meta.get("starter_fails_on", [])
            unmet = [c for c in expected if c not in failed]
            problem = f"failed, but not on {unmet}; on {failed[:4]}" if unmet else ""
        if problem:
            bad += 1
            print(f"BAD  {name}: {problem}\n     {trial}")
    total = len(cases(tasks))
    print(f"{total - bad - missing} of {total} as expected, {bad} not, {missing} not run")
    return bool(bad or missing)


def check(tasks, n: int) -> int:
    shutil.rmtree(CASES, ignore_errors=True)
    done = {name for name, (rewards, *_) in load_results().items() if rewards}
    todo = [c for c in cases(tasks) if c[0] not in done]
    for name, task, fix in todo:
        d = to_harbor(task, CASES).rename(CASES / name)
        shutil.rmtree(d / "solution")
        if fix:
            shutil.copytree(fix.path, d / "solution")
        else:
            (d / "solution").mkdir()
            (d / "solution/solve.sh").write_text("#!/bin/sh\ntrue\n")
    if todo:
        subprocess.run(["harbor", "run", "-p", str(CASES), "-a", "oracle", "-n", str(n), "-y",
                        "--jobs-dir", str(JOBS), "--job-name", time.strftime("%m%d-%H%M%S")], check=False)
    return report(tasks)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("cmd", choices=["build", "check", "report"])
    p.add_argument("tasks", nargs="*")
    p.add_argument("-n", type=int, default=4, help="trials at once")
    a = p.parse_args()
    if a.cmd == "build":
        return build() or 0
    tasks = [t for t in released() if not a.tasks or t.id in a.tasks]
    return check(tasks, a.n) if a.cmd == "check" else report(tasks)


if __name__ == "__main__":
    sys.exit(main())
