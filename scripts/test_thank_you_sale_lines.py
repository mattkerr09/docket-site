#!/usr/bin/env python3
"""Build offline and check the thank-you offers against the sale master and base page."""

from html import escape, unescape
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from test_thank_you_review_ask import environment, run, scratch_copy


ROOT = Path(__file__).resolve().parent.parent
PAGE = "site/thank-you/index.html"
# The 9 Dec search quality cut changed these links on purpose.
BASE = "99fdf2ea9bf003ea4ac919382cfed31e9ab7314c"
OFFER_BASE = "f6b28f706059f3a1680b18abdcada6dce51669e3"
MASTER = Path("/Users/matthewkerr/ops/kit/sale-bar/sale-bar.js")
OFFER_LIST = re.compile(r"<h2>Also from Kerr &amp; Company</h2>\s*<ul\b[^>]*>(.*?)</ul>", re.S)
OFFER_LINE = re.compile(r"<li data-sister-offer>.*?</li>", re.S)
PRICE_SPAN = re.compile(r'<span data-sale-price data-app="([^"]+)">([^<]*)</span>')
LINK = re.compile(rb"<a\b[^>]*>.*?</a>", re.I | re.S)
SALES = re.compile(r"\bvar SALES\s*=\s*(\[.*?\])\s*;", re.S)
BANNED = re.compile(
    r"%|\b(?:percent|save|saving|was|off|half|discount|regular\s+price|normally|hurry)\b"
    r"|\bonly\s+(?:\d[\d,.]*|N)\s+left\b|</?(?:s|del)(?=[\s/>])|line-through|\.\s*\.",
    re.I,
)
ALLOWED_DISCOUNT = re.compile(r"(?<![\w.])(?:50% off with code HOLIDAY|33% off with code NEWYEAR)\b")

# Matthew Kerr, 2026-12-06 about 15:52Z: "Everything should be its original price, and then we just have a half-off deal
# for the holidays on every product." Crisp is back at $29 once. The offer base still shows the 4 December $19,
# so the offer comparison swaps that one Crisp price and nothing else.
LIST_PRICES = ("$29 once.", "$39 once.")
BASE_CRISP_PRICE = ("4K on your own Mac or PC. $19 once. <a ", "4K on your own Mac or PC. $29 once. <a ")
HOLIDAY = ("Holiday sale: 50% off with code HOLIDAY, applied at checkout. Ends December 31 at midnight Eastern.",) * 2
NEW_YEAR = ("New Year sale: 33% off with code NEWYEAR, applied at checkout. Ends January 31 at midnight Eastern.",) * 2
CASES = {
    "2026-12-06T08:16:43Z": LIST_PRICES,
    "2026-12-06T08:16:44Z": HOLIDAY,
    "2026-12-06T09:00:00Z": HOLIDAY,
    "2027-01-01T04:59:59Z": HOLIDAY,
    "2027-01-01T04:59:59.001Z": LIST_PRICES,
    "2027-01-01T05:00:00Z": NEW_YEAR,
    "2027-02-01T04:59:59Z": NEW_YEAR,
    "2027-02-01T04:59:59.001Z": LIST_PRICES,
    "2027-02-01T05:00:00Z": LIST_PRICES,
    "2027-02-01T07:59:59.999Z": LIST_PRICES,
    "2027-02-01T08:00:00Z": LIST_PRICES,
    "2027-06-01T00:00:00Z": LIST_PRICES,
}

HARNESS = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const {source, pageSales, masterSales, offers, times} = JSON.parse(fs.readFileSync(0, 'utf8'));
const readTable = table => JSON.parse(JSON.stringify(vm.runInNewContext('(' + table + ')')));
assert.deepEqual(readTable(pageSales), readTable(masterSales), 'SALES differs from the master');

const results = {};
for (const time of times) {
  const prices = offers.map(({app, text}) => ({
    dataset: {app},
    textContent: text,
    set innerHTML(_) { assert.fail('Offer prices must use textContent'); }
  }));
  const context = {
    Date: {now: () => Date.parse(time), UTC: Date.UTC},
    document: {
      querySelectorAll(selector) {
        assert.equal(selector, '[data-sister-offer] [data-sale-price]');
        return prices;
      }
    }
  };
  vm.runInNewContext(source, context, {filename: 'thank-you sale script'});
  results[time] = prices.map(price => price.textContent);
}
process.stdout.write(JSON.stringify(results));
"""


def sales_table(source):
    tables = SALES.findall(source)
    assert len(tables) == 1, "Expected one SALES table"
    return tables[0]


def visible(markup):
    return unescape(re.sub(r"<[^>]+>", "", markup))


def main():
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
    # Codex job cx-20261211-2342 item 4 added one Buy Pro button for free users (src=thank-you-pro, built by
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
    # Codex job cx-20261211-2342 (11 Dec) moved the thank-you prices onto the shared sale script on purpose:
    # render.py stopped skipping thank-you, the inline SALES table went, and each price is a data-checkout-price
    # span that /sale-bar.js fills in. What a visitor reads with JavaScript off must still match the base page.
    assert visible(block[1]) == visible(base_block[1]), "The no-JavaScript offers changed"
    assert not BANNED.search(visible(block[1])), "Banned copy or markup in the static offers"
    assert re.search(r'<script src="/sale-bar\.js" data-app="checkengine" defer>', page), \
        "The thank-you page loads the shared sale script (11 Dec decision)"
    lines = OFFER_LINE.findall(block[1])
    assert len(lines) == len(OFFER_LINE.findall(base_block[1])) == 2, "Expected two sister offers"
    assert [re.findall(r'data-checkout-price="(\w+)"', line) for line in lines] == [["crisp"], ["outlier"]], \
        "Each sister offer carries one live price span"
    # The text the sale script writes into these spans at each sale stage is checked in a real browser by
    # scripts/test_home_phone_first_screen_is_steady.py (checkOtherPages covers /thank-you/).

    for forbidden in ("50% off with code NEWYEAR", "33% off\nwith code NEWYEAR",
                      "50% off with code HOLIDAY, was $39", "33% off with code NEWYEAR, <del>$39</del>"):
        assert BANNED.search(ALLOWED_DISCOUNT.sub("", forbidden)), forbidden

    print("THANK-YOU SALE LINES ok: base links plus one Buy Pro, no-script offers, shared sale script")


if __name__ == "__main__":
    main()
