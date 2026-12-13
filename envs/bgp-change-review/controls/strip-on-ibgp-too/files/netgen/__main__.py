"""netgen render [ROUTER ...]   write rendered/<router>.toml for every enabled router (or those named)
netgen cone PEER              show what the IRR mirror lets a customer announce
"""
from __future__ import annotations

import hashlib
import json
import sys

from . import VERSION, cache, emit, fragments, inventory, irr


def _irr_inputs(mirror: irr.Mirror, peer: dict) -> str:
    """Digest of the IRR data a session's fragment is built from."""
    if peer["kind"] != "customer":
        return ""
    cone = irr.cone(mirror, peer["as_set"])
    return hashlib.sha1(json.dumps([cone.asns, cone.routes]).encode()).hexdigest()


def render(only: list[str]) -> int:
    routers = inventory.routers()
    mirror = irr.load()
    cached = cache.load()
    fresh: dict = {}
    for name, router in routers.items():
        if only and name not in only:
            continue
        built = []
        for peer in inventory.peers(name):
            cache_id = f"{name}/{peer['name']}"
            cache_key = cache.key(router, peer, _irr_inputs(mirror, peer))
            hit = cached.get(cache_id)
            if hit and hit["key"] == cache_key:
                fresh[cache_id] = hit
            else:
                fresh[cache_id] = cache.entry(cache_key, fragments.build(router, peer, mirror))
            built.append(fresh[cache_id]["fragment"])
        ibgp = [r for other, r in routers.items() if other != name and r["asn"] == router["asn"]]
        text = emit.router_config(name, router, built, ibgp)
        path = inventory.ROOT / "rendered" / f"{name}.toml"
        changed = not path.exists() or path.read_text() != text
        if changed:
            path.parent.mkdir(exist_ok=True)
            path.write_text(text)
        print(f"{name}: {'written' if changed else 'up to date'}")
    for cache_id, hit in cached.items():   # routers not rendered this time keep their entries
        fresh.setdefault(cache_id, hit)
    cache.save(fresh)
    return 0


def show_cone(peer_name: str) -> int:
    mirror = irr.load()
    for name in inventory.routers():
        for peer in inventory.peers(name):
            if peer["name"] == peer_name and peer["kind"] == "customer":
                cone = irr.cone(mirror, peer["as_set"])
                print(f"{peer_name} on {name}: as-set {peer['as_set']}")
                print("  ASNs:  " + ", ".join(f"AS{a}" for a in cone.asns))
                for prefix, origin in cone.routes:
                    print(f"  route: {prefix} origin AS{origin}")
                return 0
    print(f"no customer session named {peer_name}", file=sys.stderr)
    return 1


def main(argv: list[str]) -> int:
    if argv[:1] == ["render"]:
        return render(argv[1:])
    if argv[:1] == ["cone"] and len(argv) == 2:
        return show_cone(argv[1])
    print(f"netgen {VERSION}\n{__doc__}", file=sys.stderr)
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
