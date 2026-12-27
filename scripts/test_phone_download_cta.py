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
from test_sitewide_copy import sale_comparison

BASE = "7119c1591"  # The last build before the download links moved to /dl/.
OLD_DOWNLOAD = f'href="{render.HUB}/dl/docket?src='
NEW_DOWNLOAD = 'href="/dl/?src='


def previous(path, revision=BASE):
    source = subprocess.check_output(["git", "show", f"{revision}:scripts/{path}"], cwd=HERE, text=True)
    module = types.ModuleType("_previous_" + Path(path).stem)
    module.__file__ = str(HERE / path)
    exec(compile(source, module.__file__, "exec"), module.__dict__)
    return module


class PhoneDownloadTests(unittest.TestCase):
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
        self.assertEqual(queries, ["(max-width:700px)"])
        self.assertIn('.phone-download{display:block;', media)
        # The new masthead uses the home sheet. Keep its phone handoff and
        # the shared 48px controls independent of the old hero-sec markup.
        shared = (HERE.parent / "site/css/check-engine-home.css").read_text()
        self.assertIn('[data-platform="phone"] :is(.choose,.windows,.desktop-buy) { display:none }', shared)
        self.assertIn('[data-platform="phone"] :is(.send,.mobile-buy) { display:flex }', shared)
        self.assertIn(':not([data-platform]) :is(.send,.mobile-buy) { display:flex }', shared)
        self.assertRegex(shared, r'\.btn-ghost\) \{\s*min-height:48px;')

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
        expected = ('<main id="main"><a href="/buy/?src=phone-test" data-ev="Buy">Buy</a>'
                    '<p>Pro costs <span class="offer-slot" data-kc-cta><span data-offer-copy="sentence">$39 once.</span>'
                    '<wbr><span data-sale-then hidden></span></span></p></main>')
        with patch.multiple(render, PRICE_COMPACT="$39 once", OFFER={"text": "$39 once.", "sale": None, "then": ""}):
            self.assertEqual(render.offer_markup(raw), expected)
            self.assertEqual(render.offer_markup(expected), expected)

    def test_other_pages_match_expected_shared_changes(self):
        from test_buy_links_stay_on_our_domain import Anchors
        from test_measured_answers import Visible

        # Compare with the last inner-page renderer, which already has the
        # /dl/ forwarder, system-specific links and current checkout clock.
        old = previous("render.py", "348a14df14")
        args = dict(cat="learn", slug="phone-test", title="A title", desc="An answer", h1="A title",
                    crumb="Home", body="<p>A useful answer.</p>", published="2026-11-19")

        def sample(module, overrides, folder):
            if overrides.get("slug") == "" and "filename" not in overrides:
                overrides = dict(overrides, body=module.next_step_block("hub-learn"))
            with patch.object(module, "SITE", Path(self.temp.name) / folder):
                return module.render(**(args | overrides)).read_text()

        for overrides in ({}, dict(cat="", slug="", filename="404.html", noindex=True), dict(slug="")):
            # Compare the live renderer with only the new shared components
            # substituted. Keep all destinations, tracking and article copy.
            with patch.multiple(old, NAV=render.NAV, FOOTER=render.FOOTER,
                                OFFER_STYLE=render.OFFER_STYLE, sale_strip=render.sale_strip,
                                offer_fragment=render.offer_fragment, price_anchor_html=render.price_anchor_html):
                before = sample(old, overrides, "before")
            after = sample(render, overrides, "after")
            before = re.sub(r'<a class="skip-link".*?<div class="grid-ovl" aria-hidden="true"></div>\s*',
                            '', before, flags=re.S)
            self.assertEqual(Anchors(before).anchors, Anchors(after).anchors)
            self.assertEqual(Visible(before).text(), Visible(after).text())
            self.assertIn(render.INNER_STYLE, after)
            if render.OFFER_STYLE in before:
                self.assertIn(render.OFFER_STYLE, after)
            # Keep the old motion preference handler byte for byte. Only the
            # animation setup and the scroll observer around it went away.
            before = re.sub(r'/\* Scroll reveal\..*?  try \{\n    if \(window.matchMedia',
                            '(function () {\n  try {\n    if (window.matchMedia', before, flags=re.S)
            before = re.sub(r'  /\* GRANULARITY IS THE EFFECT.*?</script>', '})();\n</script>', before, flags=re.S)

            # Match everything outside the redesigned header and footer,
            # including all metadata, schema, event code and offer scripts.
            def without_layout(raw):
                raw = raw.replace(render.INNER_STYLE, "").replace(
                    '<link rel="preload" href="/fonts/dmsans-latin.woff2" as="font" type="font/woff2" crossorigin>', "")
                raw = raw.replace(old.bare_css(old.STYLE), "").replace(render.STYLE, "")
                raw = re.sub(r'<meta name="(?:theme-color|color-scheme)"[^>]*>', '', raw)
                raw = raw.replace('<html lang="en" class="check-engine-page">', '<html lang="en">')
                raw = re.sub(r'<a class="skip".*?</header>', '', raw, flags=re.S)
                raw = re.sub(r'<footer>.*?</footer>', '', raw, flags=re.S)
                return re.sub(r'\n+', '\n', raw)

            self.assertEqual(without_layout(before), without_layout(after))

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
