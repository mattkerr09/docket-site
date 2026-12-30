#!/usr/bin/env python3
"""Offline contract for the Check Engine homepage and its production scripts."""
from collections import Counter
from contextlib import redirect_stdout
from datetime import datetime
from html import unescape
from html.parser import HTMLParser
from io import StringIO
import json
import os
from pathlib import Path
import hashlib
import re
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch
from urllib.parse import parse_qs, urlsplit

from articles import home
import check_scrollbar_layout as layout
from offer_clock import snapshot
import render
from test_sale_bar_tag import TAG as CHECKOUT_TAG
from verify_structured_data_matches_page import blocks, problems, visible

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
HTML = (SITE / "index.html").read_text(encoding="utf-8")
CSS_PATH = "/css/check-engine-home.css"
OFFER = re.compile(r'<p class="offer checkout-price"[^>]*>(.*?)</p>', re.S)
TIME = "2026-12-27T06:54:00+00:00"
END = "2027-02-01T05:00:00+00:00"
DURING = "Only $19.99 until January 31"
ASSETS = {
    "home-result-fix.webp": (1144, 724),
    "home-result-phone.webp": (1074, 1314),
    "demo-run-poster.jpg": (1280, 720),
    "sample-report-cover.webp": (1280, 998),
}
BUYS = {
    "home-hero", "home-phone-line", "home-after-recording", "home-after-robots",
    "home-after-compare", "home-after-faq", "home-closer",
}
DOWNLOADS = {
    "home-try-free": render.DMG,
    "home-try-free-intel": render.INTEL_DMG,
    "home-hero-win": render.WIN_SETUP,
    "home-free-block": render.DMG,
    "home-free-block-intel": render.INTEL_DMG,
    "home-free-block-win": render.WIN_SETUP,
    "home-after-faq": render.DMG,
    "home-after-faq-intel": render.INTEL_DMG,
    "home-after-faq-win": render.WIN_SETUP,
}
SCRIPTS = {
    "https://kerr-lead-agent.kerrco.workers.dev/embed.js",
    "https://kerr-affiliate-hub.kerrco.workers.dev/snippet.js",
    "https://stats.kerrandcompanyholdings.com/js/pa-lagX1zI5muPHUdc7BeoCQ.js",
    re.search(r'src="([^"]+)"', CHECKOUT_TAG)[1],
    # The New Year sale bar (Matthew, 27 December); its address carries the file's own number.
    "/js/year-sale.js?v=" + hashlib.sha256((ROOT / "site/js/year-sale.js").read_bytes()).hexdigest()[:12],
}
CHAT_CLEAR = "/js/chat-clear.js?v=" + hashlib.sha256((ROOT / "site/js/chat-clear.js").read_bytes()).hexdigest()[:12]


class Page(HTMLParser):
    def __init__(self, raw):
        super().__init__()
        self.tags = []
        self.feed(raw)

    def handle_starttag(self, tag, attrs):
        self.tags.append((tag, dict(attrs)))

    def attrs(self, tag):
        return [attrs for name, attrs in self.tags if name == tag]


def inline(raw, marker):
    return next(code for code in re.findall(r'<script(?:\s[^>]*)?>(.*?)</script>', raw, re.S)
                if marker in code)


def node(script, fixture):
    result = subprocess.run(
        ["node", "-e", script], input=json.dumps(fixture), text=True,
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=15,
    )
    if result.returncode:
        raise AssertionError(result.stdout)


