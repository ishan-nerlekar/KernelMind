"""BGP timers. Inventory gives them in milliseconds; GoBGP takes whole seconds."""
from __future__ import annotations

DEFAULT_KEEPALIVE_MS = 10_000
DEFAULT_HOLD_MS = 30_000


def timers(peer: dict) -> tuple[int, int]:
    """(keepalive, hold) in seconds."""
    keepalive_ms = peer.get("keepalive_ms", peer.get("keepalive", DEFAULT_KEEPALIVE_MS))
    hold_ms = peer.get("hold_ms", peer.get("hold", DEFAULT_HOLD_MS))
    return int(keepalive_ms / 1000), int(hold_ms / 1000)
