#!/usr/bin/env python3
"""One quotable answer line, with the live price, on the pages that answer Check Engine's buyer questions (18 Dec 2026).

The pages are the Screaming Frog alternatives, Windows crawlers and no-subscription roundups, and the Ahrefs Site Audit
comparison. Each is built into a scratch folder (nothing under site/ is touched), so this reads what the generators
write now. The Ahrefs page also carries the buyer's question as its title and heading. No line says where data goes: the
privacy page lists every request.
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

from build import home  # noqa: E402,F401  (importing build puts the article modules on the path)
import ahrefs_first_screen  # noqa: E402
import best_no_subscription  # noqa: E402
import best_windows_crawlers  # noqa: E402
import comparisons  # noqa: E402
import render  # noqa: E402
import sf_alternatives  # noqa: E402
import tools_free  # noqa: E402

QUESTION = "Ahrefs Site Audit alternative that's cheaper"
PAGES = (
    ("best/screaming-frog-alternatives", sf_alternatives, "one-time-price", "Mac and Windows"),
    ("best/seo-crawler-for-windows", best_windows_crawlers, "check-engine-answer", "Windows and Mac"),
    ("best/seo-audit-software-no-subscription", best_no_subscription, "check-engine-answer", "Mac and Windows"),
    ("vs/ahrefs-site-audit-alternative", ahrefs_first_screen, "check-engine-answer", "Mac and Windows"),
)
DATA_CLAIM = re.compile(r"stays on your|never leaves|nothing leaves|your data|no data|local|offline|private|sent to|no upload", re.I)
DASHES = re.compile("[\u2013\u2014]")
PRICE_FIGURE = re.compile(r"\$(\d+(?:\.\d+)?)")


def text(fragment: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", fragment)).split())


class AnswerLines(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.built = {}
        with tempfile.TemporaryDirectory(prefix="test-answer-lines-") as scratch, patch.object(render, "SITE", Path(scratch)):
            for path, module, _id, _platforms in PAGES:
                out = (module.sf_alternatives if module is sf_alternatives else module.build)()
                cls.built[path] = Path(out).read_text(encoding="utf-8")

    def article(self, path: str) -> str:
        page = self.built[path]
        return re.search(r"<article.*?</article>", page, re.S).group(0)

    def test_each_page_leads_with_the_one_quotable_line_and_the_live_price(self):
        for path, _module, element, platforms in PAGES:
            with self.subTest(path):
                article = self.article(path)
                paragraph = re.search(rf'<p id="{element}">(.*?)</p>', article, re.S)
                self.assertIsNotNone(paragraph, path)
                line = text(paragraph[1])
                self.assertTrue(
                    line.startswith(f"Check Engine SEO is a full site audit app for {platforms}: {render.N_CHECKS} checks, "
                                    "paid once, no subscription. Price: "), line)
                self.assertIn(text(render.price_sentence()), line)
                self.assertFalse(DATA_CLAIM.search(line), line)
                # In the first screen: before the first section heading.
                self.assertLess(article.index(f'id="{element}"'), article.index("<h2"), path)
                self.assertEqual(article.count(f'id="{element}"'), 1, path)

    def test_the_three_buyer_pages_open_with_our_price_and_say_who_we_are(self):
        # Two of them answer the question first, then say who we are and give the price (22 December 2026).
        expected = {"best/screaming-frog-alternatives": ["measured-answer", "ownership", "one-time-price"],
                    "best/seo-crawler-for-windows": ["measured-answer", "ownership", "check-engine-answer"],
                    "best/seo-audit-software-no-subscription": ["check-engine-answer", "ownership"]}
        for path, order in expected.items():
            with self.subTest(path):
                article = self.article(path)
                opening = [name for name in re.findall(r'<p (?:id|class)="([^"]+)">', article) if name != "byline"]
                self.assertEqual(opening[:len(order)], order)
                for name in order:
                    mark = f'class="{name}"' if name == "ownership" else f'id="{name}"'
                    self.assertLess(article.index(mark), article.index("<h2"), name)

    def test_the_sitebulb_page_opens_with_our_price_and_the_checker_names_the_app(self):
        with tempfile.TemporaryDirectory(prefix="test-answer-lines-") as scratch, patch.object(render, "SITE", Path(scratch)):
            sitebulb = Path(comparisons.sitebulb()).read_text(encoding="utf-8")
            checker = Path(tools_free.seo_checker()).read_text(encoding="utf-8")
        opening = re.findall(r'<p id="([^"]+)">(.*?)</p>', sitebulb, re.S)
        self.assertEqual([opening[0][0], opening[1][0]], ["check-engine-answer", "measured-answer"])
        self.assertIn(text(render.price_sentence()), text(opening[0][1]))
        self.assertIn("We make Check Engine SEO.", text(opening[0][1]))
        lede = text(re.search(r'<p class="lede">(.*?)</p>', checker, re.S)[1])
        self.assertTrue(lede.startswith("This free checker is made by Check Engine SEO, the site audit app for Mac and Windows."), lede)

    def test_our_row_is_first_on_the_windows_page_and_the_page_says_why(self):
        article = self.article("best/seo-crawler-for-windows")
        rows = re.findall(r'<tr data-tool="([^"]+)">', article)
        self.assertEqual(rows[0], "Check Engine SEO")
        self.assertEqual(rows[1:], sorted(rows[1:], key=str.casefold))
        self.assertIn("Check Engine is first because we make it", text(article))

    def test_the_line_is_the_same_words_on_every_page(self):
        lines = {text(re.search(rf'<p id="{element}">(.*?)</p>', self.article(path), re.S)[1]).split(" Price: ")[0]
                 for path, _module, element, _platforms in PAGES}
        self.assertEqual(len(lines), 2, lines)  # the Windows page says "Windows and Mac"; the others "Mac and Windows"

    def test_the_screaming_frog_page_keeps_its_dated_rival_price(self):
        rows = re.findall(r'<tr data-tool="Screaming Frog SEO Spider">(.*?)</tr>',
                          self.article("best/screaming-frog-alternatives"), re.S)
        self.assertEqual(len(rows), 1)
        row = text(rows[0])
        self.assertRegex(row, r"\$\d+ a year")
        self.assertRegex(row, r"Read \d{1,2} [A-Z][a-z]+ \d{4}")

    def test_the_ahrefs_page_says_the_buyers_question_and_has_the_price_row(self):
        page = self.built["vs/ahrefs-site-audit-alternative"]
        title = html.unescape(re.search(r"<title>(.*?)</title>", page, re.S)[1])
        h1 = text(re.search(r"<h1[^>]*>(.*?)</h1>", page, re.S)[1])
        desc = html.unescape(re.search(r'<meta name="description" content="(.*?)"', page, re.S)[1])
        self.assertTrue(title.startswith(QUESTION), title)
        self.assertEqual(h1, QUESTION)
        self.assertTrue(desc.startswith(QUESTION), desc)
        row = text(re.search(r'<ul id="price-row">(.*?)</ul>', page, re.S)[1])
        lite = ahrefs_first_screen.PLANS_READ[0][1]
        self.assertIn(f"Ahrefs Lite: ${lite:.2f} a month", row)
        self.assertIn(f"read {ahrefs_first_screen.READ}", row)
        self.assertIn("Check Engine SEO: one payment, no subscription. " + text(render.price_sentence()), row)

    def test_one_payment_is_less_than_one_month_of_ahrefs_lite(self):
        # The page says so in words; this keeps it true if either price moves.
        lite = ahrefs_first_screen.PLANS_READ[0][1]
        self.assertLess(float(render.LATER_PRICE), lite)
        for figure in PRICE_FIGURE.findall(text(render.price_sentence())):
            self.assertLess(float(figure), lite)
        self.assertIn("less than one month", self.article("vs/ahrefs-site-audit-alternative"))

    def test_the_ahrefs_page_says_who_makes_the_app_in_the_first_screen(self):
        article = self.article("vs/ahrefs-site-audit-alternative")
        self.assertLess(article.index("We make Check Engine SEO."), article.index("<h2"))

    def test_search_snippet_text_is_in_range_and_makes_no_data_claim(self):
        page = self.built["vs/ahrefs-site-audit-alternative"]
        title = html.unescape(re.search(r"<title>(.*?)</title>", page, re.S)[1])
        desc = html.unescape(re.search(r'<meta name="description" content="(.*?)"', page, re.S)[1])
        self.assertLessEqual(len(title), 60)
        self.assertTrue(80 <= len(desc) <= 160, len(desc))
        for part in (title, desc):
            self.assertFalse(DATA_CLAIM.search(part), part)
            self.assertNotRegex(part, DASHES)

    def test_no_dashes_in_the_new_text(self):
        for path, _module, element, _platforms in PAGES:
            line = text(re.search(rf'<p id="{element}">(.*?)</p>', self.article(path), re.S)[1])
            self.assertNotRegex(line, DASHES, path)
        row = text(re.search(r'<ul id="price-row">(.*?)</ul>', self.built["vs/ahrefs-site-audit-alternative"], re.S)[1])
        self.assertNotRegex(row, DASHES)
        self.assertFalse(DATA_CLAIM.search(row), row)


if __name__ == "__main__":
    unittest.main()