class NewHomeTests(unittest.TestCase):
    def test_hero_background_excludes_the_scrollbar(self):
        shared = (SITE / CSS_PATH.lstrip("/")).read_text(encoding="utf-8")
        inner = (SITE / "css/check-engine-inner.css").read_text(encoding="utf-8")
        # A centered 100vw band overhangs by half the vertical scrollbar.
        self.assertEqual(re.findall(r"\b(?:50|100)vw\b", shared + inner), [])
        self.assertNotRegex(shared + inner,
                            r"(?i)[{;]\s*(?:min-)?(?:width|inline-size)\s*:\s*calc\(\s*100%\s*\+")
        self.assertRegex(shared, r"\bhtml\s*\{[^}]*overflow-x:\s*clip\b")
        self.assertRegex(shared, r"\.hero-background\s*\{\s*background:\s*radial-gradient\(")
        for markup in (home.body(), HTML):
            self.assertRegex(markup, r'<div class="hero-background">\s*<section class="wrap hero"')
            self.assertRegex(markup, r'</section>\s*</div>\s*<div class="lights">')

    def test_scrollbar_layout_coverage(self):
        pages = layout.shared_pages()
        self.assertGreaterEqual(len(pages), 516)
        self.assertTrue({"/", "/404.html", "/pricing/", "/vs-seomator-alternative/"} <= set(pages))
        self.assertEqual(layout.WIDTHS, (320, 390, 820, 1280, 1512))
        # An 8 px overhang still fits inside innerWidth with a 16 px scrollbar.
        self.assertEqual(layout.width_errors(1280, 1264, 1264), [])
        self.assertTrue(layout.width_errors(1280, 1264, 1272))
        self.assertTrue(layout.width_errors(1280, 1280, 1280))

    def test_scrollbar_forwarders_load_without_navigating(self):
        pages = layout.shared_pages()
        for route in ("/buy/", "/ig/", "/tt/", "/yt/"):
            with self.subTest(route=route):
                raw = (SITE / route.strip("/") / "index.html").read_text(encoding="utf-8")
                served = pages[route]
                self.assertEqual(Page(served).attrs("a"), Page(raw).attrs("a"))
                self.assertNotIn('http-equiv="refresh"', served)
                # Run the same inline scripts that execute before the load event.
                tag = '<script id="buy-forward">' if route == "/buy/" else "<script>"
                scripts = re.compile(tag + r"(.*?)</script>", re.S)

                node(r"""
                    const assert = require('node:assert/strict');
                    const vm = require('node:vm');
                    const {built, served} = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
                    function run(scripts) {
                      const redirects = [], link = {};
                      const location = {search: '', replace: url => redirects.push(url)};
                      const document = {getElementById: () => link};
                      for (const code of scripts) vm.runInNewContext(code, {location, document, URLSearchParams});
                      return {redirects, link};
                    }
                    const original = run(built);
                    assert.equal(original.redirects.length, 1);
                    assert.deepEqual(run(served), {redirects: [], link: original.link});
                """, {"built": scripts.findall(raw), "served": scripts.findall(served)})

    def test_scrollbar_load_timeout_stops_before_measurement(self):
        browser = Mock()
        page = browser.new_page.return_value
        page.goto.side_effect = TimeoutError("load timed out")
        with patch.object(layout, "shared_pages", return_value={"/buy/": ""}):
            with self.assertRaises(TimeoutError):
                layout.check_pages(browser)
        page.set_default_timeout.assert_called_once_with(10000)
        page.goto.assert_called_once_with(layout.ORIGIN + "/buy/", wait_until="load")
        page.evaluate.assert_not_called()

    def test_scrollbar_check_uses_cached_headless_shell(self):
        # Python requested revision 1208 on a runner with only 1234 installed.
        pw = Mock()
        with tempfile.TemporaryDirectory() as folder, patch.object(Path, "home", return_value=Path(folder)):
            shell = (Path(folder) / "Library/Caches/ms-playwright/chromium_headless_shell-1234"
                     / "chrome-headless-shell-mac-arm64/chrome-headless-shell")
            shell.parent.mkdir(parents=True)
            shell.touch(mode=0o755)
            # The browser is a stand-in here, so the seal has nothing to prove. The next test runs the real one.
            with patch.object(layout, "check_pages") as check_pages, patch("sealed._reached", return_value=False):
                layout.run(pw)
            pw.chromium.launch.assert_called_once()
            options = pw.chromium.launch.call_args.kwargs
            self.assertEqual(options.get("executable_path"), shell)
            self.assertEqual(options["ignore_default_args"], ["--hide-scrollbars"])
            for flag in ("--mute-audio", "--disable-background-networking", "--disable-features=OverlayScrollbar"):
                self.assertIn(flag, options["args"])
            browser = pw.chromium.launch.return_value
            check_pages.assert_called_once_with(browser)
            browser.close.assert_called_once_with()

    @unittest.skipIf(os.environ.get("KERR_CODEX_SANDBOX") == "1",
                     "The runner checks rendered widths outside the browser-free sandbox")
    def test_rendered_scrollbar_layout(self):
        subprocess.run([sys.executable, "-B", str(ROOT / "scripts/check_scrollbar_layout.py")],
                       check=True)

    def test_assistants_keep_the_answers_buyers_ask_for(self):
        text = " ".join((SITE / "llms.txt").read_text(encoding="utf-8").split())
        for question in ("Is Check Engine free? ", "Does it run on Windows? Yes.",
                         "How is Check Engine different from Screaming Frog? ",
                         "Can Check Engine tell me if ChatGPT can see my website? Yes.",
                         "Can I tell whether Google indexed a page? ", "Will my license work offline? "):
            self.assertEqual(text.count("- " + question), 1, question)
        self.assertNotIn("Do I pay for updates?", text)

    def test_the_old_name_is_only_where_it_belongs(self):
        former = [item["alternateName"] for item in blocks(HTML) if "alternateName" in item]
        self.assertEqual(former, ["Docket SEO"] * 3)
        self.assertEqual(re.findall(r"[^.?>]*\bDocket\b[^.?<]*", re.sub(r"<script.*?</script>", "", HTML, flags=re.S)),
                         ["Is Check Engine the same product as Docket SEO"])

    def test_design_copy_and_schema(self):
        words = visible(HTML)
        self.assertIn("see what to fix first on your website.", words)
        self.assertIn("top problem our company site from the free app", words)
        self.assertIn("but the app found no phone number anywhere on it.", words)
        self.assertIn("sitebulb sells desktop and cloud plans separately.", words)
        self.assertIn("ahrefs lite to advanced, with site audit $129 to $449 a month", words)
        self.assertIn("we read these prices on december 28, 2026", words)
        self.assertIn("ahrefs has a $29 starter plan too", words)
        self.assertIn("203 checks", words)
        self.assertIn("ai crawler access", words)
        self.assertIn("scheduled re-audits", words)
        self.assertIn("it finds faults, it does not certify that a site meets a law.", words)
        self.assertIn("except pages your robots.txt blocks", words)
        self.assertIn("read every page in a browser", words)
        self.assertIn("offline for up to 14 days", words)
        self.assertIn("can't be resold", words)
        self.assertIn("using your search console credentials", words)
        self.assertIn("it doesn't show the page is indexed", words)
        self.assertNotIn('class="number"', HTML)
        self.assertNotIn("installer says docket", words)
        self.assertNotIn("run out of memory", words)
        self.assertNotIn("7 days", words)
        self.assertEqual(problems(HTML), [])

    def test_buttons_are_unique_and_keep_attribution(self):
        page = Page(HTML)
        tracked = [link for link in page.attrs("a") if "data-ev" in link]
        events = Counter((a["data-ev"], a["data-ev-button"]) for a in tracked)
        self.assertTrue(all(count == 1 for count in events.values()), events)
        self.assertEqual({source for event, source in events if event == "Buy"}, BUYS | {"nav"})
        self.assertEqual({source for event, source in events if event == "Download"},
                         DOWNLOADS.keys() | {"home-msstore"})
        self.assertEqual({source for event, source in events if event == "Sample report"},
                         {"home-hero", "home-actual-report"})
        self.assertEqual({source for event, source in events if event == "Send Mac Link"}, {"phone-card"})

        for attrs in tracked:
            event, source, href = (attrs[key] for key in ("data-ev", "data-ev-button", "href"))
            if event == "Buy":
                self.assertEqual(href, "/download/#buy" if source == "nav" else f"/buy/?src={source}")
                if source != "nav":
                    self.assertEqual(attrs["rel"], "nofollow")
                    self.assertEqual(attrs["data-ev-price"], f'{render.OFFER["cents"] / 100:g}')
            elif event == "Download":
                if source == "home-msstore":
                    self.assertEqual(href, render.MS_STORE.replace("docketseo-download", "docketseo-home"))
                else:
                    target = DOWNLOADS[source]
                    self.assertEqual(href, f"/dl/?src={source}&to={target}")
                    self.assertIn("nofollow", attrs["rel"])
                    dl_forwarder = (SITE / "dl/index.html").read_text(encoding="utf-8")
                    allowed = json.loads(re.search(r'id="dl-targets">([^<]+)', dl_forwarder)[1])
                    self.assertIn(target, allowed)
            elif event == "Sample report":
                self.assertEqual(href, "/assets/docket-sample-report.pdf")
            elif event == "Send Mac Link":
                self.assertIn("data-phone-send", attrs)
                self.assertEqual(href, "/download/")
        [share] = [a for a in page.attrs("a") if "data-send-mac-link" in a]
        self.assertEqual(share["href"], "/download/")
        self.assertEqual(HTML.count("navigator.share("), 1)
        self.assertEqual(HTML.count("window.plausible?.('Checker'"), 1)

    def test_links_ids_and_local_assets(self):
        page = Page(HTML)
        ids = Counter(attrs["id"] for _, attrs in page.tags if "id" in attrs)
        self.assertTrue(all(count == 1 for count in ids.values()), ids)
        self.assertTrue({"main", "hero-recording", "watch", "faq", "ai-check", "home-check",
                         "client-reports", "compare", "does-and-does-not"} <= ids.keys())
        for attrs in page.attrs("a") + page.attrs("form"):
            href = attrs.get("href", attrs.get("action"))
            url = urlsplit(href)
            if url.netloc and url.netloc != "checkengineseo.com":
                continue
            target = SITE / url.path.lstrip("/")
            if target.is_dir():
                target /= "index.html"
            self.assertTrue(target.is_file(), href)
            if url.fragment:
                tag_ids = ids if target == SITE / "index.html" else {
                    item["id"] for _, item in Page(target.read_text(encoding="utf-8")).tags if "id" in item
                }
                self.assertIn(url.fragment, tag_ids, href)
        for _, attrs in page.tags:
            for key in ("for", "aria-describedby", "aria-labelledby"):
                if key in attrs:
                    for ref in attrs[key].split():
                        self.assertEqual(ids[ref], 1, (key, ref))

        pictures = page.attrs("img") + page.attrs("video") + [
            attrs for attrs in page.attrs("source") if "srcset" in attrs
        ]
        observed = {}
        for image in pictures:
            name = Path(image.get("src", image.get("srcset", image.get("poster")))).name
            observed[name] = (int(image["width"]), int(image["height"]))
        self.assertEqual(observed, ASSETS)
        [finding, cover] = page.attrs("img")
        self.assertEqual(finding["fetchpriority"], "high")
        self.assertIn("tap", finding["alt"])
        self.assertEqual(cover["loading"], "lazy")
        [video] = page.attrs("video")
        self.assertEqual(video["preload"], "none")
        self.assertIn("muted", video)
        self.assertNotIn("autoplay", video)
        self.assertIn("controls", video)

    def test_footer_chat_follows_widget_loading(self):
        node(FOOTER_CHAT_LIFECYCLE, (SITE / "js/chat-clear.js").read_text(encoding="utf-8"))

    def test_approved_script_loads_and_one_preload(self):
        page = Page(HTML)
        sources = [attrs["src"] for attrs in page.attrs("script") if "src" in attrs]
        # The checked-in HTML can still reference the previous script fingerprint.
        chat_scripts = [src for src in sources if re.fullmatch(r"/js/chat-clear\.js\?v=[0-9a-f]{12}", src)]
        self.assertCountEqual([src for src in sources if src not in chat_scripts], SCRIPTS)
        embed = "https://kerr-lead-agent.kerrco.workers.dev/embed.js"
        if chat_scripts:
            [chat_script] = chat_scripts
            self.assertLess(sources.index(chat_script), sources.index(embed))
        # Source-only jobs build in scratch until the release owner syncs site/.
        widget_scripts = Page(render.WIDGETS).attrs("script")
        if render.SITE_BRAND == "checkengine":
            self.assertEqual(widget_scripts[0], {"src": CHAT_CLEAR, "defer": None})
        else:
            self.assertEqual(widget_scripts[0], {"src": CHAT_CLEAR, "defer": None, "data-footer-only": None})
        self.assertEqual(widget_scripts[1]["src"], embed)
        self.assertEqual(HTML.count(CHECKOUT_TAG), 1)
        links = page.attrs("link")
        [preloaded] = [a for a in links if a["rel"] == "preload"]
        self.assertEqual((preloaded["as"], preloaded["type"]), ("font", "font/woff2"))
        self.assertTrue(preloaded["href"].endswith("-Bold.woff2"))
        self.assertIn({"rel": "canonical", "href": "https://checkengineseo.com/"}, links)
        css = (SITE / CSS_PATH.lstrip("/")).read_text(encoding="utf-8")
        self.assertEqual(css.count("font-display:swap"), 4)
        self.assertIn({"rel": "stylesheet", "href": CSS_PATH}, links)
        for url in re.findall(r'url\("([^"]+)"\)', css):
            self.assertTrue(url.startswith("/fonts/"), url)
            path = SITE / url.lstrip("/")
            self.assertEqual(path.read_bytes()[:4], b"wOF2")
            self.assertTrue((path.parent / "OFL.txt").is_file())
        automatic = [attrs[key] for tag, attrs in page.tags
                     for key in ("src", "srcset", "poster", "href")
                     if key in attrs and tag in {"img", "source", "script", "link", "video"}
                     and attrs.get("rel") != "canonical"]
        for url in set(automatic) - SCRIPTS:
            self.assertTrue(url.startswith("/"), url)
            self.assertTrue((SITE / urlsplit(url).path.lstrip("/")).is_file(), url)

    def test_static_price_and_structured_offer_on_both_sides(self):
        for instant, phrase, later, amount in (
            (TIME, DURING, " Then $39.", "19.99"),
            (END, "$39 once.", "", "39"),
        ):
            offer = snapshot(datetime.fromisoformat(instant))
            with self.subTest(instant=instant), tempfile.TemporaryDirectory() as target:
                with patch.object(render, "SITE", Path(target)), patch.object(render, "OFFER", offer), \
                        redirect_stdout(StringIO()):
                    raw = home.build().read_text(encoding="utf-8")
                self.check_price(raw, phrase, later, amount, offer["valid"])
        current = render.OFFER
        later = " " + current["then"] if current["then"] else ""
        self.check_price(HTML, current["text"], later, f'{current["cents"] / 100:g}', current["valid"])

    def check_price(self, raw, phrase, later, amount, valid):
        lines = OFFER.findall(raw)
        self.assertEqual(len(lines), 3)
        for line in lines:
            self.assertEqual(re.findall(r'data-checkout-price="checkengine">([^<]+)', line), [phrase])
            self.assertIn(f'<span data-sale-then{"" if later else " hidden"}>{later}</span>', line)
        self.assertEqual(raw.count("data-checkout-time" + (" hidden>" if not later else ">")), 1)
        self.assertEqual(raw.count(f'data-ev-price="{amount}"'), len(BUYS))
        app = next(block for block in blocks(raw) if block["@type"] == "SoftwareApplication")
        free, pro = app["offers"]
        self.assertEqual(free["price"], "0")
        self.assertEqual(float(pro["price"]), float(amount))
        self.assertEqual(pro.get("priceValidUntil"), valid or None)

    def test_year_sale_bar_at_midnight(self):
        node(r"""
const assert = require("node:assert/strict");
const vm = require("node:vm");
const {script, end, during} = JSON.parse(require("node:fs").readFileSync(0, "utf8"));
const cutoff = Date.parse(end);
function element(tag) {
  return {tag, children: [], style: {}, hidden: true, offsetHeight: 44,
    appendChild(el) { this.children.push(el); },
    get firstChild() { return this.children[0]; },
    replaceChildren() { this.children = []; },
    querySelector(name) { return this.firstChild.children.find(el => el.tag === name); }};
}
function openAt(now) {
  const bar = element("div");
  let wake, timer;
  vm.runInNewContext(script, {
    Date: class extends Date { static now() { return now; } },
    document: {getElementById: () => bar, createElement: element, createTextNode: text => ({text})},
    addEventListener(type, fn) { assert.equal(type, "pageshow"); wake = fn; },
    clearTimeout() {}, setTimeout(fn, delay) { timer = {fn, delay}; }
  });
  if (now < cutoff) {
    assert.equal(bar.hidden, false);
    assert.equal(bar.querySelector("span").textContent, during + ". Then $39.");
    assert.equal(timer.delay, cutoff - now);
    now = cutoff;
    timer.fn();
    wake();
    assert.equal(bar.style.height, "44px");
    assert.equal(bar.style.visibility, "hidden");
  } else {
    assert.equal(bar.hidden, true);
  }
  assert.equal(bar.children.length, 0);
}
for (const delta of [-1000, -1, 0, 1]) openAt(cutoff + delta);
""", {"script": (SITE / "js/year-sale.js").read_text(), "end": END, "during": DURING})

    def test_production_clock_and_click_handlers(self):
        node(CLOCK_AND_CLICKS, {
            "clock": inline(HTML, "function mountCheckoutOffers"),
            "deferred": (SITE / "checkout-offers.js").read_text(encoding="utf-8"),
            "events": inline(HTML, "plausible.init()"),
            "attribution": inline(HTML, "An entry marker describes the previous hop"),
            "tagger": inline(HTML, "function t(a,trusted)"),
            "schema": re.findall(r'<script type="application/ld\+json">(.*?)</script>', HTML, re.S),
            "sources": DOWNLOADS,
            "intelForwarder": inline((SITE / "dl/index.html").read_text(encoding="utf-8"),
                                     "Match the final raw value"),
            "end": END,
            "during": DURING,
        })


