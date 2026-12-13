"""Fragment cache (state/cache.json).

Expanding large as-sets is the slow part of a render, so a session's fragment is rebuilt only when
something it depends on has changed.
"""
from __future__ import annotations

import hashlib
import json
from datetime import datetime, timezone

from . import VERSION
from .inventory import ROOT

PATH = ROOT / "state" / "cache.json"


def load() -> dict:
    return json.loads(PATH.read_text()) if PATH.exists() else {}


def save(entries: dict) -> None:
    PATH.parent.mkdir(exist_ok=True)
    PATH.write_text(json.dumps(entries, indent=1, sort_keys=True) + "\n")


def key(router: dict, peer: dict, inputs: str) -> str:
    """Changes whenever the session's inventory entry, its router, its IRR inputs or netgen changes."""
    material = json.dumps([VERSION, router, peer, inputs], sort_keys=True)
    return hashlib.sha1(material.encode()).hexdigest()


def entry(cache_key: str, fragment: dict) -> dict:
    return {"key": cache_key, "built": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "fragment": fragment}
