"""BGP timers. Inventory gives them in milliseconds; GoBGP takes whole seconds."""
from __future__ import annotations

DEFAULT_KEEPALIVE_MS = 10_000
DEFAULT_HOLD_MS = 30_000


def _ms(peer: dict, name: str, default: int) -> int:
    if f"{name}_ms" in peer:
        return peer[f"{name}_ms"]
    if name in peer:              # entries written before 0.9 give seconds
        return peer[name] * 1000
    return default


def timers(peer: dict) -> tuple[int, int]:
    """(keepalive, hold) in seconds."""
    keepalive_ms = _ms(peer, "keepalive", DEFAULT_KEEPALIVE_MS)
    hold_ms = _ms(peer, "hold", DEFAULT_HOLD_MS)
    return int(keepalive_ms / 1000), int(hold_ms / 1000)
