#!/usr/bin/env python3
"""Does any built page show a reader our own file names or commit numbers?

On 2026-12-24 246 pages did: "scripts/robots_2026_08_06.py (robots.py at app commit 07104ff)" on the AI crawler pages
and "backend/seo_engine/checks/content.py, revision 0bb8e8d3" on the check pages. They mean nothing to a reader.

It reads the words a page shows, its title, its descriptions and its structured data. A script a page tells the reader
to save and run is named in ALLOWED with its page.

    python3 scripts/verify_no_internal_names.py
"""
from __future__ import annotations

import html
import re
import sys
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"

INTERNAL = re.compile(
    r"seo_engine"
    r"|\b(?:backend|scripts|tests|src-tauri)/[\w./-]+"
    r"|\b[\w-]+\.(?:py|rs|mjs)\b"
    r"|\b(?:commit|revision)\s+(?=[0-9a-f]*\d)[0-9a-f]{7,40}\b"
    r"|/Users/", re.I)

#: page -> names it may show, because the reader makes or already has that file.
ALLOWED = {"learn/what-is-claudebot/index.html": {"check.py"}}

_CODE = re.compile(r"(?is)<style\b.*?</style>|<script\b(?![^>]*ld\+json)[^>]*>.*?</script>")
_META = re.compile(r"""(?is)<meta\b[^>]*\bcontent=(?:"([^"]*)"|'([^']*)')""")


def shown(page: str) -> str:
    page = _CODE.sub(" ", page)
    metas = " ".join(a or b for a, b in _META.findall(page))
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", page) + " " + metas).split())


def faults(name: str, page: str) -> list[str]:
    allowed = ALLOWED.get(name, set())
    return [m[0] for m in INTERNAL.finditer(shown(page)) if m[0] not in allowed]


def main() -> int:
    pages = sorted(SITE.rglob("*.html"))
    if not pages:
        print("FAIL  no built pages to read")
        return 1
    bad = {}
    for path in pages:
        name = path.relative_to(SITE).as_posix()
        found = faults(name, path.read_text(encoding="utf-8"))
        if found:
            bad[name] = found
    for name, found in bad.items():
        print(f"FAIL  {name} shows a reader {', '.join(sorted(set(found)))}")
    if bad:
        return 1
    print(f"ok    {len(pages)} pages, none shows our file names or commit numbers")
    return 0


if __name__ == "__main__":
    sys.exit(main())
