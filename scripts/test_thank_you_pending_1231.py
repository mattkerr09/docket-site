#!/usr/bin/env python3
"""Run the generated checkout return scripts offline and check the page against its generator."""

import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from urllib.parse import urlencode, urlsplit

from test_thank_you_review_ask import Page, environment


ROOT = Path(__file__).resolve().parent.parent
PAGE = Path("site/thank-you/index.html")
KEY = "A1B2C3D4-E5F6-7788-99AA-BBCCDDEEFF00"
HEADER_BUY = '.masthead a[data-ev="Buy"][data-ev-button="nav"]'
RETRY_ATTRIBUTE = "data-checkout-retry"
BUY_IDS = ("nav", "thank-you-pro", "ty-docket-xsell-crisp", "ty-docket-xsell-outlier")
BUY_LABELS = ("Get Check Engine", "Buy Pro", "Buy Crisp", "Buy Outlier")
FAILED = (
    "That payment did not go through",
    "You can try Buy Pro below, or email support@checkengineseo.com for help.",
    True,
    True,
)
PENDING = (
    "Your payment is not finished yet",
    "Please don't pay again now. If your payment goes through, your license key comes by email. "
    "Nothing after a day, or your bank shows a charge? Email support@checkengineseo.com for help.",
    False,
    False,
)
PROCESSING = (
    "Your payment is being processed",
    "Please don’t pay again. Your license key comes by email as soon as it is done. "
    "Email support@checkengineseo.com for help.",
    False,
    False,
)
CASES = {
    "failed": FAILED,
    "cancelled": FAILED,
    "canceled": FAILED,
    "requires_payment_method": FAILED,
    "requires_customer_action": PENDING,
    "requires_confirmation": PENDING,
    "processing": PROCESSING,
    "requires_merchant_action": PROCESSING,
    "requires_capture": PROCESSING,
    "requires_a_future_step": PROCESSING,
    "partially_captured": PROCESSING,
    "an_unknown_status": PROCESSING,
    "succeeded": ("Thank you", "Your payment went through. The receipt comes by email from Dodo Payments.", False, False),
    "": ("Thank you", "If you paid, Dodo Payments sends your receipt and license key by email.", False, True),
}

DOM = """
const fs = require('node:fs');
const vm = require('node:vm');
const {scripts, nodes, heading, statuses, key, retryAttribute} = JSON.parse(fs.readFileSync(0, 'utf8'));

async function visit(status) {
  const elements = JSON.parse(JSON.stringify(nodes));
  const attributes = new Map();
  const h1 = {textContent: heading};
  const query = new URLSearchParams(status ? {status, license_key: key, payment_id: 'fixture-payment'} : {});
  const location = {search: query.size ? '?' + query : '', pathname: '/thank-you/', hash: ''};
  const window = {location};
  const events = [];
  const stored = new Map();
  const lookups = [];
  const fetch = url => {
    lookups.push(url);
    return Promise.resolve({ok: true, json: () => Promise.resolve({amount: 1})});
  };
  window.fetch = fetch;
  const context = vm.createContext({
    window, location, URLSearchParams, fetch,
    history: {replaceState: () => { location.search = ''; }},
    navigator: {userAgent: 'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)'},
    document: {documentElement: {setAttribute: (name, value) => attributes.set(name, value)},
      getElementById: id => elements[id] || null, querySelector: q => q === 'h1' ? h1 : null},
    localStorage: {getItem: k => stored.get(k) ?? null, setItem: (k, v) => stored.set(k, v)},
    plausible: name => events.push(name),
    setTimeout: () => {},
  });
  elements['ty-open'].addEventListener = () => {};
  for (const script of scripts) vm.runInContext(script, context);
  await new Promise(setImmediate);
  return {heading: h1.textContent, lede: elements['ty-lede'].textContent,
    headerBuy: attributes.has(retryAttribute), proBuy: !elements['ty-pro'].hidden,
    key: elements['ty-key'].textContent, keyVisible: !elements['ty-key-wrap'].hidden,
    openVisible: !elements['ty-open-wrap'].hidden, events, lookups: lookups.length, stored: [...stored.keys()],
    search: location.search};
}

Promise.all(statuses.map(visit)).then(rows => console.log(JSON.stringify(rows))).catch(error => {
  console.error(error);
  process.exitCode = 1;
});
"""


