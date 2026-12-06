"""Export a KernelMind task to another harness's format.

Harbor (Terminal-Bench 2.0) uses the same layout (instruction.md, environment/, tests/test.sh writing
/logs/verifier/reward.txt, solution/solve.sh), so only task.toml changes. Controls and alternatives have no
place in Harbor and stay behind: validate in KernelMind, run anywhere.
"""
from __future__ import annotations

import json
import shutil
from pathlib import Path

from .task import Task

DIFFICULTY = {1: "easy", 2: "medium", 3: "hard"}


def _mb(size: str) -> int:
    n, unit = float(size[:-1]), size[-1].lower()
    return int(n * {"g": 1024, "m": 1}[unit])


def harbor_toml(task: Task) -> str:
    m, lim, d = task.meta, task.limits, task.docker
    q = json.dumps  # a JSON string is a valid TOML basic string
    keywords = [k for k in (m.get("substrate"), m.get("root_cause"), m.get("language")) if k]
    return f"""schema_version = "1.1"
artifacts = []

[task]
name = {q("kernelmind/" + task.id)}
description = {q(m.get("summary", ""))}
keywords = {q(keywords)}
[[task.authors]]
name = {q(m.get("author", "Ishan Nerlekar"))}

[metadata]
author_name = {q(m.get("author", "Ishan Nerlekar"))}
difficulty = {q(DIFFICULTY[task.tier])}
category = {q(m.get("category", "systems-debugging"))}
tags = {q(keywords)}

[verifier]
timeout_sec = {float(lim["test_timeout_sec"])}

[agent]
timeout_sec = {float(lim["agent_timeout_sec"])}

[environment]
build_timeout_sec = 1800.0
cpus = {int(float(d["cpus"]))}
memory_mb = {_mb(d["memory"])}
storage_mb = 10240
gpus = 0
allow_internet = {"true" if d.get("network", "none") != "none" else "false"}
mcp_servers = []

[verifier.env]

[environment.env]

[solution.env]
"""


def to_harbor(task: Task, out_root: Path) -> Path:
    out = out_root / task.id
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)
    shutil.copy2(task.root / "instruction.md", out / "instruction.md")
    for d in ("environment", "tests", "solution"):
        shutil.copytree(task.root / d, out / d, symlinks=True)
    (out / "task.toml").write_text(harbor_toml(task))
    return out
