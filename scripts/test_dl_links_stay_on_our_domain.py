#!/usr/bin/env python3
"""Check built release download links and run the forwarding script in Node."""
import json
from pathlib import Path
import re
import subprocess
import unittest
from urllib.parse import quote, urlsplit
from xml.etree import ElementTree

import facts
from render import BASE, DMG, INTEL_DMG, LANDING_SOURCE_JS, LINUX, MS_STORE, RELEASE, REPO, WIN_SETUP
from test_buy_links_stay_on_our_domain import Anchors
from test_sale_bar_tag import TAG as SALE_BAR_TAG
from verify_download_path import release_links

SITE = Path(__file__).resolve().parent.parent / "site"
FORWARDER = SITE / "dl/index.html"
HUB = "https://kerr-affiliate-hub.kerrco.workers.dev"
ENDPOINT = HUB + "/dl/docket"
FALLBACK_PREFIX = f"{ENDPOINT}?src=site-dl&to="
FALLBACK = FALLBACK_PREFIX + DMG
DOWNLOAD_HREF = re.compile(r"/dl/\?src=([a-z0-9_.-]+)&to=([^&?#]+)")
RELEASE_DIR = f"{REPO}/releases/download/{RELEASE}/"
# The Windows extension uses the installer tag and a numeric filename.
WINDOWS_RELEASE_DIR = f"{REPO}/releases/download/{facts.win_tag()}/"
BUNDLES = {f"{RELEASE_DIR}Docket-{RELEASE.lstrip('v')}-{arch}.mcpb" for arch in ("macos", "linux-x86_64")}
BUNDLES.add(f"{WINDOWS_RELEASE_DIR}Docket-{facts.win_version()}-windows-x64.mcpb")
EXPECTED_TARGETS = BUNDLES | {url for url in (DMG, INTEL_DMG, WIN_SETUP) if url}
DIRECT_FILES = {("download/index.html", RELEASE_DIR + "SHA256SUMS"), ("download/index.html", LINUX)}
if WIN_SETUP and "win_tag" in facts.download():
    DIRECT_FILES.add(("download/index.html", WINDOWS_RELEASE_DIR + "SHA256SUMS"))


