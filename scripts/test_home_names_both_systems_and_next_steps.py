#!/usr/bin/env python3
"""Check platform copy and Download and Buy links on the built home page."""
from decimal import Decimal
from html import unescape
from html.parser import HTMLParser
from pathlib import Path
import re
import unittest
from urllib.parse import parse_qs, urlsplit

from render import (OFFER, DMG, DMG_SIZE, MAC_HW, MACOS, WINDOWS, WIN_PUBLISHER, WIN_SETUP, WIN_SETUP_SIZE,
                    checkout_url, download_url)

ROOT = Path(__file__).resolve().parent.parent
BUY_PATH = urlsplit(checkout_url("home-hero")).path
DOWNLOAD_PATH = urlsplit(download_url("home-free-block")).path
ROW = r'<div class="hero-cta next-step">(.*?)</div>'
PLACEMENTS = {
    "home-after-recording": "watch",
    "home-after-robots": "ai-check",
    "home-after-compare": "compare",
    "home-after-faq": "faq",
}


class Links(HTMLParser):
    def __init__(self, markup):
        super().__init__()
        self.links = []
        self.attrs = None
        self.words = []
        self.before = ""
        self.mac_choices = set()
        self.feed(markup)

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            if self.before.rstrip().endswith(("On a Mac?", "Intel Mac?")):
                self.mac_choices.add(len(self.links))
            self.attrs = dict(attrs)
            self.words = []
        elif tag in {"div", "p", "section", "br"}:
            self.before = ""

    def handle_data(self, data):
        if self.attrs is not None:
            self.words.append(data)
        else:
            self.before = data

    def handle_endtag(self, tag):
        if tag == "a" and self.attrs is not None:
            self.links.append((self.attrs, " ".join("".join(self.words).split())))
            self.attrs = None
            self.before = ""


def link_parts(href):
    url = urlsplit(href)
    return url._replace(query=""), parse_qs(url.query, keep_blank_values=True)


def sources(attrs):
    return link_parts(attrs.get("href", ""))[1].get("src", [])


def destination(attrs):
    href = attrs.get("href", "")
    return link_parts(href)[1].get("to", [href])[0]


class HomeNextStepsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = (ROOT / "site/index.html").read_text(encoding="utf-8")

    def test_hero_names_both_systems(self):
        if not WINDOWS:
            self.skipTest("No Windows build")
        hero = re.search(r'<section class="hero-sec">(.*?)</section>', self.page, re.S)
        self.assertIsNotNone(hero, "Hero is missing")
        subtitle = re.search(r'<p class="hero-sub hero-get">(.*?)</p>', hero[1], re.S)
        self.assertIsNotNone(subtitle, "Hero subtitle is missing")
        self.assertEqual(unescape(subtitle[1]),
                         "You get the fix for every problem, written out in order. Not just a score.")
        # The first sentence of the first screen (CEO, 2026-12-16): what it is, which systems, how many checks, the price model.
        eyebrow = re.search(r'<span class="eyebrow">(.*?)</span></span></span>', hero[1], re.S)
        self.assertIsNotNone(eyebrow, "Hero eyebrow is missing")
        self.assertRegex(unescape(re.sub(r"<[^>]+>", "", eyebrow[1])),
                         r"^SEO audit app for Mac and Windows: \d+ checks, free to try, pay once$")

    def check_download_buttons(self, controls, src):
        expected = [(src, "btn-ghost", "dl-mac" if WINDOWS else "", DMG, "Download for Mac (Apple silicon)")]
        if WINDOWS:
            expected.append((src + "-win", "btn", "dl-win", WIN_SETUP, "Download for Windows"))
        self.assertEqual(len(controls), len(expected), src)
        for (attrs, label), (button, style, platform, installer, expected_label) in zip(controls, expected):
            self.assertEqual(label, expected_label, button)
            self.assertEqual(link_parts(attrs["href"]), link_parts(download_url(button, to=installer)), button)
            self.assertEqual(attrs.get("data-ev"), "Download", button)
            self.assertEqual(attrs.get("data-ev-button"), button)
            self.assertCountEqual(attrs.get("class", "").split(), f"{style} {platform}".split(), button)

    def check_next_steps(self, page):
        links = Links(page).links
        # The nav's Get link goes to the download page, even though it tracks a Buy event.
        buys = [(a, label) for a, label in links if a.get("href") != "/download/#buy"
                and (a.get("data-ev") == "Buy" or label.startswith("Buy ")
                     or urlsplit(a.get("href", "")).path == BUY_PATH)]
        hero = [(a, label) for a, label in buys if sources(a) == ["home-hero"]]
        self.assertEqual(len(hero), 1, "Expected one hero Buy link")
        hero_attrs, hero_label = hero[0]
        self.assertEqual(link_parts(hero_attrs["href"]), link_parts(checkout_url("home-hero")))
        hero_price = hero_attrs.get("data-ev-price")
        self.assertTrue(hero_price, "Hero Buy price is missing")
        for attrs, label in buys:
            self.assertIn("nofollow", attrs.get("rel", "").split(), attrs)
            self.assertEqual(attrs.get("data-ev"), "Buy", attrs)
            self.assertEqual(attrs.get("data-ev-price"), hero_price, attrs)
            for price in re.findall(r"\$\s*(\d[\d,]*(?:\.\d+)?)", label):
                self.assertEqual(Decimal(price.replace(",", "")), Decimal(hero_price), label)

        downloads = [a for a, _ in links if a.get("data-ev") == "Download"
                     or urlsplit(a.get("href", "")).path == DOWNLOAD_PATH]
        for src, section_id in PLACEMENTS.items():
            buy = [(a, label) for a, label in buys if src in sources(a)]
            self.assertEqual(len(buy), 1, f"Expected one Buy link for {src}")
            attrs, label = buy[0]
            self.assertEqual(label, hero_label + OFFER["text"], src)
            self.assertEqual(attrs.get("class"), hero_attrs.get("class"), src)
            self.assertEqual(attrs.get("data-ev-button"), src)
            self.assertEqual(link_parts(attrs["href"]), link_parts(checkout_url(src)), src)
            self.assertLessEqual(sum(src in sources(a) for a in downloads), 1, src)

            section = re.search(rf'<section\b[^>]*\bid="{section_id}">(.*?)</section>', page, re.S)
            self.assertIsNotNone(section, section_id)
            if section_id == "faq":
                row = re.match(r'\s*<div class="wrap">' + ROW, page[section.end():], re.S)
            else:
                row = re.search(ROW, section[1], re.S)
            self.assertIsNotNone(row, f"Missing next steps near {section_id}")
            controls = Links(row[1]).links
            self.assertTrue(controls, f"Empty next step row for {src}")
            self.assertEqual(controls[-1][0], attrs, section_id)
            download_src = "home-hero-check" if section_id == "ai-check" else src
            self.check_download_buttons(controls[:-1], download_src)

    def test_next_steps(self):
        self.check_next_steps(self.page)

    def test_missing_row_fails(self):
        row = next(m for m in re.finditer(ROW, self.page, re.S) if "home-after-recording" in m[1])
        without_row = self.page[:row.start()] + self.page[row.end():]
        with self.assertRaisesRegex(AssertionError, "home-after-recording"):
            self.check_next_steps(without_row)

    def test_free_version_downloads_and_requirements(self):
        block = re.search(r'<h2>Not ready to buy\? Try it free\.</h2>.*?</section>', self.page, re.S)
        self.assertIsNotNone(block, "Free-version block is missing")
        downloads = [(a, label) for a, label in Links(block[0]).links if a.get("data-ev") == "Download"
                     or urlsplit(a.get("href", "")).path == DOWNLOAD_PATH]
        self.check_download_buttons(downloads, "home-free-block")
        mac_class = "sub-fine dl-mac" if WINDOWS else "sub-fine"
        mac_requirements = re.escape(f'<p class="{mac_class}">{MACOS} or later, {MAC_HW}, {DMG_SIZE}, ')
        self.assertRegex(block[0], mac_requirements + r"notari[sz]ed by Apple\.</p>")
        if WINDOWS:
            self.assertIn(f'<p class="sub-fine dl-win">64-bit Windows, {WIN_SETUP_SIZE}, signed by {WIN_PUBLISHER}.</p>',
                          unescape(block[0]))

    def check_no_mac_only_downloads(self, page):
        parsed = Links(page)
        for index, (attrs, _) in enumerate(parsed.links):
            if not urlsplit(destination(attrs)).path.lower().endswith(".dmg") or index in parsed.mac_choices:
                continue
            message = f"Mac-only download: {attrs.get('data-ev-button') or attrs.get('href')}"
            self.assertLess(index + 1, len(parsed.links), message)
            win_attrs, win_label = parsed.links[index + 1]
            self.assertEqual(destination(win_attrs), WIN_SETUP, message)
            self.assertIn("dl-mac", attrs.get("class", "").split(), message)
            self.assertIn("dl-win", win_attrs.get("class", "").split(), message)

    @unittest.skipUnless(WINDOWS, "No Windows build")
    def test_no_mac_only_downloads(self):
        self.check_no_mac_only_downloads(self.page)

    @unittest.skipUnless(WINDOWS, "No Windows build")
    def test_missing_windows_download_fails(self):
        without_windows, removed = re.subn(
            r'<a\b[^>]*\bdata-ev-button="home-after-recording-win"[^>]*>.*?</a>',
            "", self.page, flags=re.S)
        self.assertEqual(removed, 1)
        with self.assertRaisesRegex(AssertionError, "Mac-only download: home-after-recording"):
            self.check_no_mac_only_downloads(without_windows)


if __name__ == "__main__":
    unittest.main()
