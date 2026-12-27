#!/usr/bin/env python3
"""Check the redesigned home's first screen, navigation and purchase copy."""
import re
import unittest

from test_new_home_1227 import HTML, SITE, Page, visible


class HomeLevers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        hero = re.search(r'<section class="wrap hero" .*?</section>', HTML, re.S)
        if hero is None:
            raise AssertionError("The first screen is missing")
        cls.hero = hero[0]

    def test_first_screen_names_the_product_platforms_and_price(self):
        self.assertIn("free seo audit of your whole site on mac or windows", visible(self.hero))
        self.assertIn("one payment covers every fix on all your sites", visible(self.hero))
        self.assertNotIn("product hunt", visible(self.hero))
        self.assertNotIn("product-hunt-welcome", HTML)
        self.assertRegex(self.hero, r'data-checkout-price="checkengine">[^<]*\$\d')
        self.assertLess(self.hero.index('id="home-check"'), self.hero.index('data-ev-button="home-hero"'))
        self.assertLess(self.hero.index('data-ev-button="home-try-free"'),
                        self.hero.index('data-ev-button="home-hero"'))

    def test_payment_and_refund_are_stated_at_the_buy_and_faq_sections(self):
        price = HTML.split('id="client-reports"', 1)[1].split("</section>", 1)[0]
        self.assertRegex(visible(price), r"your key arrives with your email receipt, usually in about a minute")
        faq = HTML.split('id="faq"', 1)[1].split("</section>", 1)[0]
        self.assertIn("within 30 days for a full refund. no conditions or questions", visible(faq))
        self.assertIn('href="/legal/refunds/"', faq)

    def test_owner_offer_and_its_conditions_are_unchanged(self):
        line = re.search(r'<p class="small owner-note">(.*?)</p>', HTML, re.S)
        self.assertIsNotNone(line)
        self.assertEqual(visible(line[1]), "already own one of our apps? 25% off your second: its thank-you page "
                         "shows your code, good for 60 days. during a sale you pay whichever price is lower.")
        self.assertNotRegex(line[1], r"<(s|del|strike)\b|line-through|\$")

    def test_ai_checker_and_client_report_are_reachable(self):
        ai = HTML.split('id="ai-check"', 1)[1].split("</section>", 1)[0]
        self.assertIn('href="/tools/ai-crawler-checker/"', ai)
        client = HTML.split('id="client-reports"', 1)[1].split("</section>", 1)[0]
        self.assertIn('href="/assets/docket-sample-report.pdf"', client)
        self.assertIn("what you can send a client", visible(client))

    def test_home_menu_has_pricing_and_the_existing_buy_destination(self):
        nav = re.search(r'<nav aria-label="Main">.*?</nav>', HTML, re.S)[0]
        self.assertEqual([a["href"] for a in Page(nav).attrs("a")],
                         ["/tools/", "/learn/", "/pricing/", "/download/#buy", "/help/"])
        self.assertEqual(Page(nav).attrs("a")[3]["data-ev-button"], "nav")
        foot = re.search(r'<footer class="foot">.*?</footer>', HTML, re.S)[0]
        for href in ("/index/", "/best/", "/how-to/"):
            self.assertIn(f'href="{href}"', foot)

    def test_subpage_nav_is_unchanged(self):
        for name in ("download/index.html", "vs/index.html"):
            raw = (SITE / name).read_text(encoding="utf-8")
            nav = re.search(r"<nav>.*?</nav>", raw, re.S)[0]
            row = re.search(r'<div class="nav-links">(.*?)</div>', nav, re.S)[1]
            self.assertEqual(re.findall(r'href="([^"]+)"', row),
                             ["/tools/", "/learn/", "/vs/", "/for/", "/about/"], name)
            self.assertEqual(len(re.findall(r'<a class="btn"', nav)), 1, name)
            foot = re.search(r"<footer>.*?</footer>", raw, re.S)[0]
            for href in ("/index/", "/best/", "/how-to/"):
                self.assertNotIn(f'href="{href}"', row, name)
                self.assertIn(f'href="{href}"', foot, name)


if __name__ == "__main__":
    unittest.main()
