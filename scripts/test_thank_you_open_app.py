#!/usr/bin/env python3
"""The thank-you page offers to open the app with the key only for a key the app accepts, and never writes the key into a link."""
from pathlib import Path
import json
import re
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent.parent
KEY = "A1B2C3D4-E5F6-7788-99AA-BBCCDDEEFF00"  # made up
LAPTOP = "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)"
DOM = """
const [ret, agent, script] = JSON.parse(require('fs').readFileSync(0, 'utf8'));
const nodes = {}, clicks = {};
for (const id of ['ty-key', 'ty-key-wrap', 'ty-key-head', 'ty-open', 'ty-open-wrap', 'ty-pro', 'ty-lede', 'ty-activate'])
  nodes[id] = {hidden: id.endsWith('-wrap'), textContent: '', addEventListener: (type, run) => { clicks[id] = run; }};
const store = {getItem: () => null, setItem: () => {}, removeItem: () => {}};
const window = {__dkReturn: ret, location: {href: 'start'}};
const document = {getElementById: id => nodes[id] || null, querySelector: () => null, querySelectorAll: () => [],
  createElement: () => ({}), head: {appendChild: () => {}}, addEventListener: () => {}};
new Function('window', 'document', 'navigator', 'sessionStorage', 'localStorage', 'location', 'fetch', script)(
  window, document, {userAgent: agent}, store, store, window.location, () => new Promise(() => {}));
const before = window.location.href;
if (clicks['ty-open']) clicks['ty-open']();
console.log(JSON.stringify({shown: !nodes['ty-open-wrap'].hidden, before, after: window.location.href, key: nodes['ty-key'].textContent}));
"""


def main():
    node = shutil.which("node")
    assert node, "Node.js is required to run the thank-you page's script"
    page = (ROOT / "site/thank-you/index.html").read_text(encoding="utf-8")
    assert '<p id="ty-open-wrap" hidden><button type="button" class="btn" id="ty-open">' in page
    assert not re.search(r'<a\b[^>]*checkengine:', page), "a link would hold the key where the click listeners read it"
    script = next(s for s in re.findall(r"<script>(.*?)</script>", page, re.S) if "ty-open" in s)

    def visit(ret, agent=LAPTOP):
        out = subprocess.run([node, "-e", DOM], input=json.dumps([ret, agent, script]), text=True, capture_output=True, check=True)
        return json.loads(out.stdout)

    paid = {"status": "succeeded", "license_key": KEY}
    assert visit(paid) == {"shown": True, "before": "start", "after": f"checkengine://activate?key={KEY}", "key": KEY}
    for ret, agent in ((paid, "Mozilla/5.0 (iPhone; CPU iPhone OS 18_0 like Mac OS X)"),
                       ({"status": "failed", "license_key": KEY}, LAPTOP), ({"status": "succeeded"}, LAPTOP),
                       ({**paid, "license_key": KEY + "&go=1"}, LAPTOP), ({**paid, "license_key": "<b>x</b>"}, LAPTOP),
                       ({**paid, "license_key": KEY + "\n"}, LAPTOP)):
        got = visit(ret, agent)
        assert not got["shown"] and got["after"] == "start", (ret, agent, got)
    print("THANK-YOU OPEN APP ok: one accepted key shape, a press each time, no link that holds the key")


if __name__ == "__main__":
    sys.exit(main())
