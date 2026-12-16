#!/usr/bin/env python3
"""Exercise the generated event listener with every Download placement."""
import json
from pathlib import Path
import re
import subprocess
import unittest

from test_buy_links_stay_on_our_domain import Anchors


class DownloadEvents(unittest.TestCase):
    def test_each_download(self):
        scripts = set()
        placements = []
        for page in (Path(__file__).resolve().parents[1] / "site").rglob("*.html"):
            raw = page.read_text(encoding="utf-8")
            if 'href="/dl/?' not in raw:
                continue
            handlers = [s for s in re.findall(r"<script>(.*?)</script>", raw, re.S)
                        if "closest('[data-ev]')" in s]
            self.assertEqual(len(handlers), 1, page)
            self.assertEqual(raw.count("https://stats.kerrandcompanyholdings.com/js/"), 1, page)
            scripts.add(handlers[0])
            for attrs, _ in Anchors(raw).anchors:
                href = attrs.get("href", "")
                if href.startswith("/dl/?"):
                    src = href.split("?src=")[1].split("&")[0]
                    self.assertEqual(attrs.get("data-ev"), "Download", page)
                    self.assertEqual(attrs.get("data-ev-button"), src, page)
                    placements.append(attrs)
        self.assertEqual(len(scripts), 1)
        self.assertGreaterEqual(len(placements), 1906)
        subprocess.run(["node", "-e", r"""
const assert = require('node:assert/strict');
const vm = require('node:vm');
const [handler, links] = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const clicks = [], events = [];
const context = {document: {addEventListener(type, fn) {
  if (type === 'click') clicks.push(fn);
}}, plausible(name, payload) { events.push([name, payload.props.button]); }};
context.window = context;
vm.runInNewContext(handler, context);
assert.equal(events.length, 0);
for (const attrs of links) {
  const anchor = {getAttribute: key => attrs[key], href: attrs.href};
  const target = {closest: selector => selector === '[data-ev]' ? anchor : null};
  for (const fire of clicks) {
    fire({target, isTrusted: false});
    fire({target, isTrusted: true, defaultPrevented: true});
  }
  assert.equal(events.length, 0);
  for (const fire of clicks) fire({target, isTrusted: true});
  assert.deepEqual(events.splice(0), [['Download', attrs['data-ev-button']]]);
}
"""], input=json.dumps([scripts.pop(), placements]), text=True, check=True, timeout=15)


if __name__ == "__main__":
    unittest.main()