FOOTER_CHAT_LIFECYCLE = r"""
const assert = require('node:assert/strict');
const vm = require('node:vm');
const source = JSON.parse(require('node:fs').readFileSync(0, 'utf8'));
const frames = [], observers = [], footerChildren = [];
const panel = {hidden: true};
let host = null;
let presses = 0;
const launcher = {click() { presses++; panel.hidden = false; }};
const document = {
  currentScript: {hasAttribute: key => key === 'data-footer-only'},
  querySelector: selector => selector === 'footer .wrap' ? {append: el => footerChildren.push(el)} : null,
  createElement: tag => ({tag, dataset: {}, addEventListener(event, fn) { this[event] = fn; }}),
  head: {append() {}}, body: {}, documentElement: {},
  getElementById: id => id === 'kc-agent-host' ? host : null,
  createRange() {}, addEventListener() {},
};
vm.runInNewContext(source, {
  document, window: {addEventListener() {}}, matchMedia() {},
  requestAnimationFrame: callback => frames.push(callback),
  MutationObserver: class { constructor(callback) { observers.push(callback); } observe() {} disconnect() {} },
  ResizeObserver: class { observe() {} unobserve() {} },
});
frames.shift()();
assert.equal(footerChildren.length, 1, 'the chat script adds one footer button');
const [ask] = footerChildren;
assert.equal(ask.tag, 'button');
assert.equal(ask.type, 'button');
assert.equal(ask.textContent, 'Ask a question');
assert.equal(ask.hidden, true);
host = {
  shadowRoot: {querySelector: selector => selector === '[part~="button"]' ? launcher : panel},
  contains: () => false,
};
const changeHost = () => {
  observers[1]([{target: document.body}]);
  frames.shift()();
};
changeHost();
assert.equal(ask.hidden, false);
ask.click();
assert.equal(presses, 1);
assert.equal(panel.hidden, false);
host = null;
changeHost();
assert.equal(ask.hidden, true);
"""


