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
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))

import brand
import build
import render
sys.path.insert(1, str(HERE / "articles"))
import home
import pages
from test_sitewide_copy import sale_comparison

BASE = "7119c1591"  # The last build before the download links moved to /dl/.
SALE = "Black Friday sale: $19.99 once through December 2. Then $39."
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
        mac = match[1] + ' class="dl-mac"' + match["mac"]
        intel = f'<span class="dl-mac">{match["intel"]}</span>' if match["intel"] else ""
        win_src = match["src"] + "-win"
        win = (f'<noscript> &middot; </noscript><a rel="nofollow" class="dl-win" '
               f'href="/dl/?src={win_src}&to={render.WIN_SETUP}" data-ev="Download" data-ev-button="{win_src}">'
               '<strong>Try it free<noscript> for Windows</noscript></strong></a>' if render.WINDOWS else "")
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

    @classmethod
    def with_steady_home(cls, raw):
        phone_rules = """@media(max-width:700px){
  .hero-sec{padding-top:1.3rem}
  .hero-sec .price-card-h{font-size:var(--t-md);line-height:1.2}
  .hero-pills{gap:.35rem}
}"""
        clearance = '  .hero-sec .phone-download,.hero-sec .price-card>.hero-cta{padding-right:4.5rem}\n'
        raw = raw.replace(phone_rules, phone_rules.replace('  .hero-pills', clearance + '  .hero-pills'), 1)
        if cls.old_render.FOUNDING_OPEN:
            sale_style = """<style>
body > #kc-founding-bar{height:0}
.home-sale-slot{min-height:calc(1.84rem + 1px)}
@media(max-width:700px){.home-sale-slot{min-height:calc(1.72rem + 1px)}}
/* The sale bar can wrap at the worker's narrow breakpoint. */
@media(max-width:560px){.home-sale-slot{min-height:calc(2.88rem + 1px)}}
</style>"""
            phone_style = cls.old_render.PHONE_DOWNLOAD_STYLE
            raw = raw.replace(phone_style, phone_style + '\n' + sale_style, 1)
            grid = '<div class="grid-ovl" aria-hidden="true"></div>\n'
            slot = '<div class="home-sale-slot" aria-hidden="true"></div>\n'
            raw = raw.replace(grid, grid + slot, 1)
        return raw

    @classmethod
    def setUpClass(cls):
        cls.old_render = previous("render.py")
        with patch.dict(sys.modules, {"render": cls.old_render}):
            old_home = previous("articles/home.py")
            old_home.hero_check_block = previous("articles/hero_check.py").hero_check_block
            old_pages = previous("articles/pages.py")
        cls.temp = tempfile.TemporaryDirectory(prefix="test-phone-download-")
        cls.addClassCleanup(cls.temp.cleanup)
        root = Path(cls.temp.name)
        with patch.object(render, "SITE", root / "after"):
            cls.after = {"home": home.build().read_text(), "download": pages.download().read_text()}
        with patch.object(cls.old_render, "SITE", root / "before"):
            cls.before = {"home": old_home.build().read_text(), "download": old_pages.download().read_text()}

    def test_blocks_and_no_javascript_fallback(self):
        block = brand.html(render.PHONE_DOWNLOAD_BLOCK)
        self.assertIn("Check Engine runs on a Mac or a Windows PC. Send yourself the link and open it there.", block)
        self.assertIn('data-phone-send>Send myself the link</a>', block)
        self.assertIn('data-phone-copy aria-live="polite">Copy the link</button>', block)
        self.assertIn('<noscript><p>https://checkengineseo.com/download/</p></noscript>', block)
        for route, raw in self.after.items():
            self.assertEqual(raw.count(block), 2 if route == "home" else 1)
            self.assertEqual(raw.count('id="phone-download-script"'), 1)
            self.assertEqual(raw.count('id="phone-download-style"'), 1)
            self.assertIsNone(sale_comparison(raw, route))
        strip = re.search(r'<aside id="product-hunt-welcome".*?</aside>', self.after["home"], re.S)[0]
        self.assertIn(block, strip)
        self.assertIn('class="product-hunt-strip" hidden', strip)
        self.assertLess(self.after["download"].index(block), self.after["download"].index('<ol class="steps"'))

    def test_desktop_markup_and_existing_links_only_change_download_route(self):
        for route, raw in self.after.items():
            # Include installer tracking attributes and the Windows variant.
            links = lambda page: re.findall(r'<a\b[^>]*data-ev="Download"[^>]*>.*?</a>', page, re.S)
            expected = with_system_strip(self.with_download_forwarder(self.before[route]))
            if route == "home":
                expected = self.with_steady_home(expected)
            self.assertEqual(links(expected), links(raw))
            self.assertEqual(raw, expected)
        for windows in (False, True):
            for both in (False, True):
                with patch.object(render, "WINDOWS", windows), patch.object(self.old_render, "WINDOWS", windows):
                    before = self.old_render.download_buttons("mac", "win", both=both)
                    self.assertEqual(render.download_buttons("mac", "win", both=both),
                                     before.replace(OLD_DOWNLOAD, NEW_DOWNLOAD))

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
        for selector in ('#product-hunt-welcome>.hero-cta [data-ev="Download"]',
                         '.hero-sec [data-ev-button="home-try-free"]',
                         '.hero-sec [data-ev-button="home-hero-win"]'):
            self.assertIn(selector, media)
        self.assertIn('.hero-sec .phone-link,.hero-sec .mac-alt{display:none}', media)

    def test_sale_once_beside_buy_and_structured_offers_unchanged(self):
        before, after = self.before["download"], self.after["download"]
        self.assertEqual(before.count(SALE), 1)
        self.assertEqual(after.count(SALE), 1)
        self.assertIn('<p class="price-line">' + SALE + '</p>', after)
        schema = lambda raw: re.findall(r'<script type="application/ld\+json">.*?</script>', raw, re.S)
        self.assertEqual(schema(before), schema(after))
        compact = brand.html(render.PRICE_COMPACT)
        self.assertEqual(before.count(compact), after.count(compact))
        for route in self.before:
            self.assertEqual(build.page_fingerprint(self.before[route]), build.page_fingerprint(self.after[route]))

    def test_other_pages_only_change_link_tagger_and_system_strip(self):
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
            self.assertEqual(with_system_strip(self.with_download_forwarder(before)).encode(), after)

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
        result = subprocess.run(["node", "-e", harness], capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
