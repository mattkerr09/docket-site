#!/usr/bin/env python3
"""Build offline and check the bundle prices on pricing and download."""

from html import unescape
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from test_thank_you_review_ask import environment, run, scratch_copy


ROOT = Path(__file__).resolve().parent.parent
# The 9 Dec search quality cut changed these links on purpose.
BASE = "99fdf2ea9bf003ea4ac919382cfed31e9ab7314c"
MASTER = Path.home() / "ops" / "kit" / "sale-bar" / "sale-bar.js"
PRICE_SPAN = re.compile(rb'<span data-bundle-price>([^<]*)</span>')
SALE_SCRIPT = re.compile(rb'<script id="bundle-sale-price">(.*?)</script>', re.S)
LINKS = re.compile(rb'<a(?=\s|>)[^>]*>.*?</a>|<link(?=\s|>)[^>]*>', re.I | re.S)
OLD_DOWNLOAD_LABEL = re.compile(rb'(<a\b[^>]*data-ev="Download"[^>]*>)Try it free( for Windows)?</a>')
JSON_LD = re.compile(rb'<script type="application/ld\+json">.*?</script>', re.S)
PRICING_AUDIT_LINKS = [
    b'<a href="/for/agencies/">how to put your name on agency reports</a>',
    b'<a href="/best/white-label-seo-audit-tools/">compare white-label reporting tools</a>',
]
LEADS = {
    "pricing": "All three apps, Check Engine SEO, Crisp and Outlier, ",
    "download": "Or all three of our apps, Check Engine SEO, Crisp and Outlier, ",
}


def visible(fragment):
    return unescape(re.sub(rb"<[^>]+>", b"", fragment).decode("utf-8"))


def fixture(destination, route, lead):
    path = f"site/{route}/index.html"
    raw = (destination / path).read_bytes()
    base = subprocess.check_output(["git", "show", f"{BASE}:{path}"], cwd=ROOT)
    base = OLD_DOWNLOAD_LABEL.sub(
        lambda match: match[1] + b'Download for ' + (b'Windows' if match[2] else b'Mac') + b'</a>', base)
    base_links = LINKS.findall(PRICE_SPAN.sub(rb"\1", base))
    links = LINKS.findall(PRICE_SPAN.sub(rb"\1", raw))
    if route == "pricing":
        for link in PRICING_AUDIT_LINKS:
            assert links.count(link) == 1, (path, link)
            links.remove(link)
    assert links == base_links, f"{path}: links changed"
    assert JSON_LD.findall(raw) == JSON_LD.findall(base), f"{path}: JSON-LD changed"

    scripts = list(SALE_SCRIPT.finditer(raw))
    assert len(scripts) == 1, f"{path}: expected one inline bundle sale script"
    script = scripts[0]
    paragraph, = (p for p in re.findall(rb'<p\b[^>]*>(.*?)</p>', raw, re.S) if b"/buy/bundle?" in p)
    spans = list(PRICE_SPAN.finditer(paragraph))
    assert len(spans) == len(PRICE_SPAN.findall(raw)) == 1, f"{path}: expected one bundle price span"
    span = spans[0]
    assert raw.index(span[0]) < script.start(), path
    assert not re.search(rb"</?(?:s|del|strike)\b|line-through", paragraph, re.I), path
    return {
        "path": path,
        "script": script[1].decode("utf-8"),
        "lead": lead,
        "before": visible(paragraph[:span.start()]),
        "price": visible(span[1]),
        "after": visible(paragraph[span.end():]),
    }


NODE_TEST = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const {master, pages} = JSON.parse(fs.readFileSync(0, 'utf8'));
const sales = require(master).SALES.map(({code, bp, starts, ends, endsText}) =>
  ({code, bp, starts, ends, endsText}));

const standard = 'for $79 once';
const holiday = '50% off with code HOLIDAY, applied at checkout until December 31 at midnight Eastern';
const newYear = '33% off with code NEWYEAR, applied at checkout until January 31 at midnight Eastern';
const cases = [
  ['2026-12-06T08:16:43Z', standard],
  ['2026-12-06T08:16:44Z', holiday],
  ['2026-12-06T09:00:00Z', holiday],
  ['2027-01-01T04:59:59Z', holiday],
  ['2027-01-01T04:59:59.001Z', standard],
  ['2027-01-01T05:00:00Z', newYear],
  ['2027-02-01T04:59:59Z', newYear],
  ['2027-02-01T04:59:59.001Z', standard],
  ['2027-02-01T05:00:00Z', standard],
];
const banned = /%|\.\.|\b(?:percent(?:age)?|save|saving|was|off|half|discount|regular price|normally|only \d+ left|hurry)\b/i;
const allowedDiscount = /(?<![\w.])(?:50% off with code HOLIDAY|33% off with code NEWYEAR)\b/g;
for (const text of ['50% off with code NEWYEAR', '33% off\nwith code NEWYEAR',
                    '50% off with code HOLIDAY, was $79', '33% off with code NEWYEAR, hurry']) {
  assert.match(text.replace(allowedDiscount, ''), banned, text);
}

for (const {path, script, lead, before, price, after} of pages) {
  const schedule = script.match(/\bvar sales = (\[[\s\S]*?\]);/);
  assert.ok(schedule, `${path}: missing sale schedule`);
  const pageSales = vm.runInNewContext(`JSON.stringify(${schedule[1]})`);
  assert.deepEqual(JSON.parse(pageSales), sales, `${path}: sale schedule differs from the master`);

  function check(text, expected, label) {
    assert.equal(text, `${lead}${expected}.`, label);
    assert.doesNotMatch(text.replace(allowedDiscount, ''), banned, label);
  }

  check(before + price + after, standard, `${path} without JavaScript`);
  for (const [instant, expected] of cases) {
    const span = {
      textContent: price,
      set innerHTML(value) { throw new Error(`${path}: use textContent for the price`); },
    };
    const document = {
      querySelector(selector) {
        assert.equal(selector, '[data-bundle-price]', path);
        return span;
      },
    };
    vm.runInNewContext(script, {document, Date: {UTC: Date.UTC, now: () => Date.parse(instant)}},
                      {filename: path});
    check(before + span.textContent + after, expected, `${path} at ${instant}`);
  }
}
"""


def main():
    node = shutil.which("node")
    if not node:
        raise SystemExit("Node.js is required to test the bundle price scripts.")
    with tempfile.TemporaryDirectory(prefix="test-bundle-sale-price-") as temporary:
        destination = Path(temporary)
        scratch_copy(destination)
        for route in LEADS:
            (destination / f"site/{route}/index.html").unlink(missing_ok=True)
        run(destination, [sys.executable, "-B", "scripts/build.py"], environment(destination), quiet=True)
        data = {"master": str(MASTER), "pages": [fixture(destination, route, lead) for route, lead in LEADS.items()]}

    subprocess.run([node, "-e", NODE_TEST], input=json.dumps(data), text=True, check=True, cwd=ROOT)
    print("Bundle sale prices match the master and both pages pass all price states")


if __name__ == "__main__":
    main()