CLOCK_AND_CLICKS = r"""
const assert = require('node:assert/strict');
const vm = require('node:vm');
const fs = require('node:fs');
const fixture = JSON.parse(fs.readFileSync(0, 'utf8'));
const end = Date.parse(fixture.end);
const origin = 'https://checkengineseo.com';

function element(textContent = '') {
  return {textContent, hidden: false, dataset: {}, closest: () => null, getClientRects: () => [{}]};
}
function link(eventName, button, value) {
  const el = element();
  const attrs = {'data-ev': eventName, 'data-ev-button': button, href: value};
  if (eventName === 'Buy') attrs['data-ev-price'] = '19.99';
  return {
    ...el,
    tagName: 'A',
    get href() { return new URL(attrs.href, origin).href; },
    get search() { return new URL(attrs.href, origin).search; },
    get pathname() { return new URL(attrs.href, origin).pathname; },
    getAttribute: key => attrs[key] ?? null,
    setAttribute: (key, val) => attrs[key] = val,
    contains(target) { return target === this; },
    closest(selector) {
      if (selector === '[data-ev]' || selector === 'a' ||
          selector.includes('a[href^="/buy/?src="]') && eventName === 'Buy' ||
          selector.includes('a[data-ev="' + eventName + '"]')) return this;
      return null;
    }
  };
}

const buy = link('Buy', 'home-phone-line', '/buy/?src=home-phone-line');
const send = link('Send Mac Link', 'phone-card', '/download/');
const download = link('Download', 'home-free-block-intel',
  '/dl/?src=home-free-block-intel&to=' + fixture.sources['home-free-block-intel']);
const report = link('Sample report', 'home-hero', '/assets/docket-sample-report.pdf');
const prices = Array.from({length: 3}, () => ({
  ...element(fixture.during), getAttribute: key => key === 'data-checkout-price' ? 'checkengine' : null
}));
const thens = Array.from({length: 3}, () => element(' Then $39.'));
const periods = Array.from({length: 3}, () => element('.'));
const clock = element('Ends at midnight Eastern.');
const schema = fixture.schema.map(value => element(value));
const amounts = () => JSON.parse(schema[0].textContent)['@graph'].find(e => e['@type'] === 'SoftwareApplication').offers;
const events = [];
const timers = new Map();
const docListeners = {};
const winListeners = {};
let now = end - 1;
const doc = {
  readyState: 'complete',
  addEventListener: (name, fn) => (docListeners[name] ||= []).push(fn),
  querySelector: selector => selector.startsWith('[data-offer-copy]') ? prices[0] : null,
  querySelectorAll: selector => ({
    '[data-checkout-price], [data-offer-copy]': prices,
    '[data-checkout-price="checkengine"], [data-offer-copy]': prices,
    '[data-checkout-time]': [clock], '[data-sale-then]': thens, '[data-offer-once]': periods,
    'a[data-ev-price]': [buy], 'script[type="application/ld+json"]': schema,
    'a[href^="/buy/?src="]': [buy],
  }[selector] || (selector.includes('a[href^="/dl/?src="]') ? [download] : []))
};
const plausible = (name, info) => events.push([name, info.props.button]);
const env = {
  Date: class extends Date { static now() { return now; } },
  location: new URL('/?ref=chatgpt', origin), document: doc, plausible, URLSearchParams, PointerEvent: true,
  sessionStorage: {setItem() {}, getItem: () => 'chatgpt'},
  MutationObserver: class { observe() {} disconnect() {} },
  addEventListener: (name, fn) => (winListeners[name] ||= []).push(fn),
  setTimeout: (fn, delay) => { const id = Symbol(); timers.set(id, {fn, at: now + delay}); return id; },
  clearTimeout: id => timers.delete(id),
};
env.window = env;
for (const name of ['clock', 'events', 'tagger', 'attribution', 'deferred']) vm.runInNewContext(fixture[name], env);
assert.equal(winListeners.click.length, 1, 'the deferred script attaches no second guard');
assert.equal((docListeners.visibilitychange || []).length, 1, 'one offer clock');
assert.deepEqual(prices.map(p => p.textContent), Array(3).fill(fixture.during));
assert.equal(clock.textContent, 'Less than 1 minute left. Ends at midnight Eastern.');
assert.deepEqual(thens.map(p => p.textContent), Array(3).fill(' Then $39.'));
assert.equal(amounts()[1].price, '19.99');

const navigations = [];
function fire(type, target, id) {
  let stopped = false;
  const event = {
    type, target, pointerId: id, isTrusted: true, detail: 1, composedPath: () => [target],
    preventDefault() { this.defaultPrevented = true; },
    stopImmediatePropagation() { stopped = true; }
  };
  for (const fn of [...(winListeners[type] || []), ...(docListeners[type] || [])]) {
    fn(event);
    if (stopped) break;
  }
  if (type === 'click' && !event.defaultPrevented) navigations.push(target.getAttribute('href'));
}
fire('pointerdown', download, 1);
fire('pointercancel', download, 1);
fire('click', download, 1);
assert.deepEqual(events, []);
assert.deepEqual(navigations, []);
for (const [index, button] of [buy, download, send, report].entries()) fire('click', button, index + 2);
assert.deepEqual(events, [
  ['Buy', 'home-phone-line'], ['Download', 'home-free-block-intel'],
  ['Send Mac Link', 'phone-card'], ['Sample report', 'home-hero']
]);
assert.deepEqual(navigations, [
  '/buy/?src=home-phone-line&metadata_landing_source=chatgpt&ct=1',
  '/dl/?src=home-free-block-intel&ls=chatgpt&ct=1&to=' + fixture.sources['home-free-block-intel'],
  '/download/', '/assets/docket-sample-report.pdf'
]);

now = end;
for (const [id, timer] of Array.from(timers)) {
  if (timer.at <= now && timers.delete(id)) timer.fn();
}
assert.deepEqual(prices.map(p => p.textContent), Array(3).fill('$39 once.'));
assert.ok(thens.every(p => p.hidden && p.textContent === ''));
assert.ok(periods.every(p => p.hidden));
assert.equal(clock.hidden, true);
assert.equal(buy.dataset.evPrice, '39');
assert.equal(amounts()[1].price, '39.00');
assert.equal(Object.hasOwn(amounts()[1], 'priceValidUntil'), false);
fire('click', buy, 7);
assert.equal(navigations[navigations.length - 1], '/buy/?src=home-phone-line&metadata_landing_source=chatgpt&ct=1');

for (const source of ['home-free-block-intel', 'home-after-faq-intel']) {
  const target = fixture.sources[source];
  const nodes = Object.fromEntries(['choices', 'targets', 'mac', 'windows', 'extension', 'retry', 'go', 'file', 'back']
    .map(id => ['dl-' + id, {}]));
  nodes['dl-targets'].textContent = JSON.stringify(Object.values(fixture.sources));
  const transfers = [];
  Object.defineProperty(nodes['dl-file'], 'src', {set: url => transfers.push(url)});
  vm.runInNewContext(fixture.intelForwarder, {
    URL, URLSearchParams, navigator: {}, location: new URL('/dl/?src=' + source + '&to=' + target, origin),
    document: {getElementById: id => nodes[id], referrer: ''},
    sessionStorage: {getItem: () => ''}, localStorage: {getItem: () => null}
  });
  assert.equal(nodes['dl-mac'].hidden, false);
  assert.equal(nodes['dl-windows'].hidden, true);
  assert.equal(transfers.length, 1);
  assert.ok(transfers[0].endsWith('?src=' + source + '&to=' + target));
}
"""


if __name__ == "__main__":
    unittest.main()
