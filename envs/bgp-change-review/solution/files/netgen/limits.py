"""Max-prefix limits."""
from __future__ import annotations

from .irr import Cone

CUSTOMER_FACTOR = 4
CUSTOMER_MINIMUM = 20


def customer_limit(cone: Cone) -> int:
    """Four routes for every route object the customer could announce, and never fewer than 20."""
    return max(CUSTOMER_FACTOR * len(cone.routes), CUSTOMER_MINIMUM)


def transit_limit(peer: dict) -> int:
    return int(peer["max_prefix"])
