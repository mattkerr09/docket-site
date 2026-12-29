#!/usr/bin/env python3
"""Offline coverage of the shared inner pages, including the generated copies."""
from pathlib import Path
import re
import unittest
from urllib.parse import parse_qs, urlsplit
from xml.etree import ElementTree

import render
from test_buy_links_stay_on_our_domain import Anchors
from test_measured_answers import FAQ_ROW, Visible
from test_new_home_1227 import Page
from verify_offer_matches_clock import THEN
from verify_structured_data_matches_page import blocks

SITE = Path(__file__).resolve().parent.parent / "site"
WRAPPED_TABLE = re.compile(r'<div class="wrap-tbl"[^>]*>\s*<table\b')
PROMO = re.compile(r'\d+% off, only \$[\d.]+ until \w+ \d+')
FOLLOWING = re.compile(r'Then \$\d+(?:\.\d{2})?\.')
BUNDLE = re.compile(r'<span data-checkout-price="bundle"[^>]*>([^<]*)</span>')
ANSWER = re.compile(r'<aside class="[^"]*\banswer-box\b[^"]*"[^>]*>.*?</aside>', re.S)


class InnerDesign(unittest.TestCase):
    def test_sitemap_pages_share_the_home_header_style_and_sale_wording(self):
        locations = ElementTree.parse(SITE / "sitemap.xml").findall(".//{*}loc")
        paths = [urlsplit(loc.text).path for loc in locations]
        self.assertIn("/", paths)
        self.assertIn("/learn/what-is-claudebot/", paths)
        self.assertEqual(len(set(paths)), len(paths))
        home = (SITE / "index.html").read_text(encoding="utf-8")
        header = re.search(r'<header class="wrap masthead">.*?</header>', home, re.S)[0]
        for route in paths:
            with self.subTest(route=route):
                raw = (SITE / route.lstrip("/") / "index.html").read_text(encoding="utf-8")
                page = Page(raw)
                styles = [a["href"] for a in page.attrs("link") if a.get("rel") == "stylesheet"]
                expected = ["/css/check-engine-home.css"]
                if route != "/":
                    expected.append("/css/check-engine-inner.css")
                self.assertEqual(styles, expected)
                for style in styles:
                    self.assertTrue((SITE / style.lstrip("/")).is_file())
                self.assertEqual(len(page.attrs("header")), 1)
                self.assertEqual(raw.count(header), 1)
                self.assertEqual(len(page.attrs("footer")), 1)
                self.assertNotIn('class="number"', raw)

                # Check each occurrence in order, including unmarked prose. A
                # missing next price and a duplicate elsewhere must not cancel.
                # The three-app bundle has its own discount and list price.
                bundles = [render.OFFER["labels"]["bundle"]] if route in ("/pricing/", "/download/") else []
                self.assertEqual(BUNDLE.findall(raw), bundles)
                words = Visible(BUNDLE.sub("", raw)).text()
                promos = list(PROMO.finditer(words))
                later = render.OFFER["then"]
                self.assertEqual(FOLLOWING.findall(words), [later] * len(promos))
                for promo in promos:
                    self.assertEqual(promo[0], render.OFFER["text"])
                    self.assertTrue(later and words.startswith(". " + later, promo.end()),
                                    words[promo.start():promo.end() + 40])
                if later:
                    if route in ("/", "/pricing/", "/download/"):
                        self.assertTrue(promos)
                    labels = [attrs for _, attrs in page.tags
                              if attrs.get("data-checkout-price") == "checkengine" or "data-offer-copy" in attrs]
                    self.assertEqual(len(promos), len(labels))
                    self.assertEqual(sum("data-sale-then" in attrs and "hidden" not in attrs
                                         for _, attrs in page.tags), len(promos))
                for box in ANSWER.findall(raw):
                    [button] = re.findall(r'<a [^>]*data-ev="Buy"[^>]*>(.*?)</a>', box, re.S)
                    self.assertEqual(button, "Buy Check Engine")
                    [line] = re.findall(r'<p>(.*?)</p>', box, re.S)
                    price = " ".join(filter(None, (render.price_sentence(), later)))
                    self.assertEqual(Visible(line).text(), f"{price} 30-day refund.")
                    self.assertEqual(Visible(box).text().count(render.PRICE_COMPACT), 1)

    def test_home_comparison_links_stay_outside_the_disclosure(self):
        home = (SITE / "index.html").read_text(encoding="utf-8")
        [row] = re.findall(r'</details>\s*<p class="small comparison-links">(.*?)</p>', home, re.S)
        self.assertTrue(Visible(row).text().startswith("Compare Check Engine with "))
        self.assertEqual(re.findall(r'<a href="([^"]+)">([^<]+)</a>', row), [
            ("/vs/screaming-frog-alternative/", "Screaming Frog"),
            ("/vs/sitebulb-alternative/", "Sitebulb"),
            ("/vs/semrush-site-audit-alternative/", "Semrush"),
            ("/vs/ahrefs-site-audit-alternative/", "Ahrefs"),
            ("/best/screaming-frog-alternatives/", "List of alternatives"),
        ])

    def test_each_inner_page_uses_the_shared_design(self):
        for path in SITE.rglob("*.html"):
            if path == SITE / "index.html":
                continue
            raw = path.read_text(encoding="utf-8")
            if raw.startswith("google-site-verification:"):
                continue
            with self.subTest(page=path.relative_to(SITE)):
                self.assertIn('<html lang="en" class="check-engine-page">', raw)
                self.assertEqual(raw.count('href="/css/check-engine-home.css"'), 1)
                if 'http-equiv="refresh"' in raw.partition("</head>")[0]:
                    # The single-link fallback must not delay the forward.
                    self.assertLess(raw.index('http-equiv="refresh"'), raw.index('rel="stylesheet"'))
                    self.assertIn('<body class="wrap redirect">', raw)
                    self.assertNotIn('rel="preload"', raw)
                    continue
                self.assertIn(render.INNER_STYLE, raw)
                self.assertEqual(raw.count('rel="preload"'), 1)
                self.assertEqual(raw.count('<a class="skip" href="#main">'), 1)
                self.assertEqual(raw.count('<main id="main">'), 1)
                self.assertEqual(raw.count('<header class="wrap masthead">'), 1)
                self.assertEqual(raw.count('<footer><div class="foot"><div class="wrap">'), 1)
                self.assertEqual(raw.count(render.SHIELD), 2)
                self.assertEqual(len(WRAPPED_TABLE.findall(raw)), len(re.findall(r'<table\b', raw)))
                self.assertIn('class="brand" href="/"', raw)

    def test_every_faq_answer_still_matches_the_schema(self):
        for path in SITE.rglob("*.html"):
            if path == SITE / "index.html":
                continue
            raw = path.read_text(encoding="utf-8")
            with self.subTest(page=path.relative_to(SITE)):
                # The next price stands on the page only, in its own marked element, never in the data for Google.
                rows = FAQ_ROW.findall(THEN.sub("", raw))
                self.assertEqual(len(rows), raw.count('class="faq-item"'))
                actual = [(Visible(q).text(), Visible(a).text()) for q, a in rows]
                expected = [(Visible(q["name"]).text(), Visible(q["acceptedAnswer"]["text"]).text())
                            for obj in blocks(raw) if obj.get("@type") == "FAQPage"
                            for q in obj["mainEntity"]]
                self.assertEqual(actual, expected)

    def test_sales_actions_keep_order_and_destinations(self):
        for route, events in (
            ("pricing", [("Buy", "pricing-page"), ("Download", "pricing-page-try-free"),
                         ("Download", "pricing-page-win"), ("Download", "pricing-page-mac")]),
            ("download", [("Download", "download-top-free"), ("Download", "download-top-free-win"),
                          ("Buy", "download-steps")]),
        ):
            raw = (SITE / route / "index.html").read_text(encoding="utf-8")
            intro = raw.split('<article><div class="wrap guide">')[1].split('\n<div class="wrap">')[0]
            self.assertEqual(intro.count('class="checkout-cta"'), 1)
            self.assertEqual(intro.count('data-checkout-time'), 1)
            self.assertEqual(intro.count('data-checkout-price="checkengine"'), 1)
            self.assertIn(render.CHECKOUT_CTA_STYLE, raw)
            actions = [a for a, _ in Anchors(intro).anchors if a.get("data-ev") in ("Buy", "Download")]
            self.assertEqual([(a["data-ev"], a["data-ev-button"]) for a in actions], events)
            for a in actions:
                src = a["data-ev-button"]
                if a["data-ev"] == "Buy":
                    self.assertEqual(a["href"], f"/buy/?src={src}")
                else:
                    url = urlsplit(a["href"])
                    self.assertEqual((url.scheme, url.netloc, url.path, url.fragment), ("", "", "/dl/", ""))
                    installer = render.WIN_SETUP if src.endswith("-win") else render.DMG
                    self.assertEqual(parse_qs(url.query), {"src": [src], "to": [installer]})

    def test_mobile_rules_and_no_script_fallback(self):
        shared = (SITE / "css/check-engine-home.css").read_text()
        inner = (SITE / "css/check-engine-inner.css").read_text()
        self.assertRegex(shared, r'\.btn-ghost\) \{\s*min-height:48px;')
        self.assertIn('button, main summary, [role="button"] { min-height:44px }', inner)
        self.assertRegex(inner, r'\.wrap-tbl \{[^}]*max-width:100%;[^}]*overflow-x:auto')
        self.assertIn('.guide-copy :is(.crumb,h1,.free-dl) { order:-2 }', inner)
        self.assertIn('.guide > .buy-block,.guide > #buy { order:-1 }', inner)
        self.assertNotRegex(shared + inner, r'counter\(part|\.number\b|#(?:fffefa|f4f4ed)')
        self.assertIn('content:counter(step,decimal-leading-zero)', inner)
        # The shared [hidden] rule also uses !important.
        forwarder = (SITE / "dl/index.html").read_text()
        self.assertIn('<noscript><style>#dl-mac,#dl-windows,#dl-extension{display:block!important}'
                      '</style></noscript>', forwarder)


if __name__ == "__main__":
    unittest.main()
