#!/usr/bin/env python3
"""Build offline and check the thank-you offers against the sale master and base page."""

from datetime import datetime, timedelta, timezone
from html import unescape
import json
import os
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
SALES = re.compile(r"\bvar SALES\s*=\s*(\[.*?\])\s*;", re.S)
OFFER_LIST = re.compile(r"<h2>Also from Kerr &amp; Company</h2>\s*<ul\b[^>]*>(.*?)</ul>", re.S)
OFFER_LINE = re.compile(r"<li data-sister-offer>.*?</li>", re.S)
LINK = re.compile(rb"<a\s[^>]*>.*?</a>", re.I | re.S)
BANNED = re.compile(
    r"%|\b(?:code|HOLIDAY|NEWYEAR(?:27)?|percent|save|saving|was|off|half|discount|regular\s+price|normally|hurry)\b"
    r"|\bonly\s+(?:\d[\d,.]*|N)\s+left\b|</?(?:s|del)(?=[\s/>])|line-through|\.\s*\.",
    re.I,
)
BASE_PRICES = ("$19 once.", "$39 once.")
LIST_PRICES = ("$29.99 once.", "$39 once.")
BASE_CRISP_PRICE = "4K on your own Mac or PC. $19 once. <a "


def check_master():
    master = os.environ.get("SALE_BAR_MASTER")
    if not master or not Path(master).is_file():
        print("Skipped sale table comparison: SALE_BAR_MASTER is unset or missing.")
        return
    tables = SALES.findall(Path(master).read_text())
    assert len(tables) == 1, "Expected one master SALES table"
    read = "const vm = require('node:vm'); console.log(JSON.stringify(vm.runInNewContext(process.argv[1])))"
    expected = json.loads(subprocess.check_output(["node", "-e", read, tables[0]], text=True))
    assert render.OFFER["sales"] == expected, "SALES differs from the master"


def test_offer_calendar():
    check_master()
    holiday, january = render.OFFER["sales"]
    first = datetime.fromtimestamp(holiday["starts"] / 1000, timezone.utc)
    last = datetime.fromtimestamp(holiday["ends"] / 1000, timezone.utc)
    start = datetime.fromtimestamp(january["starts"] / 1000, timezone.utc)
    end = datetime.fromtimestamp(january["ends"] / 1000, timezone.utc)
    second, ms = timedelta(seconds=1), timedelta(milliseconds=1)
    assert start == last + second == datetime(2026, 12, 25, 5, tzinfo=timezone.utc)
    assert end == datetime(2027, 2, 1, 5, tzinfo=timezone.utc)
    assert (holiday["endsShort"], january["endsShort"]) == ("December 24", "January 31")
    sister_prices = ("Only $9.99", "Only $16.99")
    checkout = {
        "December 24": ("Only $19.99 until December 24", 1999, "2026-12-24", "only $34.99 until December 24. Then $69"),
        None: ("$39 once.", 3900, None, "for $69 once"),
        "January 31": ("Only $19.99 until January 31", 1999, "2027-01-31", "only $34.99 until January 31. Then $69"),
    }
    cases = (
        (first - second, None, LIST_PRICES),
        (first, holiday, sister_prices),
        (first.replace(minute=0, second=0) + timedelta(hours=1), holiday, sister_prices),
        (last - second, holiday, sister_prices),
        (last - ms, holiday, sister_prices),
        (last, None, LIST_PRICES),
        (last + ms, None, LIST_PRICES),
        (last + second - ms, None, LIST_PRICES),
        (datetime(2026, 12, 31, 12, tzinfo=timezone.utc), january, sister_prices),
        (start, january, sister_prices),
        (end - second, january, sister_prices),
        (end - second + ms, january, sister_prices),
        (end - ms, january, sister_prices),
        (end, None, LIST_PRICES),
        (end + ms, None, LIST_PRICES),
        (end + second, None, LIST_PRICES),
        (end + timedelta(hours=3) - ms, None, LIST_PRICES),
        (end + timedelta(hours=3), None, LIST_PRICES),
        (end.replace(hour=0) + timedelta(days=120), None, LIST_PRICES),
    )
    for moment, sale, prices in cases:
        actual = render.snapshot(moment)
        expected = checkout[sale and sale["endsShort"]]
        assert (actual["text"], actual["cents"], actual["valid"], actual["labels"]["bundle"]) == expected, moment
        if sale:
            assert actual["sale"]["ends"] == sale["ends"], moment
            assert "code" not in actual["sale"] and "bp" not in actual["sale"], moment
            assert actual["labels"] == render.OFFER["variants"][1 if sale == holiday else 2], moment
            prices = tuple(f'{price} until {sale["endsShort"]}' for price in prices)
        else:
            assert actual["sale"] is None, moment
            assert actual["labels"] == render.OFFER["variants"][0], moment
        assert tuple(actual["labels"][key] for key in ("crisp", "outlier")) == prices, moment
        later = ("Then $29.99.", "Then $39.") if sale else ("", "")
        assert tuple(actual["sisterThen"][key] for key in ("crisp", "outlier")) == later, moment
    print(f"Checked {len(cases)} thank-you clocks")


def visible(markup):
    return unescape(re.sub(r"<[^>]+>", "", markup))


