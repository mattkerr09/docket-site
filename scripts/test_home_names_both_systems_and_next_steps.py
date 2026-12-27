#!/usr/bin/env python3
"""Check the redesigned home download choices, releases and Buy placements."""
from decimal import Decimal
import re
import unittest
from urllib.parse import parse_qs, urlsplit

from render import DMG, DMG_SIZE, INTEL_DMG, MACOS, WIN_PUBLISHER, WIN_SETUP, WIN_SETUP_SIZE
from test_new_home_1227 import HTML, Page, visible


def section(name):
    match = re.search(rf'<section\b[^>]*\bid="{name}"[^>]*>.*?</section>', HTML, re.S)
    if match is None:
        raise AssertionError(f"Missing section {name}")
    return match[0]


def downloads(raw):
    return [a for a in Page(raw).attrs("a") if a.get("href", "").startswith("/dl/?")]


class HomeNextStepsTests(unittest.TestCase):
    def test_hero_names_both_systems(self):
        hero = HTML.split('<section class="wrap hero"', 1)[1].split("</section>", 1)[0]
        self.assertIn("free seo audit of your whole site on mac or windows", visible(hero))
        self.check_paired(downloads(hero), ("home-try-free", "home-try-free-intel", "home-hero-win"))
        self.assertIn("Download for Mac", hero)
        self.assertEqual(hero.count('class="mac-list"'), 1)

    def check_paired(self, links, sources):
        self.assertEqual(len(links), len(sources), f"Unpaired platform downloads: {sources}")
        for link, source, target, label in zip(links, sources, (DMG, INTEL_DMG, WIN_SETUP),
                                               ("Mac (Apple silicon)", "Intel Mac", "Windows")):
            url = urlsplit(link["href"])
            self.assertEqual((url.netloc, url.path), ("", "/dl/"))
            self.assertEqual(parse_qs(url.query), {"src": [source], "to": [target]})
            self.assertEqual(link["data-ev"], "Download")
            self.assertEqual(link["data-ev-button"], source)
            self.assertEqual(link["aria-label"], "Download for " + label)
            self.assertEqual(link["rel"], "nofollow")

    def test_free_version_downloads_and_requirements(self):
        block = section("downloads")
        self.check_paired(downloads(block), ("home-free-block", "home-free-block-intel", "home-free-block-win"))
        self.assertIn(f"{MACOS} or later, {DMG_SIZE}.".lower(), visible(block))
        self.assertIn(f"64-bit Windows, {WIN_SETUP_SIZE}. Signed by {WIN_PUBLISHER}.".lower(), visible(block))
        self.assertIn("apple has notarized the app", visible(block))

    def test_closing_downloads_are_complete(self):
        block = HTML.split('<section class="wrap close"', 1)[1].split("</section>", 1)[0]
        self.check_paired(downloads(block), ("home-after-faq", "home-after-faq-intel", "home-after-faq-win"))

    def test_missing_windows_download_fails(self):
        links = downloads(section("downloads"))
        with self.assertRaisesRegex(AssertionError, "Unpaired platform downloads"):
            self.check_paired(links[:-1], ("home-free-block", "home-free-block-intel", "home-free-block-win"))

    def test_buy_next_steps_keep_source_and_current_price(self):
        placements = {"watch": "home-after-recording", "ai-check": "home-after-robots",
                      "client-reports": "home-after-compare", "faq": "home-after-faq"}
        [hero] = [a for a in Page(HTML).attrs("a") if a.get("data-ev-button") == "home-hero"
                  and a.get("data-ev") == "Buy"]
        for name, source in placements.items():
            with self.subTest(section=name):
                result = [a for a in Page(section(name)).attrs("a") if a.get("data-ev") == "Buy"]
                self.assertEqual(len(result), 1)
                [buy] = result
                self.assertEqual(buy["href"], f"/buy/?src={source}")
                self.assertEqual(buy["data-ev-button"], source)
                self.assertIn("nofollow", buy["rel"].split())
                self.assertEqual(Decimal(buy["data-ev-price"]), Decimal(hero["data-ev-price"]))


if __name__ == "__main__":
    unittest.main()
