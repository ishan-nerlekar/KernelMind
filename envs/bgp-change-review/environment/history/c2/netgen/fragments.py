"""Builds one config fragment per eBGP session: its neighbor block, the sets it needs and its
import statements. The emitter stitches the fragments of a router together."""
from __future__ import annotations

from collections import defaultdict

from . import irr, limits
from .timers import timers

LONGEST_CUSTOMER_PREFIX = 24
CUSTOMER_COMMUNITY = "65001:100"


def _neighbor(router: dict, peer: dict, max_prefixes: int) -> str:
    keepalive, hold = timers(peer)
    return f"""
[[neighbors]]
  [neighbors.config]
    neighbor-address = "{peer['address']}"
    peer-as = {peer['asn']}
    description = "{peer['name']} ({peer['kind']})"
  [neighbors.transport.config]
    local-address = "{router['address']}"
  [neighbors.timers.config]
    hold-time = {hold}
    keepalive-interval = {keepalive}
  [[neighbors.afi-safis]]
    [neighbors.afi-safis.config]
      afi-safi-name = "ipv4-unicast"
    [neighbors.afi-safis.prefix-limit.config]
      max-prefixes = {max_prefixes}
"""


def _customer_policy(peer: dict, cone: irr.Cone) -> tuple[str, str]:
    """Sets and import statements: one statement per origin AS in the customer's cone."""
    name = peer["name"]
    by_origin: dict[int, list[str]] = defaultdict(list)
    for prefix, origin in cone.routes:
        by_origin[origin].append(prefix)

    sets = f"""
[[defined-sets.neighbor-sets]]
  neighbor-set-name = "{name}"
  neighbor-info-list = ["{peer['address']}/32"]
"""
    statements = ""
    for origin, prefixes in sorted(by_origin.items()):
        entries = ""
        for prefix in prefixes:
            length = int(prefix.split("/")[1])
            if length > LONGEST_CUSTOMER_PREFIX:
                continue
            entries += f"""  [[defined-sets.prefix-sets.prefix-list]]
    ip-prefix = "{prefix}"
    masklength-range = "{length}..{LONGEST_CUSTOMER_PREFIX}"
"""
        if not entries:
            continue
        sets += f"""
[[defined-sets.prefix-sets]]
  prefix-set-name = "{name}-as{origin}"
{entries}
[[defined-sets.bgp-defined-sets.as-path-sets]]
  as-path-set-name = "{name}-origin-as{origin}"
  as-path-list = ["_{origin}$"]
"""
        statements += f"""  [[policy-definitions.statements]]
    name = "{name}-as{origin}"
    [policy-definitions.statements.conditions.match-neighbor-set]
      neighbor-set = "{name}"
    [policy-definitions.statements.conditions.match-prefix-set]
      prefix-set = "{name}-as{origin}"
    [policy-definitions.statements.conditions.bgp-conditions.match-as-path-set]
      as-path-set = "{name}-origin-as{origin}"
    [policy-definitions.statements.actions]
      route-disposition = "accept-route"
    [policy-definitions.statements.actions.bgp-actions.set-community]
      options = "add"
      [policy-definitions.statements.actions.bgp-actions.set-community.set-community-method]
        communities-list = ["{CUSTOMER_COMMUNITY}"]
"""
    return sets, statements


def build(router: dict, peer: dict, mirror: irr.Mirror) -> dict:
    """The fragment for one session, as plain data so it can be cached."""
    if peer["kind"] == "customer":
        cone = irr.cone(mirror, peer["as_set"])
        sets, statements = _customer_policy(peer, cone)
        limit = limits.customer_limit(cone)
    else:
        sets, statements = "", ""
        limit = limits.transit_limit(peer)
    return {"peer": peer["name"], "kind": peer["kind"], "address": peer["address"],
            "neighbor": _neighbor(router, peer, limit), "sets": sets, "statements": statements}
