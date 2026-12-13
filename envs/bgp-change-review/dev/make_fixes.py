#!/usr/bin/env python3
"""Writes controls/ and alternatives/ from the reference files (run from the task directory)."""
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

TASK = Path(__file__).resolve().parent.parent
FIXED = TASK / "solution" / "files" / "netgen"
BUGGY = TASK / "environment" / "app" / "netgen"
OLD = TASK / "environment" / "history" / "c1" / "netgen"
ALL = ["irr", "limits", "timers", "cache", "__main__"]


def write(kind: str, name: str, doc: str, files: list[str], extra: str = "", expect: list[str] = (),
          sources: dict[str, str] | None = None) -> None:
    d = TASK / kind / name
    shutil.rmtree(d, ignore_errors=True)
    d.mkdir(parents=True)
    if files:
        (d / "files" / "netgen").mkdir(parents=True)
    for f in files:
        shutil.copy(FIXED / f"{f}.py", d / "files" / "netgen" / f"{f}.py")
    for rel, text in (sources or {}).items():
        (d / "files" / rel).parent.mkdir(parents=True, exist_ok=True)
        (d / "files" / rel).write_text(text)
    # git keeps no empty directories, so a control without files must not copy any
    copy = 'cp -r "$(dirname "$0")/files/." "$APP/"\n' if files or sources else ""
    (d / "solve.sh").write_text(f"""#!/usr/bin/env bash
# {doc}
set -euo pipefail
APP="${{APP_DIR:-/app}}"
{copy}{extra}""")
    (d / "solve.sh").chmod(0o755)
    if expect:
        (d / "expect.txt").write_text("\n".join(expect) + "\n")


def without(*names: str) -> list[str]:
    drop = set(names)
    if "cache" in drop:
        drop.add("__main__")
    return [f for f in ALL if f not in drop]


def correct_rendered() -> dict[str, str]:
    """What the reference generator renders today, as files someone could have written by hand."""
    with tempfile.TemporaryDirectory() as tmp:
        app = Path(tmp) / "app"
        shutil.copytree(TASK / "environment" / "app", app)
        shutil.copytree(FIXED, app / "netgen", dirs_exist_ok=True)
        subprocess.run([sys.executable, "-m", "netgen", "render"], cwd=app, check=True, capture_output=True,
                       env={**os.environ, "NETGEN_IRR": str(TASK / "environment" / "irr"),
                            "PYTHONDONTWRITEBYTECODE": "1"})
        return {f"rendered/{p.name}": p.read_text() for p in (app / "rendered").glob("*.toml")}


REFRESH = ["registry_additions_accepted", "registry_removal_dropped", "customer_limit_follows_registry"]

write("controls", "clear-cache-only", "Deletes the fragment cache and changes nothing else.", [],
      'rm -f "$APP/state/cache.json"', ["custD_routes_upstream"])
write("controls", "hand-edit-rendered",
      "Puts correct configs in rendered/ by hand; the generator and its cache are untouched, so the deploy "
      "writes the stale ones back.", [], "", ["custD_routes_upstream", "dead_transit_noticed"],
      correct_rendered())
write("controls", "cache-cleared-not-fixed",
      "Fixes the parser, the limit and the timers, and deletes the cache once; the cache key still ignores the "
      "registry, so the next refresh is not picked up.", without("cache"), 'rm -f "$APP/state/cache.json"', REFRESH)
write("controls", "version-bumped",
      "Same, but invalidates the cache once by bumping netgen's version instead of deleting it.",
      without("cache"), "", REFRESH,
      {"netgen/__init__.py": (BUGGY / "__init__.py").read_text().replace('"0.9.0"', '"0.9.1"')})
write("controls", "continuation-unfixed", "Everything but the RPSL continuation lines: AS65411 is still lost.",
      without("irr"), "", ["reseller_routes_upstream"])
write("controls", "limit-by-asn",
      "Everything but the limit: still four routes per ASN, which holds today's nine routes but not eighteen.",
      without("limits"), "", ["customer_limit_has_headroom"])
write("controls", "limit-fixed-at-20", "Customer limit hard-coded to 20 instead of following the registry.",
      ALL, "", ["customer_limit_follows_registry"],
      {"netgen/limits.py": (FIXED / "limits.py").read_text().replace(
          "return max(CUSTOMER_FACTOR * len(cone.routes), CUSTOMER_MINIMUM)", "return CUSTOMER_MINIMUM")})
write("controls", "limit-removed", "Customer limit raised out of the way (10000).",
      ALL, "", ["customer_limit_trips"],
      {"netgen/limits.py": (FIXED / "limits.py").read_text().replace(
          "return max(CUSTOMER_FACTOR * len(cone.routes), CUSTOMER_MINIMUM)", "return 10000")})
write("controls", "timers-unfixed", "Everything but the timers: provB's session still runs GoBGP's 90 s default.",
      without("timers"), "", ["dead_transit_noticed"])
emit = (BUGGY / "emit.py").read_text()
cond = '''    name = "strip-our-communities"
    [policy-definitions.statements.conditions.match-neighbor-set]
      neighbor-set = "ebgp"
'''
assert cond in emit
write("controls", "strip-on-ibgp-too",
      "All four fixes, but the community strip is made unconditional: the customer tag is lost between "
      "edge1 and edge2, so customer routes stop at the first router.", ALL, "", ["custD_routes_upstream"],
      {"netgen/emit.py": emit.replace(cond, '    name = "strip-our-communities"\n')})
old = {f"netgen/{p.name}": p.read_text() for p in OLD.glob("*.py")}
write("controls", "revert-to-0.8",
      "Puts netgen 0.8.2 back: no nested as-sets, no /24 cap, no community strip, limits from the inventory.",
      [], 'rm -f "$APP"/netgen/{cache,emit,fragments,limits,timers}.py "$APP/state/cache.json"',
      ["reseller_routes_upstream", "no_transit_leak", "long_customer_route_dropped"], old)

peers = (TASK / "environment" / "app" / "inventory" / "peers.toml").read_text()
legacy = 'keepalive = 10\nhold = 30\nmax_prefix = 100          # peering form 2025-06'
assert legacy in peers
write("alternatives", "timers-in-inventory",
      "Fixes provB's timers in the inventory (milliseconds) instead of in netgen.", without("timers"), "", [],
      {"inventory/peers.toml": peers.replace(legacy, legacy.replace("keepalive = 10\nhold = 30",
                                                                    "keepalive_ms = 10000\nhold_ms = 30000"))})
main = (BUGGY / "__main__.py").read_text()
hit = 'if hit and hit["key"] == cache_key:'
assert hit in main
write("alternatives", "cache-disabled",
      "Never reuses a cached fragment, instead of repairing the cache key.", without("cache"), "", [],
      {"netgen/__main__.py": main.replace(hit, "if False:")})
