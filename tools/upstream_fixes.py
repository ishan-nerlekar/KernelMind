#!/usr/bin/env python3
"""Prove each upstream task's grader both ways: correct fixes written differently pass, wrong-but-plausible ones fail.

    python3 tools/upstream_fixes.py collect <runs-dir> [task...]   # candidate fixes into upstream/_work/<task>/
    python3 tools/upstream_fixes.py verify [task...]      # run the verifier on each candidate (local, no Docker)
    python3 tools/upstream_fixes.py place [task...]       # passing → alternatives/, failing → controls/ (+ expect.txt)

Candidates come from two places:
- agent runs (results/<run-id>/<task>/attempt-N/agent.diff): only the changes to the repo's own non-test .go files are
  kept (the agents' scratch scripts, backups and binaries are dropped, and test files are replaced by the verifier);
- the reference fix with one change block put back ("gold minus block"): a fix that is almost right. One that still
  passes shows a part of the upstream fix no hidden test checks; it is reported, not kept.

Every verdict is taken again against the current graders: a run's old verdict may predate a grader fix.
"""
from __future__ import annotations

import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
TASKS = REPO / "upstream"
WORK = TASKS / "_work"
SOLVE = '#!/usr/bin/env bash\n# Apply this fix.\nset -euo pipefail\ncd "${APP_DIR:-/app}"\ngit apply --whitespace=nowarn "$(dirname "$0")/fix.patch"\n'
MAX_MUTANTS = 6


def tasks(names: list[str]) -> list[Path]:
    """The named tasks, or all of them."""
    return sorted(p for p in TASKS.glob("*/") if (p / "task.toml").exists() and (not names or p.name in names))


def source_only(diff: str, app: Path) -> str:
    """The parts of a diff that change an existing non-test .go file of the repo."""
    keep = []
    for part in re.split(r"(?m)^(?=diff --git )", diff):
        m = re.match(r"diff --git a/(\S+) b/(\S+)", part)
        if not m or m[1] != m[2]:
            continue
        f = m[1]
        if f.endswith(".go") and not f.endswith("_test.go") and (app / f).is_file() and "\n--- a/" in part:
            keep.append(part if part.endswith("\n") else part + "\n")
    return "".join(keep)


def gold_mutants(task: Path) -> list[tuple[str, str]]:
    """The reference fix with one change block reverted, as unified diffs (at most MAX_MUTANTS)."""
    app = task / "environment" / "app"
    with tempfile.TemporaryDirectory() as d:
        wt = Path(d)
        files = re.findall(r"(?m)^diff --git a/(\S+) b/", (task / "solution" / "fix.patch").read_text())
        for f in files:
            (wt / f).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy(app / f, wt / f)
        subprocess.run(["git", "apply", "--whitespace=nowarn", str(task / "solution" / "fix.patch")], cwd=wt, check=True)
        blocks = []
        for f in files:
            old = (app / f).read_text().splitlines(keepends=True)
            new = (wt / f).read_text().splitlines(keepends=True)
            for op in difflib.SequenceMatcher(None, old, new, autojunk=False).get_opcodes():
                changed = old[op[1]:op[2]] + new[op[3]:op[4]]
                # A block of comments or blank lines changes nothing a test could see.
                if op[0] != "equal" and not all(not l.strip() or l.strip().startswith("//") for l in changed):
                    blocks.append((f, old, new, op))
    out = []
    for i, (f, old, new, (_, i1, i2, j1, j2)) in enumerate(blocks[:MAX_MUTANTS]):
        mutant_of = {f2: (o2, n2) for f2, o2, n2, _ in blocks}
        diffs = []
        for f2, (o2, n2) in mutant_of.items():
            target = n2[:j1] + o2[i1:i2] + n2[j2:] if f2 == f else n2
            if target != o2:
                diffs.append("".join(difflib.unified_diff(o2, target, f"a/{f2}", f"b/{f2}")))
        if len(blocks) > 1:
            out.append((f"gold-minus-{i + 1}", "".join(diffs)))
    return out


