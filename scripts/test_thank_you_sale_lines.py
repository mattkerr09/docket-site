#!/usr/bin/env python3
"""Build offline and check the thank-you offers against the sale master and base page."""

from datetime import datetime, timezone
from html import unescape
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

import render
from test_thank_you_review_ask import environment, run, scratch_copy


ROOT = Path(__file__).resolve().parent.parent
PAGE = "site/thank-you/index.html"
# The 9 Dec search quality cut changed these links on purpose.
BASE = "99fdf2ea9bf003ea4ac919382cfed31e9ab7314c"
OFFER_BASE = "f6b28f706059f3a1680b18abdcada6dce51669e3"
MASTER = ROOT / "site/sale-bar.js"
OFFER_LIST = re.compile(r"<h2>Also from Kerr &amp; Company</h2>\s*<ul\b[^>]*>(.*?)</ul>", re.S)
OFFER_LINE = re.compile(r"<li data-sister-offer>.*?</li>", re.S)
LINK = re.compile(rb"<a\s[^>]*>.*?</a>", re.I | re.S)
BANNED = re.compile(
    r"%|\b(?:percent|save|saving|was|off|half|discount|regular\s+price|normally|hurry)\b"
    r"|\bonly\s+(?:\d[\d,.]*|N)\s+left\b|</?(?:s|del)(?=[\s/>])|line-through|\.\s*\.",
    re.I,
)
LIST_PRICES = tuple(render.OFFER["variants"][0][key] for key in ("crisp", "outlier"))
BASE_CRISP_PRICE = ("4K on your own Mac or PC. $19 once. <a ", "4K on your own Mac or PC. $29 once. <a ")


def check_table():
    # Exercise the browser export on either side of every scheduled transition.
    assert MASTER.is_file()
    for sale in render.OFFER["sales"]:
        start = datetime.fromtimestamp(sale["starts"] / 1000, timezone.utc)
        end = datetime.fromtimestamp(sale["ends"] / 1000, timezone.utc)
        first, last = render.snapshot(start), render.snapshot(end)
        assert first["sale"]["code"] == sale["code"]
        assert last["labels"] == first["labels"]
        for key in ("crisp", "outlier"):
            assert first["labels"][key].endswith(sale["endsShort"])
            assert first["labels"][key] != render.OFFER["variants"][0][key]


def visible(markup):
    return unescape(re.sub(r"<[^>]+>", "", markup))


def main():
    check_table()
    node = shutil.which("node")
    if not node:
        raise SystemExit("Node.js is required to run the thank-you sale script test.")

    with tempfile.TemporaryDirectory(prefix="test-thank-you-sale-lines-") as temporary:
        destination = Path(temporary)
        scratch_copy(destination)
        page_path = destination / PAGE
        page_path.unlink(missing_ok=True)
        run(destination, [sys.executable, "-B", "scripts/build.py"], environment(destination), quiet=True)
        raw = page_path.read_bytes()

    base = subprocess.check_output(["git", "show", f"{BASE}:{PAGE}"], cwd=ROOT)
    # The checkout update added one Buy Pro button for free users (src=thank-you-pro, built by
    # build.py's checkout_cta). It is the only link allowed to differ from the base page; it must appear once.
    pro = [link for link in LINK.findall(raw) if b'href="/buy/?src=thank-you-pro"' in link]
    assert len(pro) == 1, "Expected exactly one thank-you Buy Pro link"
    assert [link for link in LINK.findall(raw) if link not in pro] == LINK.findall(base), \
        "A thank-you link changed from the base page"

    page = raw.decode("utf-8")
    block = OFFER_LIST.search(page)
    base_page = subprocess.check_output(["git", "show", f"{OFFER_BASE}:{PAGE}"], cwd=ROOT).decode("utf-8")
    assert base_page.count(BASE_CRISP_PRICE[0]) == 1, "The base page no longer shows the 4 December Crisp price"
    base_block = OFFER_LIST.search(base_page.replace(*BASE_CRISP_PRICE))
    assert block and base_block, "Missing sister offers"
    # The checkout update moved the thank-you prices onto the shared sale script on purpose:
    # render.py stopped skipping thank-you, the inline SALES table went, and each price is a data-checkout-price
    # span that /sale-bar.js fills in. What a visitor reads with JavaScript off must still match the base page.
    expected = visible(base_block[1])
    copy = visible(block[1])
    for app, old in zip(("crisp", "outlier"), LIST_PRICES):
        price = render.OFFER["labels"][app].rstrip(".") + "."
        expected = expected.replace(old, price)
        assert copy.count(price) == 1
        copy = copy.replace(price, "")
    assert visible(block[1]) == expected, "The no-JavaScript offers changed"
    assert not BANNED.search(copy), "Banned copy or markup in the static offers"
    assert re.search(r'<script src="/sale-bar\.js" data-app="checkengine" defer>', page), \
        "The thank-you page loads the shared sale script (11 Dec decision)"
    lines = OFFER_LINE.findall(block[1])
    assert len(lines) == len(OFFER_LINE.findall(base_block[1])) == 2, "Expected two sister offers"
    assert [re.findall(r'data-checkout-price="(\w+)"', line) for line in lines] == [["crisp"], ["outlier"]], \
        "Each sister offer carries one live price span"
    # The text the sale script writes into these spans at each sale stage is checked in a real browser by
    # scripts/test_home_phone_first_screen_is_steady.py (checkOtherPages covers /thank-you/).

    for sale, row in zip(render.OFFER["sales"], render.OFFER["variants"][1:]):
        prefix = row["crisp"].split(",")[0]
        allowed = f'{prefix} with code {sale["code"]}'
        wrong_code = next(s["code"] for s in render.OFFER["sales"] if s["code"] != sale["code"])
        for forbidden in (f"{prefix} with code {wrong_code}", allowed + "X", allowed.replace(" with", "\nwith"),
                          allowed + ", was " + LIST_PRICES[0], allowed + " <del>" + LIST_PRICES[0] + "</del>"):
            assert BANNED.search(re.sub(re.escape(allowed) + r"\b", "", forbidden)), forbidden

    print("THANK-YOU SALE LINES ok: base links plus one Buy Pro, no-script offers, shared sale script")


if __name__ == "__main__":
    main()
