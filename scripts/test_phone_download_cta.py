#!/usr/bin/env python3
"""Offline phone handoff checks. Rendered pages stay in temporary folders."""
from __future__ import annotations

import json
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import types
import unittest
from urllib.parse import parse_qs, urlsplit
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import brand
from node_guard import finishing
import build
import render
sys.path.insert(1, str(HERE / "articles"))
import home
import pages
from test_sale_bar_tag import TAG as SALE_BAR_TAG
from test_sitewide_copy import sale_comparison

BASE = "7119c1591"  # The last build before the download links moved to /dl/.
OLD_DOWNLOAD = f'href="{render.HUB}/dl/docket?src='
NEW_DOWNLOAD = 'href="/dl/?src='


def previous(path):
    source = subprocess.check_output(["git", "show", f"{BASE}:scripts/{path}"], cwd=HERE, text=True)
    module = types.ModuleType("_previous_" + Path(path).stem)
    module.__file__ = str(HERE / path)
    exec(compile(source, module.__file__, "exec"), module.__dict__)
    return module


def with_system_strip(raw):
    old_strip = (r'(<aside class="buy-strip"><p><a rel="nofollow")'
                 r'(?P<mac> href="/dl/\?src=[^"]+" data-ev="Download" '
                 r'data-ev-button="(?P<src>[^"]+-try-free)"><strong>Try it free</strong></a>)'
                 r'(?P<intel> \(<a rel="nofollow" href="/dl/\?src=[^"]+" data-ev="Download" '
                 r'data-ev-button="(?P=src)-intel">Intel Mac</a>\))?(?=: your score and )')

    def replace_strip(match):
        mac = match[1] + ' class="dl-mac"' + match["mac"].replace('>Try it free<', '>Download for Mac<')
        intel = f'<span class="dl-mac"> &middot; {match["intel"][2:-1]}</span>' if match["intel"] else ""
        win_src = match["src"] + "-win"
        win = (f'<span class="dl-win"><span class="dl-mac"> &middot; </span><a rel="nofollow" class="dl-win" '
               f'href="/dl/?src={win_src}&to={render.WIN_SETUP}" data-ev="Download" data-ev-button="{win_src}">'
               '<strong>Download for Windows</strong></a></span>' if render.WINDOWS else "")
        return mac + intel + win

    raw, strips = re.subn(old_strip, replace_strip, raw)
    if strips and render.WINDOWS:
        fallback = '<noscript><style>.buy-strip .dl-win{display:inline}</style></noscript>'
        raw = raw.replace('</style>\n', f'</style>\n\n{fallback}', 1)
    return re.sub(r'<p class="intel-dl">(?=Intel Mac\? <a rel="nofollow" href="/dl/\?src=[^"&]+-try-free-intel&)',
                  '<p class="intel-dl dl-mac">', raw)