def main():
    node = shutil.which("node")
    if not node:
        raise SystemExit("Node.js is required to run the thank-you sale script test.")

    test_offer_calendar()
    with tempfile.TemporaryDirectory(prefix="test-thank-you-sale-lines-") as temporary:
        destination = Path(temporary)
        scratch_copy(destination)
        page_path = destination / PAGE
        page_path.unlink(missing_ok=True)
        env = environment(destination)
        if "DOCKET_OFFER_NOW" in os.environ:
            env["DOCKET_OFFER_NOW"] = os.environ["DOCKET_OFFER_NOW"]
        run(destination, [sys.executable, "-B", "scripts/build.py"], env, quiet=True)
        raw = page_path.read_bytes()

    base = subprocess.check_output(["git", "show", f"{BASE}:{PAGE}"], cwd=ROOT)
    # The checkout update added one Buy Pro button for free users (src=thank-you-pro, built by
    # build.py's checkout_cta). It is the only link allowed to differ from the base page; it must appear once.
    pro = [link for link in LINK.findall(raw) if b'href="/buy/?src=thank-you-pro"' in link]
    assert len(pro) == 1, "Expected exactly one thank-you Buy Pro link"
    # The 27 Dec home header replaces both menus. Check its links separately
    # and keep comparing every other link to the original thank-you page.
    home = subprocess.check_output(["git", "show", "348a14df14:site/index.html"], cwd=ROOT)
    start = b'<main id="main">'
    # 31 Dec: the plain Buy link became the filled button, last in the row. That one move is
    # the only difference allowed; name, target, count tags and order stay pinned.
    plain = b'<a href="/download/#buy" data-ev="Buy" data-ev-button="nav">Buy</a>'
    button = b'<a class="btn" href="/download/#buy" data-ev="Buy" data-ev-button="nav">Get Check Engine</a>'
    header = LINK.findall(home.split(start)[0])
    assert header.count(plain) == 1, "Expected one plain Buy link in the pinned header"
    header.remove(plain)
    assert LINK.findall(raw.split(start)[0]) == [*header, button], "A header link changed from the pinned header"
    footer_added = (b'<a href="/for/">For you</a>', b'<a href="/best/">Best-of lists</a>', b'<a href="/how-to/">How-to fixes</a>',
                    b'<a href="https://kerrandcompanyholdings.com/affiliates/" rel="nofollow noopener">Earn with us</a>',
                    b'<a href="/pricing/">Price</a>', b'<a href="/facts/">Facts</a>')
    # The page's own Download button opens a new tab: the key is no longer in the address, so leaving the page loses it.
    same_tab = b'<a class="btn" href="/download/">Download Check Engine</a>'
    new_tab = b'<a class="btn" href="/download/" target="_blank" rel="noopener">Download Check Engine</a>'
    assert raw.count(new_tab) == 1 and same_tab in base, "Expected one Download button that keeps this page open"
    assert [link for link in LINK.findall(raw.split(start)[1]) if link not in pro and link not in footer_added] == \
        [link.replace(same_tab, new_tab) for link in LINK.findall(base.split(start)[1])], \
        "A thank-you link changed from the base page"

    page = raw.decode("utf-8")
    block = OFFER_LIST.search(page)
    base_page = subprocess.check_output(["git", "show", f"{OFFER_BASE}:{PAGE}"], cwd=ROOT).decode("utf-8")
    assert base_page.count(BASE_CRISP_PRICE) == 1, "The base page no longer shows the 4 December Crisp price"
    base_block = OFFER_LIST.search(base_page)
    assert block and base_block, "Missing sister offers"
    # The checkout update moved the thank-you prices onto the shared sale script on purpose:
    # render.py stopped skipping thank-you, the inline SALES table went, and each price is a data-checkout-price
    # span that /checkout-offers.js fills in. What a visitor reads with JavaScript off must still match the base page.
    expected = visible(base_block[1])
    copy = visible(block[1])
    for app, old in zip(("crisp", "outlier"), BASE_PRICES):
        price = render.OFFER["labels"][app].rstrip(".") + "."
        if render.OFFER["sisterThen"][app]:
            price += " " + render.OFFER["sisterThen"][app]
        expected = expected.replace(old, price)
        assert copy.count(price) == 1
        copy = copy.replace(price, "")
    assert visible(block[1]) == expected, "The no-JavaScript offers changed"
    assert not BANNED.search(block[1]), "Banned copy or markup in the static offers"
    assert re.search(r'<script src="/checkout-offers\.js\?v=[a-f0-9]{16}" data-app="checkengine" defer integrity="sha384-[A-Za-z0-9+/]{64}">', page), \
        "The thank-you page loads the shared sale script (11 Dec decision)"
    lines = OFFER_LINE.findall(block[1])
    assert len(lines) == len(OFFER_LINE.findall(base_block[1])) == 2, "Expected two sister offers"
    assert [re.findall(r'data-checkout-price="(\w+)"', line) for line in lines] == [["crisp"], ["outlier"]], \
        "Each sister offer carries one live price span"
    # The text the sale script writes into these spans at each sale stage is checked in a real browser by
    # scripts/test_home_phone_first_screen_is_steady.py (checkOtherPages covers /thank-you/).

    for sale in render.OFFER["sales"]:
        for forbidden in ("27% off", "with code " + sale["code"], "with\ncode " + sale["code"] + "X",
                          "was $29.99", "save $20", "<del>$29.99</del>", "<s>$39</s>", "line-through"):
            assert BANNED.search(forbidden), forbidden

    print("THANK-YOU SALE LINES ok: base links plus one Buy Pro, no-script offers, shared sale script")


if __name__ == "__main__":
    main()