class DownloadLinks(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.raw = FORWARDER.read_text(encoding="utf-8")
        cls.targets_json = re.search(r'<script type="application/json" id="dl-targets">(.*?)</script>', cls.raw)[1]
        cls.targets = json.loads(cls.targets_json)
        cls.forward = re.search(r'<script id="dl-forward">(.*?)</script>', cls.raw, re.S)[1]

    def check_link(self, page, attrs):
        href = attrs.get("href", "")
        url = urlsplit(href)
        event = attrs.get("data-ev")
        button = attrs.get("data-ev-button", "")
        if url.hostname == urlsplit(HUB).hostname and url.path.startswith("/dl/"):
            self.assertEqual(page, "dl/index.html", "page links directly to the download hub")
            self.assertTrue(href.startswith(FALLBACK_PREFIX), "wrong fallback URL")
            self.assertIn(href.removeprefix(FALLBACK_PREFIX), self.targets, "wrong fallback URL")
            self.assertIsNone(event, "fallback has an extra Download event")
            self.assertIn("nofollow", attrs.get("rel", "").split())
            return attrs.get("id"), href
        if event == "Download" and (url.scheme, url.netloc, url.path) == (
                "https", "apps.microsoft.com", urlsplit(MS_STORE).path):
            self.assertTrue(button.endswith("-msstore"))
            return None
        if "/releases/download/" in url.path:
            self.assertIn((page, href), DIRECT_FILES, "page links directly to a release file")
            return None
        if event != "Download" and url.path.rstrip("/") != "/dl":
            return None
        match = DOWNLOAD_HREF.fullmatch(href)
        self.assertIsNotNone(match, "expected /dl/?src= with a final unencoded to=")
        self.assertIn(match[2], self.targets, "file is missing from the allow-list")
        self.assertIn("nofollow", attrs.get("rel", "").split(), "missing nofollow")
        if button:
            self.assertEqual(button, match[1], "Download button tag differs from src")
            self.assertEqual(event, "Download")
        return match[2]

    def test_built_download_links_and_allow_list(self):
        self.assertCountEqual(self.targets, EXPECTED_TARGETS)
        files, fallbacks, choice_links = set(), [], []
        count = 0
        for path in sorted(SITE.rglob("*.html")):
            page = path.relative_to(SITE).as_posix()
            for attrs, noscript in Anchors(path.read_text(encoding="utf-8")).anchors:
                with self.subTest(page=page, href=attrs.get("href")):
                    result = self.check_link(page, attrs)
                    if page == "dl/index.html" and isinstance(result, tuple) and not result[0]:
                        self.assertFalse(noscript)
                        self.assertIn('id="dl-choices"', self.raw)
                        self.assertTrue(attrs.get("aria-label"))
                        choice_links.append(result)
                    elif isinstance(result, tuple):
                        fallbacks.append(result)
                    elif result:
                        files.add(result)
                        count += 1
        self.assertEqual(fallbacks, [("dl-go", FALLBACK)])
        self.assertCountEqual(choice_links, [(None, FALLBACK_PREFIX + target) for target in self.targets])
        self.assertSetEqual(files | {DMG}, set(self.targets))
        self.assertGreaterEqual(count, 50)
        print(f"Checked {count} release download links and {len(files)} file URLs.")

    def test_bad_links_are_refused(self):
        href = f"/dl/?src=test&to={DMG}"
        good = {"href": href, "rel": "nofollow", "data-ev": "Download", "data-ev-button": "test"}
        for change, message in (
            ({"href": FALLBACK}, "directly to the download hub"),
            ({"href": DMG}, "directly to a release file"),
            ({"href": WINDOWS_RELEASE_DIR + "SHA256SUMS"}, "directly to a release file"),
            ({"href": BASE + href}, "expected /dl/"),
            ({"href": "/dl/?to=" + DMG + "&src=test"}, "expected /dl/"),
            ({"href": href + "&ls=reddit"}, "expected /dl/"),
            ({"href": "/dl/?src=test&to=" + quote(DMG, safe="")}, "file is missing"),
            ({"href": href + ".bogus"}, "file is missing"),
            ({"rel": "noopener nofollow-other"}, "missing nofollow"),
            ({"data-ev-button": "wrong"}, "tag differs from src"),
        ):
            with self.subTest(change=change), self.assertRaisesRegex(AssertionError, message):
                self.check_link("index.html", good | change)
        self.assertEqual(self.check_link("index.html", good), DMG)
        with self.assertRaisesRegex(AssertionError, "wrong fallback URL"):
            self.check_link("dl/index.html", {"href": FALLBACK.replace("site-dl", "other")})

    def test_forwarder_has_chrome_and_is_noindex(self):
        self.assertIn('<meta name="robots" content="noindex">', self.raw)
        self.assertIn('<nav aria-label="Main">', self.raw)
        self.assertIn("<footer>", self.raw)
        for loc in ElementTree.parse(SITE / "sitemap.xml").findall(".//{*}loc"):
            self.assertNotEqual(urlsplit(loc.text).path.rstrip("/"), "/dl")
        hub_tag = f'<script src="{HUB}/snippet.js" defer></script>\n'
        self.assertEqual(self.raw.count(hub_tag), 1)
        external = self.raw.replace(SALE_BAR_TAG + "\n", "", 1).replace(hub_tag, "", 1)
        self.assertNotRegex(external, r"<script\b[^>]*\ssrc=")
        self.assertNotIn("plausible(", self.raw)
        self.assertNotIn('"offers":', self.raw)
        self.assertIn('<p id="dl-retry" hidden>', self.raw)
        for platform in ("mac", "windows", "extension"):
            section = re.search(rf'<section id="dl-{platform}" hidden>(.*?)</section>', self.raw, re.S)[1]
            self.assertIn("<ol>", section)
            self.assertEqual(section.count("<li>"), 3)

    def test_verify_rules_keep_direct_files_and_find_wrapped_files(self):
        href = f"/dl/?src=test&amp;to={DMG}"
        sums = RELEASE_DIR + "SHA256SUMS"
        raw = f'<a href="{href}">app</a><a href="{sums}">sums</a><code>{DMG}.bogus</code>'
        self.assertSetEqual(release_links(raw), {DMG, sums})
        self.assertSetEqual(release_links(f'<a href="/wrong/?src=test&to={DMG}">app</a>'), set())

    def test_forwarder_in_node(self):
        subprocess.run(["node", "-e", r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const {base, endpoint, dmg, win, targets, forward, tagger} = JSON.parse(fs.readFileSync(0, 'utf8'));
const saved = JSON.stringify({exp: 2000, v: {landing_source: 'meta', ref: 'affiliate-id'}});
const href = '/dl/?src=test&to=' + dmg;
function check(link, expected = {}, options = {}) {
  const {referrer = '', navigator = {}, landing = null, affiliate = null, blocked = false} = options;
  const nodes = {'dl-choices': {hidden: false}, 'dl-targets': {textContent: JSON.stringify(targets)}, 'dl-go': {}, 'dl-file': {},
    'dl-back': {hidden: true}, 'dl-mac': {hidden: true}, 'dl-windows': {hidden: true},
    'dl-extension': {hidden: true}, 'dl-retry': {hidden: true}};
  const started = [];
  Object.defineProperty(nodes['dl-file'], 'src', {set: url => started.push(url)});
  function storage(expected, value) {
    return {getItem(key) {
      assert.equal(key, expected);
      if (blocked) throw Error('storage blocked');
      return value;
    }};
  }
  vm.runInNewContext(forward, {URL, URLSearchParams, location: new URL(link, base), navigator,
    Date: {now: () => 1000}, document: {referrer, getElementById: id => nodes[id]},
    sessionStorage: storage('dk_ls', landing), localStorage: storage('kc_aff', affiliate)});
  const {src = 'site-dl', to = dmg, tags = '', back} = expected;
  if (to === null) {
    assert.deepEqual(started, []);
    assert.equal(nodes['dl-choices'].hidden, false);
    assert.equal(nodes['dl-retry'].hidden, true);
    return;
  }
  assert.equal(nodes['dl-choices'].hidden, true);
  assert.equal(nodes['dl-go'].ariaLabel, nodes['dl-go'].textContent);
  if (to.endsWith('.dmg')) assert.ok(nodes['dl-go'].textContent.includes(to === dmg ? 'Mac (Apple silicon)' : 'Mac (Intel)'));
  if (to === win) assert.equal(nodes['dl-go'].textContent, 'Download for Windows');
  const want = endpoint + '?src=' + src + tags + '&to=' + to;
  assert.deepEqual(started, [want], link);
  assert.equal(nodes['dl-go'].href, want, link);
  assert.equal(nodes['dl-retry'].hidden, false, link);
  assert.equal(nodes['dl-mac'].hidden, !to.endsWith('.dmg'), link);
  assert.equal(nodes['dl-windows'].hidden, to !== win, link);
  assert.equal(nodes['dl-extension'].hidden, !to.endsWith('.mcpb'), link);
  assert.equal(nodes['dl-back'].hidden, !back, referrer);
  assert.equal(nodes['dl-back'].href, back, referrer);
}
for (const to of targets) {
  check('/dl/?src=Blog_Post.1-%26%3C%3E&to=' + to, {src: 'blog_post.1-', to});
}
check('/dl/?src=' + 'x'.repeat(100) + '&to=' + dmg, {src: 'x'.repeat(60)});
check('/dl/?src=%3C%3E&to=' + dmg);
check('/dl/?src=%3C%3E', {to: null});
check('/dl/', {to: null});
check('/dl/', {to: null}, {navigator: {platform: 'MacIntel'}});
if (win) {
  const windows = {navigator: {userAgentData: {platform: 'Windows'}}};
  check('/dl/', {to: win}, windows);
  check('/dl/', {to: win}, {navigator: {userAgent: 'Windows NT 10.0'}});
  check(href, {src: 'test'}, windows);
  for (const to of [
    'https://evil.example/file.dmg', '//evil.example/file.dmg', 'javascript:alert(1)',
    dmg + '.exe', 'https://evil.example/?to=' + dmg, dmg.replace('https:', 'HTTPS:'),
    dmg.replace('github.com', 'GITHUB.com'), dmg.replace('.dmg', '.DMG'),
    encodeURIComponent(dmg), encodeURIComponent(encodeURIComponent(dmg)),
    dmg.replace('https:', 'https%3A'), dmg + '?other=1', dmg + '#other',
    dmg + '&extra=1', dmg + '&to=' + dmg, 'bad&to=' + dmg, 'bad&%74o=' + dmg,
  ]) {
    // A Windows default makes it visible if an encoded Mac URL was accepted.
    check('/dl/?src=test&to=' + to, {src: 'test', to: win}, windows);
  }
}
check('/dl/?src=test&to=https://evil.example', {src: 'test', to: null});
check('/dl/?src=test&ct=0&ls=unknown&metadata_ref=forged&to=' + dmg, {src: 'test'});
check(href, {src: 'test', tags: '&ls=meta'}, {affiliate: saved});
check(href, {src: 'test', tags: '&ls=reddit'}, {landing: 'reddit', affiliate: saved});
check(href, {src: 'test'}, {affiliate: JSON.stringify({exp: 999, v: {landing_source: 'reddit'}})});
check(href, {src: 'test'}, {affiliate: JSON.stringify({exp: 2000, v: {landing_source: {toString: ''}}})});
check(href, {src: 'test'}, {blocked: true, landing: 'reddit', affiliate: saved});
const back = base + '/download/?ref=reddit#buy';
check(href, {src: 'test', back}, {referrer: back});
for (const referrer of ['https://example.net/', base + '.example.net/', base + '@example.net/',
  'http://' + new URL(base).host + '/', 'blob:' + base + '/id', 'javascript:alert(1)']) {
  check(href, {src: 'test'}, {referrer});
}
const callbacks = {};
const anchor = {href, tagName: 'A', getAttribute: key => anchor[key], setAttribute: (key, value) => anchor[key] = value};
vm.runInNewContext(tagger, {URLSearchParams, location: {search: '?ref=chatgpt.com'},
  sessionStorage: {setItem() {}}, document: {readyState: 'loading', querySelectorAll: () => [anchor],
    addEventListener: (name, fn) => callbacks[name] = fn}});
callbacks.DOMContentLoaded();
const tagged = '/dl/?src=test&ls=chatgpt&to=' + dmg;
assert.equal(anchor.href, tagged);
callbacks.click({target: anchor, isTrusted: false});
assert.equal(anchor.href, tagged);
callbacks.click({target: anchor, isTrusted: true, composedPath: () => [null, anchor]});
callbacks.click({target: anchor, isTrusted: true});
assert.equal(anchor.href, '/dl/?src=test&ls=chatgpt&ct=1&to=' + dmg);
check(anchor.href, {src: 'test', tags: '&ct=1&ls=chatgpt'}, {blocked: true});
"""], input=json.dumps(dict(base=BASE, endpoint=ENDPOINT, dmg=DMG, win=WIN_SETUP,
                           targets=self.targets, forward=self.forward, tagger=LANDING_SOURCE_JS)),
                       text=True, check=True, timeout=15)
        self.assertIn(LANDING_SOURCE_JS, (SITE / "index.html").read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