def check_first_paint(raw):
    head, _, body = raw.partition("</head>")
    html = next(attrs for tag, attrs in Page(head).tags if tag == "html")
    assert RETRY_ATTRIBUTE not in html, "Retry must be off in the served HTML"
    retry_styles = [style.strip() for style in re.findall(r"<style>(.*?)</style>", head, re.S)
                    if RETRY_ATTRIBUTE in style]
    assert retry_styles == [f"html:not([{RETRY_ATTRIBUTE}]) {HEADER_BUY} {{ visibility: hidden; }}"], \
        "The served retry style must hide only the header Buy link"
    buys = [attrs["data-ev-button"] for tag, attrs in Page(body).tags
            if tag == "a" and attrs.get("data-ev") == "Buy"]
    assert buys == list(BUY_IDS), buys


def check_statuses(raw):
    node = shutil.which("node")
    assert node, "Node.js is required to run the thank-you page's scripts"
    inline_scripts = re.findall(r"<script>(.*?)</script>", raw, re.S)
    scripts = [next(script for script in inline_scripts if marker in script)
               for marker in ("window.__dkReturn = keep;", "var ret = window.__dkReturn")]
    nodes = {}
    for id_ in ("ty-lede", "ty-pro", "ty-activate", "ty-key", "ty-key-wrap", "ty-key-head", "ty-open", "ty-open-wrap"):
        element = re.search(rf'<[^>]+\bid="{id_}"([^>]*)>([^<]*)', raw)
        assert element, f"Missing #{id_}"
        nodes[id_] = {"hidden": "hidden" in element[1].split(), "textContent": element[2]}
    pro = re.search(r'<section\b[^>]*\bid="ty-pro"[^>]*>(.*?)</section>', raw, re.S)
    assert pro and 'href="/buy/?src=thank-you-pro"' in pro[1], "Missing Buy Pro in #ty-pro"
    heading = re.search(r"<h1>([^<]+)</h1>", raw)[1]
    output = subprocess.check_output([node, "-e", DOM], text=True, timeout=15,
                                     input=json.dumps(dict(scripts=scripts, nodes=nodes, heading=heading,
                                                           statuses=list(CASES), key=KEY,
                                                           retryAttribute=RETRY_ATTRIBUTE)))
    rows = json.loads(output)
    assert len(rows) == len(CASES)
    errors = []
    print("| Status | Header Buy | Buy Pro |")
    print("| --- | --- | --- |")
    for (status, (heading, lede, header_buy, pro_buy)), actual in zip(CASES.items(), rows):
        label = status or "(no status)"
        visibility = ["Shown" if actual[field] else "Hidden" for field in ("headerBuy", "proBuy")]
        print(f"| {label} | {' | '.join(visibility)} |")
        paid = status == "succeeded"
        expected = dict(heading=heading, lede=lede, headerBuy=header_buy, proBuy=pro_buy,
                        key=KEY if paid else "", keyVisible=paid,
                        openVisible=paid, events=["Purchase"] if paid else [], lookups=int(paid),
                        stored=["dk_pl_purchase_fixture-payment"] if paid else [], search="")
        for field, value in expected.items():
            if actual[field] != value:
                errors.append(f"{label} {field}: expected {value!r}, got {actual[field]!r}")
    assert not errors, "\n" + "\n".join(errors)