def collect(runs: Path, names: list[str]) -> None:
    for task in tasks(names):
        app = task / "environment" / "app"
        dst = WORK / task.name
        if dst.exists():
            shutil.rmtree(dst)
        dst.mkdir(parents=True)
        seen: set[str] = set()
        for diff in sorted(runs.glob(f"*/{task.name}/attempt-*/agent.diff")):
            run = diff.parts[-4].removeprefix("upstream-")
            body = source_only(diff.read_text(errors="replace"), app)
            if not body.strip() or body in seen:
                continue
            seen.add(body)
            (dst / f"{run}-{diff.parent.name.removeprefix('attempt-')}.patch").write_text(body)
        for name, body in gold_mutants(task):
            if body.strip() and body not in seen:
                seen.add(body)
                (dst / f"{name}.patch").write_text(body)
        print(task.name, len(list(dst.glob("*.patch"))), flush=True)


def run_verifier(task: Path, patch: Path | None) -> dict:
    """Copy the starter, apply `patch`, run the task's verifier. {passed, failed, applied}."""
    with tempfile.TemporaryDirectory() as d:
        root = Path(d)
        app = root / "app"
        shutil.copytree(task / "environment" / "app", app, symlinks=True)
        (root / "logs").mkdir()
        q = {"cwd": app, "capture_output": True, "text": True}
        subprocess.run("git init -q && git add -A && git -c user.email=k@m -c user.name=km commit -qm base", shell=True, check=True, **q)
        if patch is not None and subprocess.run(["git", "apply", "--whitespace=nowarn", str(patch)], **q).returncode:
            return {"passed": False, "failed": [], "applied": False}
        env = {**os.environ, "APP_DIR": str(app), "TESTS_DIR": str(task / "tests"), "LOGS_DIR": str(root / "logs")}
        subprocess.run(["bash", str(task / "tests" / "test.sh")], env=env, capture_output=True, timeout=1800)
        res = json.loads((root / "logs" / "results.json").read_text())
        return {"passed": (root / "logs" / "reward.txt").read_text().strip() == "1", "failed": res["failed_checks"], "applied": True}


def verify(names: list[str]) -> None:
    for task in tasks(names):
        for p in sorted((WORK / task.name).glob("*.patch")):
            out = p.with_suffix(".json")
            if out.exists():
                continue
            v = run_verifier(task, p)
            out.write_text(json.dumps(v) + "\n")
            print(task.name, p.stem, "PASS" if v["passed"] else f"fail {v['failed'][:3]}" if v["applied"] else "does not apply", flush=True)


def place(names: list[str]) -> None:
    report = []
    for task in tasks(names):
        for kind in ("alternatives", "controls"):
            for d in (task / kind).glob("*/"):
                shutil.rmtree(d)
        counts = {"alternatives": 0, "controls": 0}
        for p in sorted((WORK / task.name).glob("*.patch")):
            v = json.loads(p.with_suffix(".json").read_text()) if p.with_suffix(".json").exists() else None
            if not v or not v["applied"]:
                continue
            if v["passed"] and p.stem.startswith("gold-minus-"):
                report.append(f"{task.name}: {p.stem} passes (a part of the upstream fix no test checks)")
                continue
            if v["passed"] and p.stem.startswith("hand-"):
                # Never an alternative unasked: either the grader misses it or the fix is not wrong after all.
                report.append(f"{task.name}: {p.stem} passes (a hand-written wrong fix the grader accepts: read it)")
                continue
            # A control must fail on a named check: one that only fails to build tests nothing about the grader.
            if not v["passed"] and (not v["failed"] or any(c in ("build_failed", "test_binary_failed", "test_timeout") for c in v["failed"])):
                continue
            kind = "alternatives" if v["passed"] else "controls"
            d = task / kind / p.stem
            d.mkdir(parents=True)
            shutil.copy(p, d / "fix.patch")
            (d / "solve.sh").write_text(SOLVE)
            (d / "solve.sh").chmod(0o755)
            if kind == "controls":
                (d / "expect.txt").write_text("".join(f"{c}\n" for c in v["failed"]))
            counts[kind] += 1
        print(task.name, counts, flush=True)
    (WORK / "untested-parts.txt").write_text("\n".join(report) + "\n")
    print("\n".join(report))


def main() -> None:
    if len(sys.argv) >= 3 and sys.argv[1] == "collect":
        return collect(Path(sys.argv[2]).resolve(), sys.argv[3:])
    if len(sys.argv) >= 2 and sys.argv[1] == "verify":
        return verify(sys.argv[2:])
    if len(sys.argv) >= 2 and sys.argv[1] == "place":
        return place(sys.argv[2:])
    raise SystemExit(__doc__)


if __name__ == "__main__":
    main()
