"""Paths excluded from search as decided on 2 December 2026."""

import json
from functools import lru_cache
from pathlib import Path

LIST = Path(__file__).resolve().parent.parent / "data" / "noindex-2026-12.json"


@lru_cache(maxsize=1)
def paths() -> frozenset[str]:
    listed = json.loads(LIST.read_text(encoding="utf-8"))["paths"]
    unique = frozenset(listed)
    if len(unique) != len(listed):
        raise ValueError(f"Duplicate paths in {LIST.name}")
    return unique
