"""Export a KernelMind task to another harness's format.

Harbor (Terminal-Bench) uses the same layout (instruction.md, environment/, tests/test.sh writing
/logs/verifier/reward.txt, solution/solve.sh). Two things change: task.toml, and how the agent's work reaches the
tests. As in kernelmind.verify.grade, only the changes to /app count: Harbor grades in a second container from the same
image, and the wrapper below applies them there. Controls and alternatives have no place in Harbor and stay behind.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from .task import Task

# Runs in the agent's container once it has finished. The agent controls this container, so nothing here is trusted:
# only file contents leave it, and the diff is taken on the other side.
COLLECT = "tar -C /app --exclude=./.git -cf /logs/artifacts/app.tar ."

WRAPPER = """#!/usr/bin/env bash
# Harbor runs this in a fresh container from the task's image, not where the agent worked. Turn the agent's copy of /app
# into a diff against this container's own baseline commit, apply it, and run the real verifier.
set -eu
export APP_DIR="${APP_DIR:-/app}" LOGS_DIR="${LOGS_DIR:-/logs/verifier}"
tar="${ARTIFACTS_DIR:-/logs/artifacts}/app.tar"
# No reward is written if it is missing: Harbor then reports an error, not a fail.
[ -s "$tar" ] || { echo "the agent's /app was not collected; not graded"; exit 1; }
work="$(mktemp -d)"
tar -xf "$tar" -C "$work"
git --git-dir="$APP_DIR/.git" --work-tree="$work" add -A
git --git-dir="$APP_DIR/.git" --work-tree="$work" diff --cached --binary HEAD > "$LOGS_DIR/agent.diff"
git -C "$APP_DIR" read-tree HEAD
[ ! -s "$LOGS_DIR/agent.diff" ] || git -C "$APP_DIR" apply --binary --whitespace=nowarn "$LOGS_DIR/agent.diff"
rm -rf "$work"
exec bash "$(dirname "$0")/verify.sh"
"""


def _mb(size: str) -> int:
    n, unit = float(size[:-1]), size[-1].lower()
    return int(n * {"g": 1024, "m": 1}[unit])


def harbor_toml(task: Task) -> str:
    m, lim, d = task.meta, task.limits, task.docker
    q = json.dumps  # a JSON string is a valid TOML basic string
    keywords = [k for k in (m.get("substrate"), m.get("root_cause"), m.get("language")) if k]
    # Not meta["summary"]: it names the cause, and this line is shown wherever the task is listed.
    about = ("Change a network that carries live traffic, while everything that happens to it is recorded" if m.get("live")
             else "Fix a real bug in an open-source project from a symptom report" if m["origin"] == "upstream-fix"
             else "Repair a broken multi-router network from an incident ticket")
    resources = f"""build_timeout_sec = 1800.0
cpus = {int(float(d["cpus"]))}
memory_mb = {_mb(d["memory"])}
storage_mb = 10240"""
    network = "public" if d.get("network", "none") != "none" else "no-network"
    live = m.get("live")
    # A live task is graded where the agent worked: the network has to keep running, and the agent isn't root there.
    user = f'user = {q(d["user"])}\n' if live else ""
    healthcheck = f"""
[environment.healthcheck]  # starts the network, as root, before the agent is set up
command = {q(live)}
timeout_sec = 300.0
""" if live else ""
    verifier = 'environment_mode = "shared"\nuser = "root"\n' if live else f"""environment_mode = "separate"

[verifier.environment]
{resources}
network_mode = "{network}"

[[verifier.collect]]
command = {q(COLLECT)}
timeout_sec = 300.0
user = "root"
"""
    return f"""schema_version = "1.4"

[task]
name = {q("kernelmind/" + task.id)}
description = {q(about)}
keywords = {q(keywords)}
[[task.authors]]
name = {q(m.get("author", "Ishan Nerlekar"))}

[metadata]
category = {q(m.get("category", "systems-debugging"))}

[agent]
timeout_sec = {float(lim["agent_timeout_sec"])}
# Harbor still lets an agent installed in the container reach its own model's API.
network_mode = "{network}"
{user}
[environment]
{resources}
network_mode = "public"  # while the agent is being installed; [agent] applies once it starts
{healthcheck}
[verifier]
timeout_sec = {float(lim["test_timeout_sec"])}
{verifier}"""


def to_harbor(task: Task, out_root: Path) -> Path:
    out = out_root / task.id
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    shutil.copy2(task.root / "instruction.md", out / "instruction.md")
    for d in ("environment", "tests", "solution"):
        shutil.copytree(task.root / d, out / d, symlinks=True)
    if not task.meta.get("live"):
        (out / "tests/test.sh").rename(out / "tests/verify.sh")
        (out / "tests/test.sh").write_text(WRAPPER)
        (out / "tests/test.sh").chmod(0o755)
    (out / "task.toml").write_text(harbor_toml(task))
    return out