class PhoneDownloadTests(unittest.TestCase):
    @classmethod
    def with_download_forwarder(cls, raw):
        raw = raw.replace(cls.old_render.LANDING_SOURCE_JS, render.LANDING_SOURCE_JS)
        return render.nofollow_hub_links(raw.replace(OLD_DOWNLOAD, NEW_DOWNLOAD))

    @staticmethod
    def with_download_labels(raw):
        raw = (raw.replace('>Try it free for Mac</a>', '>Download for Mac</a>')
                .replace('>Try it free for Windows</a>', '>Download for Windows</a>')
                .replace('>Try it free</a>', '>Download for Mac</a>'))

        def relabel(match):
            attrs, strong, old = match.groups()
            label = {"Download for Mac": "Download for Mac (Apple silicon)",
                     "Intel Mac": "Download for Mac (Intel)",
                     "Download for Windows": "Download for Windows",
                     "Get the Mac version": "Get the app for Mac (Apple silicon)",
                     "Get the Intel version": "Get the app for Mac (Intel)"}[old]
            return attrs.replace(' data-ev=', f' aria-label="{label}" data-ev=') + (f"<strong>{label}</strong>" if strong else label) + "</a>"

        return re.sub(r'(<a [^>]*href="/dl/\?src=[^>]+>)(<strong>)?([^<]+)(?:</strong>)?</a>', relabel, raw)

    @classmethod
    def setUpClass(cls):
        cls.old_render = previous("render.py")
        cls.temp = tempfile.TemporaryDirectory(prefix="test-phone-download-")
        cls.addClassCleanup(cls.temp.cleanup)
        root = Path(cls.temp.name)
        with patch.object(render, "SITE", root / "after"):
            cls.after = {"home": home.build().read_text(), "download": pages.download().read_text()}

    def test_blocks_and_no_javascript_fallback(self):
        block = brand.html(render.PHONE_DOWNLOAD_BLOCK)
        self.assertIn("Check Engine runs on a Mac or a Windows PC. Send yourself the link and open it there.", block)
        self.assertIn('data-phone-send>Send myself the link</a>', block)
        self.assertIn('data-phone-copy aria-live="polite">Copy the link</button>', block)
        self.assertIn('<noscript><p>https://checkengineseo.com/download/</p></noscript>', block)
        # The home page has its own card with the same three ways to take the link to a computer.
        self.assertIn('data-phone-send href="/download/"', self.after["home"])
        self.assertIn('data-phone-copy', self.after["home"])
        self.assertIn('value="https://checkengineseo.com/download/"', self.after["home"])
        self.assertEqual(self.after["home"].count('id="phone-download-script"'), 1)
        self.assertIsNone(sale_comparison(self.after["home"], "home"))
        for route, raw in (("download", self.after["download"]),):
            self.assertEqual(raw.count(block), 1)
            self.assertEqual(raw.count('id="phone-download-script"'), 1)
            self.assertEqual(raw.count('id="phone-download-style"'), 1)
            self.assertIsNone(sale_comparison(raw, route))
        self.assertNotIn("product-hunt-welcome", self.after["home"])
        self.assertLess(self.after["download"].index(block), self.after["download"].index('<ol class="steps"'))

    def test_desktop_markup_and_existing_links_only_change_download_route(self):
        from test_buy_links_stay_on_our_domain import Anchors

        for route, raw in self.after.items():
            tracked = {}
            for attrs, _ in Anchors(raw).anchors:
                url = urlsplit(attrs.get("href", ""))
                if url.path != "/dl/":
                    continue
                self.assertFalse(url.netloc, route)
                query = parse_qs(url.query)
                self.assertEqual(query["src"], [attrs["data-ev-button"]])
                self.assertEqual(attrs["data-ev"], "Download")
                src = query["src"][0]
                self.assertNotIn(src, tracked, route)
                if src.endswith(("-win", "-windows")):
                    self.assertTrue(render.WINDOWS, src)
                    destination = render.WIN_SETUP
                else:
                    destination = render.INTEL_DMG if src.endswith("-intel") else render.DMG
                self.assertEqual(query["to"], [destination], src)
                tracked[src] = destination
            expected = ({"home-try-free": render.DMG} if route == "home" else
                        {"download-steps": render.DMG, "download-steps-intel": render.INTEL_DMG,
                         "download-page": render.DMG, "download-intel": render.INTEL_DMG})
            if render.WINDOWS:
                expected["home-hero-win" if route == "home" else "download-windows"] = render.WIN_SETUP
            self.assertEqual({src: tracked[src] for src in expected}, expected)
            old_route = raw.replace(NEW_DOWNLOAD, OLD_DOWNLOAD)
            self.assertNotEqual(old_route, raw)
            self.assertEqual(build.page_fingerprint(old_route), build.page_fingerprint(raw))
        for windows in (False, True):
            for both in (False, True):
                with patch.object(render, "WINDOWS", windows), patch.object(self.old_render, "WINDOWS", windows):
                    before = self.old_render.download_buttons("mac", "win", both=both)
                    self.assertEqual(render.download_buttons("mac", "win", both=both),
                                     self.with_download_labels(before.replace(OLD_DOWNLOAD, NEW_DOWNLOAD)))

    def test_phone_css_keeps_wide_and_tablet_widths_unchanged(self):
        css = render.PHONE_DOWNLOAD_STYLE
        base, media = css.split("@media", 1)
        self.assertIn(".phone-download{display:none}", base)
        self.assertNotIn('data-ev-button', base)
        queries = re.findall(r'@media ([^{]+)\{', css)
        self.assertEqual(queries, ["(max-width:700px)", "(max-width:700px) and (pointer:coarse)",
                                   "(max-width:480px)"])
        # Every media rule is bounded at 700px, including the touch variant,
        # so wider tablets retain the same styles as desktop.
        self.assertIn('.phone-download{display:block;', media)
        for selector in ('.hero-sec [data-ev-button="home-try-free"]',
                         '.hero-sec [data-ev-button="home-hero-win"]'):
            self.assertIn(selector, media)
        self.assertIn('.hero-sec .phone-link,.hero-sec .mac-alt{display:none}', media)

    def test_sale_once_beside_buy_and_structured_offers_unchanged(self):
        from datetime import datetime, timedelta
        from verify_structured_data_matches_page import blocks as schema_blocks

        expiry = datetime.fromisoformat(render.FOUNDING_ENDS_AT.replace("Z", "+00:00"))
        for now in (expiry - timedelta(seconds=1), expiry):
            opened = now < expiry
            self.assertEqual(render.founding_open(now), opened)
            today = render.PRICE - render.FOUNDING_OFF_CENTS / 100 if opened else render.PRICE_TODAY
            with self.subTest(opened=opened), patch.multiple(
                    render, SITE=Path(self.temp.name), FOUNDING_OPEN=opened, PRICE_TODAY=today):
                raw = pages.download().read_text()
                app = next(b for b in schema_blocks(raw) if b.get("@type") == "SoftwareApplication")
                offers = [offer for offer in app["offers"] if offer["price"] != "0"]
                self.assertEqual(offers, render._price_offers(False))
                label = render.price_sentence() if opened else render.OFFER["text"]
                self.assertEqual(raw.count(f'<strong data-checkout-price="checkengine">{label}</strong>'), 1)
                if opened:
                    sale = render.founding_price_sentence()
                    self.assertTrue(sale)
                    self.assertIn(sale, raw)
                else:
                    self.assertNotIn(render.SALE_NAME, raw)
                self.assertEqual([offer["price"] for offer in offers],
                                 [render.FOUNDING_NOW[1:], f"{render.PRICE:.2f}"] if opened else [f"{today:.2f}"])
                self.assertEqual("priceValidUntil" in offers[0], opened or bool(render.OFFER["valid"]))

    def test_inline_buy_and_prose_price_markup(self):
        raw = ('<main id="main"><a href="/buy/?src=phone-test" data-ev="Buy">Buy</a>'
               '<p>Pro costs $39 once.</p></main>')
        expected = ('<main id="main"><a href="/buy/?src=phone-test" data-ev="Buy">Buy'
                    '<span class="offer-slot" data-kc-cta><span data-checkout-price="checkengine">$39 once.</span></span></a>'
                    '<p>Pro costs <span class="offer-slot" data-kc-cta><span data-offer-copy="sentence">$39 once.</span></span></p></main>')
        with patch.multiple(render, PRICE_COMPACT="$39 once", OFFER={"text": "$39 once.", "sale": None}):
            self.assertEqual(render.offer_markup(raw), expected)
            self.assertEqual(render.offer_markup(expected), expected)

    def test_other_pages_match_expected_shared_changes(self):
        args = dict(cat="learn", slug="phone-test", title="A title", desc="An answer", h1="A title",
                    crumb="Home", body="<p>A useful answer.</p>", published="2026-11-19")
        cases = (
            ({}, {}),
            (dict(cat="", slug="", filename="404.html", noindex=True), {}),
            (dict(cat="learn", slug="", body=render.next_step_block("hub-learn")),
             dict(body=self.old_render.next_step_block("hub-learn"))),
        )
        for overrides, old_overrides in cases:
            with patch.object(render, "SITE", Path(self.temp.name) / "after"):
                after = render.render(**(args | overrides)).read_bytes()
            with patch.object(self.old_render, "SITE", Path(self.temp.name) / "before"):
                before = self.old_render.render(**(args | overrides | old_overrides)).read_text()
            expected = self.with_download_labels(with_system_strip(self.with_download_forwarder(before)))
            expected = expected.replace(self.old_render.WIN_HEAD_JS, render.WIN_HEAD_JS)
            for start, end in (("/* Offer both installers", ".win .dl-win{"),
                               ("@media(max-width:480px){\n  a:is(.btn,.btn-ghost)", "#buy{scroll-margin")):
                css = render.STYLE[render.STYLE.index(start):render.STYLE.index(end)]
                if start.startswith("/*"):
                    old = self.old_render.STYLE
                    expected = expected.replace(old[old.index("/* THE WINDOWS DOWNLOAD"):old.index(end)], css)
                else:
                    expected = expected.replace(end, css + end)
            expected = expected.replace(self.old_render.BUY_ATTRIBUTION_JS, render.BUY_ATTRIBUTION_JS)
            expected = expected.replace("var p={};if(a.getAttribute('data-ev-button'))",
                                        "if(a.getAttribute('data-ev')==='Download'&&(!e.isTrusted||e.defaultPrevented))return;"
                                        "var p={};if(a.getAttribute('data-ev-button'))")
            expected = re.sub(r'/\* ---- Futuristic touches \([^,\n]+, 2026-10-09\).*?\*/',
                              '/* Teal lighting, a frosted navigation bar, and button highlights. */',
                              expected, count=1, flags=re.S)
            expected = expected.replace('<a href="/support/">Support</a>', '<a href="/contact/">Support</a>')
            # 2026-12-16 (CEO, lever L13): the menu is five links, and the three that left are in the footer.
            expected = expected.replace(self.old_render._NAV_LINKS, render._NAV_LINKS)
            expected = expected.replace('<a href="/learn/">All guides</a></div>',
                                        '<a href="/learn/">All guides</a>\n<a href="/best/">Best-of lists</a>\n'
                                        '<a href="/how-to/">How-to fixes</a></div>')
            if brand.SITE_BRAND == "checkengine" and overrides.get("filename") != "404.html":
                expected = expected.replace("</head>", f"{SALE_BAR_TAG}\n</head>", 1)
            expected = re.sub(r"RULES (\d+)", r"rule \1", expected)
            landing = "<script>\n" + render.LANDING_SOURCE_JS + "\n</script>\n"
            self.assertIn(landing, expected)
            expected = expected.replace(landing, "", 1)
            guard = ""
            if SALE_BAR_TAG in expected:
                guard = render.OFFER_GUARD
                expected = expected.replace('<script type="application/ld+json">',
                                            render.OFFER_STYLE + '<script type="application/ld+json">', 1)
            position = '<script id="buy-attribution">' if 'href="/buy/?src=' in expected else '\n<script>\n/* Scroll reveal.'
            expected = expected.replace(position, landing.rstrip() + guard + position, 1)
            if guard:
                old = render.OFFER["variants"][0]["checkengine"]
                expected = expected.replace(old, render.price_sentence())
                expected = expected.replace(f'data-ev-price="{render.PRICE}"',
                                            f'data-ev-price="{render.PRICE_TODAY}"')
                expected = expected.replace(json.dumps(self.old_render._price_offers(False)[0]),
                                            json.dumps(render._price_offers(False)[0]))
                expected = render.offer_markup(expected)
            self.assertEqual(render.bare_css(expected).encode(), after)

    def test_email_referrals_and_clipboard_with_fallback(self):
        source = re.search(r'<script[^>]*>(.*?)</script>', render.PHONE_DOWNLOAD_JS, re.S)[1]
        self.assertNotRegex(source, r'fetch|XMLHttpRequest|sendBeacon|Storage|cookie|navigator\.share')
        harness = r'''
const assert = require('node:assert/strict');
const vm = require('node:vm');
const source = __SOURCE__;
async function check(href, expected, mode) {
  const sends = [{}, {}], clicks = [], copies = [], texts = [];
  let focused = false, removed = 0;
  const buttons = [0, 1].map(() => ({textContent: 'Copy the link',
    addEventListener: (event, fn) => { assert.equal(event, 'click'); clicks.push(fn); }}));
  const context = {URL, encodeURIComponent, window: {location: {href}}, navigator: {}, document: {
    activeElement: {focus() { focused = true; }},
    querySelectorAll: selector => selector === '[data-phone-send]' ? sends : buttons,
    createElement: tag => { assert.equal(tag, 'textarea'); const text = {style: {},
      select() { texts.push(this.value); }, remove() { removed++; }}; return text; },
    body: {appendChild() {}}, execCommand: name => { assert.equal(name, 'copy'); return mode !== 'failed'; }
  }};
  if (mode === 'clipboard' || mode === 'reject') context.navigator.clipboard = {
    writeText: text => { copies.push(text); return mode === 'reject' ? Promise.reject(Error('Denied')) : Promise.resolve(); }
  };
  vm.runInNewContext(source, context);
  for (const send of sends) {
    const mail = new URL(send.href);
    assert.equal(mail.protocol, 'mailto:');
    assert.equal(mail.pathname, '');
    assert.equal(mail.searchParams.get('subject'), 'Check Engine: download link');
    assert.equal(mail.searchParams.get('body'), 'Open this on your Mac or Windows PC to download Check Engine:\n\n' + expected);
  }
  clicks[0]();
  await Promise.resolve(); await Promise.resolve();
  assert.equal(buttons[0].textContent, mode === 'failed' ? 'Copy the link' : 'Link copied');
  assert.equal(buttons[1].textContent, 'Copy the link');
  assert.deepEqual(copies, ['clipboard', 'reject'].includes(mode) ? [expected] : []);
  assert.deepEqual(texts, mode === 'clipboard' ? [] : [expected]);
  assert.equal(removed, mode === 'clipboard' ? 0 : 1);
  assert.equal(focused, mode !== 'clipboard');
}
(async () => {
  for (const mode of ['clipboard', 'fallback', 'reject', 'failed']) {
    await check('https://checkengineseo.com/?ref=producthunt#try',
      'https://checkengineseo.com/download/?ref=producthunt', mode);
    await check('https://checkengineseo.com/download/?ref=PH%20%26%20friends&email=private',
      'https://checkengineseo.com/download/?ref=PH+%26+friends', mode);
    await check('https://example.test/?other=value', 'https://example.test/download/', mode);
  }
})().catch(error => { console.error(error); process.exitCode = 1; });
'''.replace("__SOURCE__", json.dumps(source))
        result = subprocess.run(["node", "-e", finishing(harness)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
