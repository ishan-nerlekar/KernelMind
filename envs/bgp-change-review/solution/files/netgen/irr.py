"""Reads the IRR mirror (RPSL files) and works out what a customer may announce.

The mirror is a directory of *.rpsl files, refreshed nightly. Objects are separated by blank lines.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def mirror_dir() -> Path:
    return Path(os.environ.get("NETGEN_IRR", "/srv/irr"))


@dataclass
class Mirror:
    as_sets: dict[str, list[str]] = field(default_factory=dict)   # set name -> members
    routes: list[tuple[str, int]] = field(default_factory=list)   # (prefix, origin ASN)


def _objects(text: str) -> list[list[tuple[str, str]]]:
    """Split a file into objects, each a list of (attribute, value)."""
    objects, current = [], []
    for line in text.splitlines():
        if not line.strip():
            if current:
                objects.append(current)
            current = []
            continue
        if line.startswith(("#", "%")):
            continue
        if line[0] in " \t+":
            # RPSL continuation line: belongs to the attribute above it.
            if current:
                key, value = current[-1]
                current[-1] = (key, value + " " + line.lstrip("+").strip())
            continue
        key, _, value = line.partition(":")
        current.append((key.strip().lower(), value.strip()))
    if current:
        objects.append(current)
    return objects


def load(directory: Path | None = None) -> Mirror:
    mirror = Mirror()
    for path in sorted((directory or mirror_dir()).glob("*.rpsl")):
        for obj in _objects(path.read_text()):
            kind, name = obj[0]
            attrs: dict[str, list[str]] = {}
            for key, value in obj:
                attrs.setdefault(key, []).append(value)
            if kind == "as-set":
                members = [m.strip() for value in attrs.get("members", []) for m in value.split(",")]
                mirror.as_sets[name.upper()] = [m.upper() for m in members if m]
            elif kind == "route":
                mirror.routes.append((name, int(attrs["origin"][0].upper().removeprefix("AS"))))
    return mirror


def expand(mirror: Mirror, as_set: str) -> list[int]:
    """Every ASN in an as-set, following nested sets."""
    asns: set[int] = set()
    seen: set[str] = set()
    todo = [as_set.upper()]
    while todo:
        name = todo.pop()
        if name in seen:
            continue
        seen.add(name)
        for member in mirror.as_sets.get(name, []):
            if "AS-" in member:
                todo.append(member)
            else:
                asns.add(int(member.removeprefix("AS")))
    return sorted(asns)


@dataclass
class Cone:
    asns: list[int]
    routes: list[tuple[str, int]]   # route objects whose origin is in the cone


def cone(mirror: Mirror, as_set: str) -> Cone:
    asns = expand(mirror, as_set)
    return Cone(asns, sorted(r for r in mirror.routes if r[1] in asns))
