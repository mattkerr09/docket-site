#!/usr/bin/env python3
"""The home page's conversion levers of 16 December 2026 (CEO): the first sentence, the line under Buy,
the five-link menu, the owner line and the two job buttons. Reads the built site."""
from __future__ import annotations

import html
import re
import unittest
from pathlib import Path

from render import OFFER

SITE = Path(__file__).resolve().parent.parent / "site"


def text(raw: str) -> str:
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", raw)).split())


class HomeLevers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = (SITE / "index.html").read_text(encoding="utf-8")
        cls.hero = re.search(r'<section class="hero-sec">(.*?)</section>', cls.page, re.S)[1]

    def test_first_sentence_names_what_it_is_and_the_price_model(self):
        eyebrow = re.search(r'<span class="eyebrow">(.*?)</span></span></span>', self.hero, re.S)[1]
        self.assertRegex(text(eyebrow), r"^SEO audit app for Mac and Windows ?: \d+ checks, free to try, pay once$")
        # It is the first visible text of the hero.
        self.assertLess(self.hero.index('class="eyebrow"'), self.hero.index('class="hero-h1"'))

    def test_the_greeting_is_gone_and_the_sale_price_is_on_the_first_screen(self):
        self.assertNotIn("Product Hunt", text(self.hero))
        self.assertNotIn("product-hunt", self.page)
        card = re.search(r'<div class="buy-block price-card" data-kc-cta>(.*?)<p class="buy-after">', self.hero, re.S)
        self.assertIsNotNone(card)
        self.assertIn(OFFER["text"], text(card[1]))

    def test_line_under_buy_names_the_key_email_and_the_refund_terms(self):
        line = re.search(r'<p class="buy-after">(.*?)</p>', self.hero, re.S)
        self.assertIsNotNone(line)
        words = text(line[1])
        self.assertIn("After you pay, your key arrives by email in about a minute.", words)
        self.assertIn("30 days, no conditions, no questions asked", words)
        self.assertIn('href="/legal/refunds/"', line[1])
        # Directly after the Buy button's block; the free download comes first (21 December 2026).
        self.assertLess(self.hero.index('class="checkout-cta"'), self.hero.index('class="buy-after"'))
        self.assertLess(self.hero.index('class="hero-cta"'), self.hero.index('class="checkout-cta"'))

    def test_owner_line_is_plain_and_never_crossed_out(self):
        line = re.search(r'<p class="hero-note owner-note">(.*?)</p>', self.hero, re.S)
        self.assertIsNotNone(line)
        words = text(line[1])
        self.assertTrue(words.startswith("Already own one of our apps? 25% off your second"))
        self.assertIn("good for 60 days", words)
        self.assertIn("During a sale you pay whichever price is lower.", words)
        self.assertNotRegex(line[1], r"<(s|del|strike)\b|line-through")
        self.assertNotIn("$", words)

    def test_two_job_buttons_point_at_real_sections(self):
        jobs = re.search(r'<p class="hero-jobs"[^>]*>(.*?)</p>', self.hero, re.S)
        self.assertIsNotNone(jobs)
        links = re.findall(r'<a\b[^>]*href="([^"]*)"[^>]*>(.*?)</a>', jobs[1], re.S)
        self.assertEqual([(href, text(label)) for href, label in links],
                         [("#ai-check", "My own site"), ("#client-reports", "A client's site")])
        for href, _ in links:
            self.assertEqual(len(re.findall(rf'<section\b[^>]*id="{href[1:]}"', self.page)), 1, href)
        self.assertIn("Client-ready PDF", re.search(r'<section\b[^>]*id="client-reports".*?</section>',
                                                    self.page, re.S)[0])

    def test_menu_is_five_links_and_one_button_and_the_rest_moved_to_the_footer(self):
        for name in ("index.html", "download/index.html", "vs/index.html"):
            raw = (SITE / name).read_text(encoding="utf-8")
            nav = re.search(r"<nav>.*?</nav>", raw, re.S)[0]
            row = re.search(r'<div class="nav-links">(.*?)</div>', nav, re.S)[1]
            self.assertEqual(re.findall(r'href="([^"]+)"', row),
                             ["/tools/", "/learn/", "/vs/", "/for/", "/about/"], name)
            self.assertEqual(len(re.findall(r'<a class="btn"', nav)), 1, name)
            foot = re.search(r"<footer>.*?</footer>", raw, re.S)[0]
            for href in ("/index/", "/best/", "/how-to/"):
                self.assertNotIn(f'href="{href}"', row, name)
                self.assertIn(f'href="{href}"', foot, f"{name}: {href} must stay linked from the footer")


if __name__ == "__main__":
    unittest.main()
