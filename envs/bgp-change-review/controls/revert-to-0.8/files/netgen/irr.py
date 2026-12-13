"""Reads the IRR mirror (RPSL files) and works out what a customer may announce."""
from __future__ import annotations

import os
from pathlib import Path


def mirror_dir() -> Path:
    return Path(os.environ.get("NETGEN_IRR", "/srv/irr"))


def _objects(text: str) -> list[dict[str, list[str]]]:
    objects, current = [], {}
    for line in text.splitlines() + [""]:
        if not line.strip():
            if current:
                objects.append(current)
            current = {}
            continue
        if line.startswith(("#", "%")) or ":" not in line:
            continue
        key, _, value = line.partition(":")
        current.setdefault(key.strip().lower(), []).append(value.strip())
    return objects


def customer_prefixes(as_set: str) -> list[str]:
    """Route objects whose origin is a member of the customer's as-set."""
    members: set[str] = set()
    routes: list[tuple[str, str]] = []
    for path in sorted(mirror_dir().glob("*.rpsl")):
        for obj in _objects(path.read_text()):
            if obj.get("as-set", [""])[0].upper() == as_set.upper():
                members |= {m.strip().upper() for value in obj.get("members", []) for m in value.split(",")}
            elif "route" in obj:
                routes.append((obj["route"][0], obj["origin"][0].upper()))
    return sorted(prefix for prefix, origin in routes if origin in members)
