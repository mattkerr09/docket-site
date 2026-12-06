#!/usr/bin/env python3
"""Check the bundle prices in the published pricing and download pages."""

from html import unescape
import json
from pathlib import Path
import re
import shutil
import subprocess


ROOT = Path(__file__).resolve().parent.parent
BASE = "f6b28f706059f3a1680b18abdcada6dce51669e3"
MASTER = Path("/Users/matthewkerr/ops/kit/sale-bar/sale-bar.js")
PRICE_SPAN = re.compile(rb'<span id="bundle-price">([^<]*)</span>')
LINKS = re.compile(rb'<a(?=\s|>)[^>]*>.*?</a>|<link(?=\s|>)[^>]*>', re.I | re.S)
JSON_LD = re.compile(rb'<script type="application/ld\+json">.*?</script>', re.S)
LEADS = {
    "pricing": "All three apps, Check Engine SEO, Crisp and Outlier, for ",
    "download": "Or all three of our apps, Check Engine SEO, Crisp and Outlier, for ",
}


def visible(fragment):
    return unescape(re.sub(rb"<[^>]+>", b"", fragment).decode("utf-8"))


def fixture(route, lead):
    path = f"site/{route}/index.html"
    raw = (ROOT / path).read_bytes()
    base = subprocess.check_output(["git", "show", f"{BASE}:{path}"], cwd=ROOT)
    assert LINKS.findall(PRICE_SPAN.sub(rb"\1", raw)) == LINKS.findall(base), f"{path}: links changed"
    assert JSON_LD.findall(raw) == JSON_LD.findall(base), f"{path}: JSON-LD changed"

    script, = re.findall(rb'<script id="bundle-sale-price">(.*?)</script>', raw, re.S)
    paragraph, = (p for p in re.findall(rb'<p\b[^>]*>(.*?)</p>', raw, re.S) if b"/buy/bundle?" in p)
    span, = PRICE_SPAN.finditer(paragraph)
    assert raw.count(b'id="bundle-price"') == 1, path
    assert raw.index(span[0]) < raw.index(script), path
    assert not re.search(rb"</?(?:s|del|strike)\b|line-through", paragraph, re.I), path
    return {
        "path": path,
        "script": script.decode("utf-8"),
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

const standard = '$79 once';
const holiday = '$48.50 once with code HOLIDAY, applied at checkout until December 31 at midnight Eastern';
const newYear = '$64.99 once with code NEWYEAR, applied at checkout until January 31 at midnight Eastern';
const cases = [
  ['2026-12-06T08:16:43Z', standard],
  ['2026-12-06T08:16:44Z', holiday],
  ['2026-12-06T09:00:00Z', holiday],
  ['2027-01-01T04:59:59Z', holiday],
  ['2027-01-01T05:00:00Z', newYear],
  ['2027-02-01T04:59:59Z', newYear],
  ['2027-02-01T05:00:00Z', standard],
];
const banned = /%|\.\.|\b(?:percent(?:age)?|save|saving|was|off|half|discount|regular price|normally|only \d+ left|hurry)\b/i;

for (const {path, script, lead, before, price, after} of pages) {
  const schedule = script.match(/\bvar sales = (\[[\s\S]*?\]);/);
  assert.ok(schedule, `${path}: missing sale schedule`);
  const pageSales = vm.runInNewContext(`JSON.stringify(${schedule[1]})`);
  assert.deepEqual(JSON.parse(pageSales), sales, `${path}: sale schedule differs from the master`);

  function check(text, expected, label) {
    assert.equal(text, `${lead}${expected}.`, label);
    assert.doesNotMatch(text, banned, label);
  }

  check(before + price + after, standard, `${path} without JavaScript`);
  for (const [instant, expected] of cases) {
    const span = {
      textContent: price,
      set innerHTML(value) { throw new Error(`${path}: use textContent for the price`); },
    };
    const document = {
      getElementById(id) {
        assert.equal(id, 'bundle-price', path);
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
    data = {"master": str(MASTER), "pages": [fixture(route, lead) for route, lead in LEADS.items()]}
    subprocess.run([node, "-e", NODE_TEST], input=json.dumps(data), text=True, check=True, cwd=ROOT)
    print("Bundle sale prices match the master and both pages pass all price states")


if __name__ == "__main__":
    main()
