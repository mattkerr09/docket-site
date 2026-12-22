#!/usr/bin/env python3
"""/learn/what-docket-got-wrong/ is gone: its address redirects, and no built page links to it.

    python3 scripts/verify_corrections.py [--self-test]
"""
from __future__ import annotations

import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
OLD = "learn/what-docket-got-wrong/"
NEW = "/learn/audit-tool-accuracy/"
LINK = re.compile(r'href="[^"]*/learn/what-docket-got-wrong/')


def problems(pages: dict) -> list:
    """`pages` maps a path under site/ to its HTML."""
    out = []
    old = pages.get(OLD + "index.html", "")
    if f'content="0; url={NEW}"' not in old:
        out.append(f"{OLD} does not redirect to {NEW}")
    out += [f"{name} still links to /{OLD}" for name, text in sorted(pages.items()) if LINK.search(text)]
    return out


def self_test() -> int:
    good = {OLD + "index.html": f'<meta http-equiv="refresh" content="0; url={NEW}">'}
    linked = dict(good, **{"x.html": f'<a href="/{OLD}#a">a</a>'})
    if problems(good) or not problems(linked) or not problems({}):
        print("FAIL  self-test: the gate does not tell a redirect from a page or a link")
        return 1
    return 0


def main() -> int:
    if "--self-test" in sys.argv and self_test():
        return 1
    found = problems({str(p.relative_to(SITE)): p.read_text(encoding="utf-8") for p in SITE.rglob("*.html")})
    if found:
        print("FAIL  the removed corrections page:")
        for line in found:
            print("   ", line)
        return 1
    print(f"  ok: /{OLD} redirects to {NEW} and nothing links to it")
    return 0


if __name__ == "__main__":
    sys.exit(main())
