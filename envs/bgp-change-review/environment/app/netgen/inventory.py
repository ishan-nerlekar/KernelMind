"""Loads inventory/routers.toml and inventory/peers.toml."""
from __future__ import annotations

import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def _load(name: str) -> dict:
    return tomllib.loads((ROOT / "inventory" / name).read_text())


def routers() -> dict[str, dict]:
    """Enabled routers by name."""
    return {name: r for name, r in _load("routers.toml")["routers"].items() if r.get("enabled", True)}


def peers(router: str) -> list[dict]:
    """eBGP sessions of one router, in inventory order."""
    return [p for p in _load("peers.toml")["peers"] if p["router"] == router and p.get("enabled", True)]
