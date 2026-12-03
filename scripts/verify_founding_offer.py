#!/usr/bin/env python3
"""Check the built site for any trace of the closed founding offer.

    python3 scripts/verify_founding_offer.py
    python3 scripts/verify_founding_offer.py --self-test

Visible founding or sale copy, the old code, the sale bar's mount and a
founding block in offer.json all fail. The gate reads local files only.
The --offline flag is still accepted and has the same effect as a plain run.
"""
from __future__ import annotations

import html
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
sys.path.insert(0, str(ROOT / "scripts"))

MOUNT = re.compile(r"<div\s+data-founding(?=[\s>])")


def visible(page: str) -> str:
    page = re.sub(r"<(script|style|template|noscript)\b[^>]*>.*?</\1>", " ", page, flags=re.S | re.I)
    page = re.sub(r"<!--.*?-->", " ", page, flags=re.S)
    return html.unescape(re.sub(r"<[^>]+>", " ", page))


def shows_founding(name: str, text: str, price: str, code: str) -> str:
    """Why this built file shows the founding offer, or ''."""
    if name.endswith(".html"):
        if MOUNT.search(text):
            return "the founding bar's mount"
        seen = visible(text)
    elif name.endswith("offer.json"):
        return "a founding block in offer.json" if (json.loads(text) or {}).get("founding") else ""
    elif name.endswith(".txt"):
        seen = visible(text)
    else:
        return ""
    if code in seen:
        return f"{code!r} in its text"
    # Our own sentence always reads "$19.99 once through December 2". A rival's "$19.99 a month" (Squirrly's plan, read 20 Nov 2026)
    # is not our offer: matching the bare figure would stop the 3 December deploy on a coincidence (found by the price-flip review).
    if re.search(re.escape(price) + r"\s+once\b", seen):
        return f"{price + ' once'!r} in its text"
    # The bundle's "while founding prices last" and any other founding-price sentence without the figure. Our line is
    # "Black Friday sale: $X once ..."; a rival's "Black Friday price shown on 20 November" (Slim SEO) is a vendor fact, not ours.
    if re.search(r"founding price|black friday sale:|launch price", seen, flags=re.I):
        return "'founding price', 'launch price' or 'Black Friday sale:' in its text"
    return ""


def problems(files: dict[str, str], price: str, code: str) -> list[str]:
    fails = []
    for name, text in sorted(files.items()):
        if name.endswith((".html", ".txt")):
            seen = visible(text)
            if re.search(r"\bfounding\b", seen, re.I):
                fails.append(f"/{name}: visible FOUNDING is forbidden")
            if re.search(re.escape(code), seen, re.I):
                fails.append(f"/{name}: visible {code} is forbidden")
        if why := shows_founding(name, text, price, code):
            fails.append(f"/{name}: {why}")
    return fails


def self_test() -> int:
    price, code = "$19.99", "FOUNDINGDOCKET"
    for text in (
        "Black Friday sale: <strong>$19.99 once</strong> through December 2. Then $39.",
        "$19.99 once",
        code,
        "founding price",
        "launch price",
        "Black Friday sale:",
    ):
        assert problems({"index.html": f"<p>{text}</p>"}, price, code), text
    assert problems({"index.html": '<div data-founding hidden></div>'}, price, code)
    assert problems({"offer.json": json.dumps({"founding": {"code": code}})}, price, code)
    assert not problems({"offer.json": '{"founding": null}'}, price, code)

    for text in ("$19.99 a month", "Black Friday price shown on 20 November"):
        assert not problems({"index.html": f"<p>{text}</p>"}, price, code), text

    for name in ("index.html", "llms.txt"):
        for banned in ("FOUNDING", "Founding", "founding", code, code.lower()):
            assert any("visible" in f for f in problems({name: f"<p>{banned}</p>"}, price, code)), banned
        hidden = (f'<script>{code} FOUNDING</script><style>founding</style><template>{code}</template>'
                  f'<p title="founding price {code}" data-founding-until="2026">Plain text</p>')
        assert not problems({name: hidden}, price, code), "hidden names and attributes pass"

    print("FOUNDING OFFER self-test ok")
    return 0


def main() -> int:
    if "--self-test" in sys.argv:
        return self_test()
    import render as R
    files = {p.relative_to(SITE).as_posix(): p.read_text(errors="ignore")
             for p in sorted(SITE.rglob("*")) if p.is_file() and p.suffix in (".html", ".txt", ".json")
             and (p.suffix != ".json" or p.name == "offer.json")}
    fails = problems(files, R.FOUNDING_NOW, R.FOUNDING_CODE)
    for f in fails:
        print(f"  FAIL  {f}")
    if fails:
        return 1
    print("FOUNDING OFFER ok")
    return 0


if __name__ == "__main__":
    sys.exit(main())
