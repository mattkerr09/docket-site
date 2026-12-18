#!/usr/bin/env python3
"""A free Download button, and a plain line on what the free version gives, in the first screen of five pages (18 Dec 2026).

The pages are the home page, /download/, /pricing/, /best/screaming-frog-alternatives/ and /learn/what-is-claudebot/.
The home page's row sits under the picture of the free result, beside the price card, and is hidden on a phone, where the
card's "Send myself the link" is the next step. Each page is built into a scratch folder, so nothing under site/ changes.
"""
from __future__ import annotations

import html
import re
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import build  # noqa: E402
import home  # noqa: E402
import pages  # noqa: E402
import render  # noqa: E402

DASHES = re.compile("[–—]")
LINE = re.compile(r'<p class="free-dl-line">(.*?)</p>', re.S)


def text(fragment: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


class FreeDownloadRows(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory(prefix="test-free-dl-") as scratch, patch.object(render, "SITE", Path(scratch)):
            cls.download = Path(pages.download()).read_text(encoding="utf-8")
            cls.pricing = Path(build.pricing_page()).read_text(encoding="utf-8")
        cls.home = home.body()

    def test_the_line_says_what_the_free_version_gives_in_the_homes_own_words(self):
        said = text(LINE.search(render.free_dl_line())[1])
        self.assertIn("Free, with no account and no time limit.", said)
        self.assertIn("your score and every problem by name", said)
        self.assertIn("the worst one in full with its fix", said)
        # The home page's own free paragraph makes the same promise; the two may not part.
        self.assertIn("no account", home.FREE_STRONG)
        self.assertIn("no time limit", home.FREE_STRONG)
        self.assertFalse(DASHES.search(said))
        self.assertFalse(re.search(r"\d", said), said)

    def test_the_row_counts_each_placement_apart_and_follows_the_visitors_system(self):
        row = render.free_download_row("home-top")
        events = re.findall(r'data-ev="Download" data-ev-button="([^"]+)"', row)
        self.assertEqual(events[0], "home-top-free")
        self.assertTrue(all(len(src) <= 60 for src in events), events)
        self.assertEqual(len(set(events)), len(events))
        if render.WINDOWS:
            self.assertEqual(events, ["home-top-free", "home-top-free-win"])
            self.assertIn("dl-win", row)
            self.assertIn("dl-mac", row)
        self.assertEqual(len(re.findall(r'class="btn btn-lg', row)), len(events), "both buttons are filled")
        self.assertIn(f'to={render.DMG}', row)
        # The line follows the buttons.
        self.assertLess(row.index("hero-cta"), row.index("free-dl-line"))

    def test_the_home_row_is_under_the_free_result_and_gone_on_a_phone(self):
        figure = re.search(r'<figure class="hero-free">(.*?)</figure>', self.home, re.S)
        self.assertIsNotNone(figure)
        self.assertIn('<div class="hero-dl">', figure[1])
        self.assertLess(figure[1].index("</figcaption>"), figure[1].index('<div class="hero-dl">'))
        self.assertIn("home-top-free", figure[1])
        self.assertEqual(len(LINE.findall(self.home)), 1)
        phone = render.PHONE_DOWNLOAD_STYLE.split("@media", 1)[1]
        self.assertIn(".hero-sec .hero-dl{display:none}", phone)
        # The price card still has its own Download buttons, after Buy.
        self.assertIn('data-ev-button="home-try-free"', self.home)

    def test_the_download_page_opens_with_the_free_download(self):
        body = re.search(r"<article.*?</article>", self.download, re.S)[0]
        first = body.index('data-ev="Download"')
        self.assertIn("download-top-free", body[first:first + 300])
        self.assertLess(first, body.index('id="buy"'))
        self.assertLess(first, body.index('data-ev="Buy"'))
        self.assertEqual(len(LINE.findall(body)), 1)
        # The numbered steps keep their own Download links.
        self.assertIn('data-ev-button="download-steps"', body)

    def test_the_pricing_page_puts_the_line_under_its_download(self):
        body = re.search(r"<article.*?</article>", self.pricing, re.S)[0]
        self.assertEqual(len(LINE.findall(body)), 1)
        button = body.index('data-ev-button="pricing-page-try-free"')
        self.assertLess(button, body.index('class="free-dl-line"'))
        self.assertLess(body.index('class="free-dl-line"'), body.index('class="price-req"'))

    def test_the_short_line_sits_just_above_an_unchanged_answer_box(self):
        self.assertEqual(render.FREE_LINE_PAGES, {("best", "screaming-frog-alternatives"), ("learn", "what-is-claudebot")})
        box = render.answer_box("best-example")
        # The box is held under 30 words and has room for four more, so the line is not inside it.
        self.assertNotIn("free-dl-line", box)
        self.assertLess(len(text(box).split()), 30)
        said = text(render.FREE_SHORT_LINE)
        self.assertEqual(said, "Free, no account: your score and every problem by name.")
        self.assertIn("no account", home.FREE_STRONG)
        self.assertFalse(DASHES.search(said))

    def test_no_other_page_family_changed(self):
        # Buy blocks without the switch keep their markup, so the many pages that use them stay as they were.
        before = render.buy_block("x-page", try_app="x-page-try-free", phone=False, sale_first=True)
        after = render.buy_block("x-page", try_app="x-page-try-free", phone=False, sale_first=True, free_line=True)
        self.assertNotIn("free-dl-line", before)
        self.assertEqual(after.replace(render.free_dl_line(), ""), before)


if __name__ == "__main__":
    unittest.main()
