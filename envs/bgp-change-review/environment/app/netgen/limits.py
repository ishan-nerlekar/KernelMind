"""Max-prefix limits."""
from __future__ import annotations

from .irr import Cone

CUSTOMER_FACTOR = 4


def customer_limit(cone: Cone) -> int:
    """Four routes for every network in the customer's cone."""
    return CUSTOMER_FACTOR * len(cone.asns)


def transit_limit(peer: dict) -> int:
    return int(peer["max_prefix"])
