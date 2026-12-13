#!/usr/bin/env python3
"""Rebuilds the shipped starting state of environment/ (run from the task directory after changing
environment/app/netgen or the inventory):

  history/c1   netgen 0.8.2 as it ran before CHG-2291
  history/c2   netgen 0.9.0 deployed (21:30), before customer D was added
  app/         customer D added and deployed (22:10) against the registry as it was then (dev/irr-2210);
               the 22:40 mirror refresh (environment/irr) then changed nothing, which is the stale state
               the agent starts from.
"""
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

TASK = Path(__file__).resolve().parent.parent
ENV = TASK / "environment"
APP, C1, C2 = ENV / "app", ENV / "history" / "c1", ENV / "history" / "c2"
IRR_2210 = TASK / "dev" / "irr-2210"


def render(tree: Path, irr: Path) -> str:
    out = subprocess.run([sys.executable, "-m", "netgen", "render"], cwd=tree, check=True, text=True,
                         capture_output=True, env={**os.environ, "NETGEN_IRR": str(irr)}).stdout
    shutil.rmtree(tree / "netgen" / "__pycache__", ignore_errors=True)
    return out


def stamp(tree: Path, times: dict[str, str]) -> None:
    path = tree / "state" / "cache.json"
    cache = json.loads(path.read_text())
    for cache_id, entry in cache.items():
        entry["built"] = times[cache_id.split("/")[1]]
    path.write_text(json.dumps(cache, indent=1, sort_keys=True) + "\n")


# c1: 0.8.2 plus the files that never changed.
for name in ("README.md", ".gitignore"):
    shutil.copy(APP / name, C1 / name)
shutil.copytree(APP / "bin", C1 / "bin", dirs_exist_ok=True)
changes = (APP / "docs" / "changes.md").read_text()
(C1 / "docs").mkdir(exist_ok=True)
(C1 / "docs" / "changes.md").write_text(changes.split("| 2026-12-08 21:30")[0])
shutil.rmtree(C1 / "rendered", ignore_errors=True)
render(C1, IRR_2210)

# c2: 0.9.0 with the inventory as converted, customer D not yet there.
shutil.rmtree(C2, ignore_errors=True)
shutil.copytree(APP, C2, ignore=shutil.ignore_patterns("rendered", "state", "orders", "__pycache__"))
peers = (C2 / "inventory" / "peers.toml").read_text()
peers, n = re.subn(r'\[\[peers\]\]\nname = "custD"\n.*?\n\n', "", peers, flags=re.S)
assert n == 1
(C2 / "inventory" / "peers.toml").write_text(peers)
head, rest = changes.split("| 2026-12-08 22:10", 1)
(C2 / "docs" / "changes.md").write_text(head + "\n## netgen 0.9.0" + rest.split("\n## netgen 0.9.0", 1)[1])
render(C2, IRR_2210)
EARLY = "2026-12-08T21:32:11Z"
stamp(C2, {"provA": EARLY, "custC": EARLY, "provB": EARLY})

# app: customer D added at 22:10 on top of c2's cache; the later refresh is a cache hit.
for d in ("rendered", "state"):
    shutil.rmtree(APP / d, ignore_errors=True)
    shutil.copytree(C2 / d, APP / d)
print(render(APP, IRR_2210), end="")
stamp(APP, {"provA": EARLY, "custC": EARLY, "provB": EARLY, "custD": "2026-12-08T22:10:07Z"})
before = (APP / "rendered" / "edge2.toml").read_text()
print(render(APP, ENV / "irr"), end="")
assert (APP / "rendered" / "edge2.toml").read_text() == before, "the refresh should be a cache hit"
stamp(APP, {"provA": EARLY, "custC": EARLY, "provB": EARLY, "custD": "2026-12-08T22:10:07Z"})
