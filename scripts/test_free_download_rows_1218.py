#!/usr/bin/env python3
"""A free Download button, and a plain line on what the free version gives, near the top of five pages (18 Dec 2026).

The tests check order and wording in the built HTML; the first-screen position was measured in a browser at 1024x768 and 1440x800.
The pages are the home page, /download/, /pricing/, /best/screaming-frog-alternatives/ and /learn/what-is-claudebot/.
On the home page the free website check took the row's place on 21 December 2026, and the price card's free download comes
before Buy. Each page is built into a scratch folder, so nothing under site/ changes.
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
import ai_questions  # noqa: E402
import home  # noqa: E402
import pages  # noqa: E402
import render  # noqa: E402
import sf_alternatives  # noqa: E402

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
            cls.answer_pages = {
                "best/screaming-frog-alternatives": Path(sf_alternatives.sf_alternatives()).read_text(encoding="utf-8"),
                "learn/what-is-claudebot": Path(ai_questions.what_is_claudebot()).read_text(encoding="utf-8"),
            }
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

    def test_the_home_page_has_the_free_check_once_for_a_computer_and_once_for_a_phone(self):
        figure = re.search(r'<figure class="hero-free">(.*?)</figure>', self.home, re.S)
        self.assertLess(figure[1].index("</figcaption>"), figure[1].index('id="home-check"'))
        self.assertLess(self.home.index("</h1>"), self.home.index('id="home-check-phone"'))
        self.assertLess(self.home.index('id="home-check-phone"'), self.home.index('class="hero-sub hero-sub-line"'))
        self.assertNotIn("home-top-free", self.home)
        for place in ("home-check", "home-check-phone"):
            form = re.search(rf'<form class="home-check" id="{place}"(.*?)</form>', self.home, re.S)[1]
            self.assertIn("Check your site free, right here", form)
            self.assertIn('placeholder="yoursite.com"', form)
            self.assertIn("Check it free", form)
            self.assertIn("Up to 25 pages in about 30 seconds. No account.", form)
        # A phone shows only its own form; a computer only the one under the picture.
        self.assertIn("#home-check-phone{display:none}\n@media(max-width:700px){\n  #home-check{display:none}\n"
                      "  #home-check-phone{display:block", self.home)

    def test_the_price_card_puts_the_free_download_before_buy(self):
        card = self.home[self.home.index('class="buy-block price-card"'):]
        self.assertLess(card.index('data-ev-button="home-try-free"'), card.index('data-ev-button="home-hero"'))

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

    def test_the_two_answer_pages_name_the_app_in_a_line_just_above_the_box(self):
        self.assertEqual(set(self.answer_pages), {f"{cat}/{slug}" for cat, slug in render.FREE_LINE_PAGES})
        said = text(render.FREE_SHORT_LINE)
        self.assertTrue(said.startswith("Check Engine SEO is free to try, no account:"), said)
        self.assertIn("your score and every problem by name", said)
        self.assertFalse(DASHES.search(said))
        for path, page in self.answer_pages.items():
            with self.subTest(path):
                article = re.search(r"<article.*?</article>", page, re.S)[0]
                self.assertEqual(article.count('class="free-dl-line"'), 1)
                line = article.index('class="free-dl-line"')
                box = article.index('<aside class="callout compact answer-box">')
                between = article[line:box]
                # The line is the last thing before the box, and the box is still just before the first section.
                self.assertEqual(between.count("</p>"), 1, between)
                self.assertTrue(between.endswith("</p>"), between)
                self.assertLess(box, article.index("<h2"))
                self.assertEqual(article[box:].index("</aside>") + len("</aside>"), article[box:].index("<h2"))
                self.assertLess(len(text(article[box:article.index("</aside>", box)]).split()), 30)

    def test_other_answer_pages_do_not_get_the_line(self):
        # An answer page outside the list keeps the box alone.
        with tempfile.TemporaryDirectory(prefix="test-free-dl-") as scratch, patch.object(render, "SITE", Path(scratch)):
            page = Path(ai_questions.what_is_llms_txt()).read_text(encoding="utf-8")
        self.assertNotIn("free-dl-line", page)

    def test_no_other_page_family_changed(self):
        # Buy blocks without the switch keep their markup, so the many pages that use them stay as they were.
        before = render.buy_block("x-page", try_app="x-page-try-free", phone=False, sale_first=True)
        after = render.buy_block("x-page", try_app="x-page-try-free", phone=False, sale_first=True, free_line=True)
        self.assertNotIn("free-dl-line", before)
        self.assertEqual(after.replace(render.free_dl_line(), ""), before)


if __name__ == "__main__":
    unittest.main()