def check_generated(committed):
    with tempfile.TemporaryDirectory(prefix="test-thank-you-pending-") as temporary:
        destination = Path(temporary)
        env = environment(destination)
        env["DOCKET_OFFER_NOW"] = "2026-12-31T03:18:00Z"
        subprocess.run([sys.executable, "-B", "-c", """
import sys
from pathlib import Path

sys.path.insert(0, 'scripts')
import build
import render

render.SITE = Path(sys.argv[1]) / 'site'
build.thank_you()
""", str(destination)], cwd=ROOT, env=env, check=True, timeout=30)
        generated = (destination / PAGE).read_bytes()

    # thank_you() runs before the full-site build stamps its ID into every page.
    normalized, stamps = re.subn(rb'(<meta name="build-id" content=")[a-f0-9]{12}(">)',
                                 rb'\g<1>__BUILD_ID__\g<2>', committed)
    assert stamps == 1 and normalized == generated, "Checked-in thank-you page differs from build.thank_you()"
    print("Checked-in page matches the generator at the job's offer clock, apart from the site-wide build ID.")


def check_rendered():
    if os.environ.get("KERR_CODEX_SANDBOX") == "1":
        print("The runner checks rendered thank-you behavior outside the browser-free sandbox.")
        return

    from offer_browser import playwright
    from sealed import launch_sealed

    site = ROOT / "site"
    origin = "https://check-engine.test"

    def serve(route):
        url = urlsplit(route.request.url)
        asset = (site / url.path.lstrip("/")).resolve()
        if asset.is_dir():
            asset /= "index.html"
        if route.request.url.startswith(origin + "/") and site in asset.parents and asset.is_file():
            return route.fulfill(path=asset)
        return route.abort()

    def visit(page, status):
        query = "?" + urlencode({"status": status}) if status else ""
        assert page.goto(origin + "/thank-you/" + query, wait_until="domcontentloaded").status == 200

    def check_buys(page, header_buy, pro_buy):
        # Both sister offers remain available, including after a successful payment.
        for button, label, shown in zip(BUY_IDS, BUY_LABELS, (header_buy, pro_buy, True, True)):
            link = page.locator(f'a[data-ev="Buy"][data-ev-button="{button}"]')
            assert link.count() == 1 and link.is_visible() == shown, (button, page.url)
            assert page.get_by_role("link", name=label, exact=True).count() == int(shown), (label, page.url)

    viewport = {"width": 390, "height": 667}
    with playwright() as pw, launch_sealed(pw.webkit) as browser:
        page = browser.new_page(viewport=viewport, service_workers="block")
        page.route("**/*", serve)
        for status, (_, _, header_buy, pro_buy) in CASES.items():
            visit(page, status)
            check_buys(page, header_buy, pro_buy)
            if not header_buy:
                assert page.locator(HEADER_BUY).evaluate(
                    "link => { link.focus(); return document.activeElement !== link; }"
                ), status

        for width in (390, 450, 1280):
            page.set_viewport_size({**viewport, "width": width})
            visit(page, "failed")
            page.evaluate("document.fonts.ready")
            masthead_links = page.locator(".masthead a")
            boxes = "links => links.map(link => link.getBoundingClientRect().toJSON())"
            before = masthead_links.evaluate_all(boxes)
            page.locator("html").evaluate("(html, name) => html.removeAttribute(name)", RETRY_ATTRIBUTE)
            check_buys(page, False, True)
            assert masthead_links.evaluate_all(boxes) == before, f"Header moved at {width}px"
        page.close()

        page = browser.new_page(viewport=viewport, java_script_enabled=False, service_workers="block")
        page.route("**/*", serve)
        visit(page, "failed")
        check_buys(page, False, True)
        page.close()
    print("Checked rendered Buy visibility, accessible links, focus and header layout.")


def main():
    raw = (ROOT / PAGE).read_bytes()
    check_first_paint(raw.decode("utf-8"))
    check_statuses(raw.decode("utf-8"))
    check_generated(raw)
    check_rendered()


if __name__ == "__main__":
    main()
