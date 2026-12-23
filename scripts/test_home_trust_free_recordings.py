#!/usr/bin/env python3
"""Check the built homepage's free offer, trust row and two audit recordings."""
from datetime import date, timedelta
from html import unescape
import json
from pathlib import Path
import re
import unittest
from unittest.mock import patch
from xml.etree import ElementTree

from build import home
from render import REFUND_DAYS, WIN_PUBLISHER, _human_date, speed_words

ROOT = Path(__file__).resolve().parent.parent


def demo_subtitle(markup: str) -> str:
    match = re.search(r'<section class="sec" id="watch">.*?<p class="sec-sub" data-brand-history>(.*?)</p>',
                      markup, re.S)
    assert match, "One real audit subtitle is missing"
    return " ".join(unescape(match[1]).split())


def trust_pills(markup: str) -> list:
    match = re.search(r'<p class="hero-pills">.*?</p>(?=\s*</div>)', markup, re.S)
    assert match, "Trust row is missing from the end of the card"
    return [(pill.tag, pill.attrib, pill.text) for pill in ElementTree.fromstring(match[0])]


class HomeTrustFreeRecordingsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = (ROOT / "site/index.html").read_text(encoding="utf-8")

    def test_free_version_copy(self):
        self.assertIn(
            '<h2 class="price-card-h">Free version: your score and every problem by name. '
            'Pay once for every fix.</h2>', self.page)
        self.assertIn(
            '<p class="hero-free-line"><strong>Free, with no account, no key and no time limit.</strong>',
            self.page)

    def test_built_trust_pills_and_links_in_order(self):
        card = self.page.split('<div class="buy-block price-card" data-kc-cta>', 1)[1]
        card = card.split('<figure class="hero-free">', 1)[0]
        self.assertEqual(trust_pills(card), [
            ("span", {"class": "pill"}, "Notarized by Apple"),
            ("span", {"class": "pill"}, f"Signed by {WIN_PUBLISHER}"),
            ("a", {"class": "pill", "rel": "noopener",
                   "href": "https://apps.microsoft.com/detail/xpdf21r6w95n99?cid=docketseo-home-trust"},
             "On the Microsoft Store"),
            ("a", {"class": "pill", "href": "/legal/refunds/"}, f"{REFUND_DAYS}-day refund"),
            ("span", {"class": "pill"}, "One license, all your sites"),
        ])

    def test_built_trust_pills_wrap_as_whole_pills(self):
        styles = re.findall(r'<style\b[^>]*>(.*?)</style>', self.page, re.S)
        css = re.sub(r'/\*.*?\*/', '', "\n".join(styles), flags=re.S)
        rules = re.findall(r'([^{}]+)\{([^{}]+)\}', css)
        self.assertRegex(css, r'\.hero-pills\s*\{[^}]*\bflex-wrap\s*:\s*wrap\b')
        self.assertRegex(css, r'\.pill\s*\{[^}]*\bwhite-space\s*:\s*nowrap\b')
        for selector, declarations in rules:
            if re.search(r'\.hero-pills\b', selector):
                self.assertNotRegex(declarations, r'\bflex-wrap\s*:\s*nowrap\b', selector)
            if re.search(r'\.pill\b', selector):
                for value in re.findall(r'\bwhite-space\s*:\s*([^;}]+)', declarations):
                    self.assertEqual(value.strip(), "nowrap", selector)

    def test_windows_pills_follow_installer_and_store_availability(self):
        for windows, store, expected in ((False, home.MS_STORE, 3), (True, "", 4)):
            with self.subTest(windows=windows), patch.object(home, "WINDOWS", windows), \
                    patch.object(home, "MS_STORE", store):
                pills = trust_pills(home.hero_card("home-hero", try_app="home-try-free"))
                self.assertEqual(len(pills), expected)
                self.assertNotIn("On the Microsoft Store", [words for _, _, words in pills])
                self.assertEqual(f"Signed by {WIN_PUBLISHER}" in [words for _, _, words in pills],
                                 windows)

    def test_built_page_explains_the_two_crawl_times(self):
        recordings = [json.loads((ROOT / "data" / f"{name}-recording.json").read_text(encoding="utf-8"))
                      for name in ("hero", "demo")]
        hero, demo = recordings
        if hero["target"] == demo["target"] and hero["seconds"] != demo["seconds"]:
            sub = demo_subtitle(self.page)
            self.assertIn("second recording", sub)
            self.assertIn(demo["target"].split("//")[-1], sub)
            self.assertIn(_human_date(demo["recorded"]), sub)
            self.assertIn(speed_words(demo["seconds"]), sub)
            self.assertRegex(self.page, r'<p class="hero-maker">[^<]*'
                             + re.escape(speed_words(hero["seconds"])))
            if hero["recorded"] == demo["recorded"]:
                self.assertIn("the same day", sub)
            else:
                self.assertNotIn("the same day", sub)

    def test_equal_times_or_different_targets_keep_the_original_sentence(self):
        demo = home.DEMO
        for hero in (dict(demo), dict(demo, target="https://example.test", seconds=demo["seconds"] + 1)):
            with self.subTest(hero=hero), patch.object(home, "DEMO", demo), patch.object(home, "HERO", hero):
                sub = demo_subtitle(home._demo_section())
                expected = (f"Docket auditing {home.recorded_site(demo)}, recorded {_human_date(demo['recorded'])}: "
                            f"the crawl in {speed_words(demo['seconds'])}, a score of {demo['score']}, "
                            "then the fix list narrowed to one area and one finding opened with the "
                            "markup to paste. A screen recording of the real app; the crawl is sped up.")
                self.assertEqual(sub, expected)

    def test_second_recording_on_another_day_uses_its_own_date(self):
        demo = home.DEMO
        earlier = date.fromisoformat(demo["recorded"]) - timedelta(days=1)
        hero = dict(demo, seconds=demo["seconds"] + 1, recorded=earlier.isoformat())
        with patch.object(home, "DEMO", demo), patch.object(home, "HERO", hero):
            sub = demo_subtitle(home._demo_section())
        self.assertIn(f"second recording of the same audit of {home.recorded_site(demo)}, made on {_human_date(demo['recorded'])}",
                      sub)
        self.assertNotIn("the same day", sub)

    def test_captions_name_the_site_the_recording_audited(self):
        for run, tag in ((home.HERO, "hero-video"), (home.DEMO, "demo-video")):
            shown = run["target"].split("//")[-1]
            label = re.search(r'<video class="%s".*?aria-label="([^"]*)"' % tag, self.page, re.S).group(1)
            self.assertIn(f"auditing {shown}:", label)
        caption = re.search(r'id="hero-recording">.*?<figcaption[^>]*>(.*?)</figcaption>', self.page, re.S).group(1)
        self.assertIn(f"auditing {home.recorded_site(home.HERO)}, recorded", caption)


if __name__ == "__main__":
    unittest.main()
