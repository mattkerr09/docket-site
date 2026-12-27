#!/usr/bin/env python3
"""Check the actual finding, recording and PDF that replace the old metrics row."""
from datetime import datetime
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from articles import home
from offer_clock import snapshot
from test_new_home_1227 import DURING, END, HTML, OFFER, TIME, Page, visible


class HomeProofTests(unittest.TestCase):
    def test_worked_phone_finding_and_pdf_link(self):
        ticket = re.search(r'<figure class="ticket">.*?</figure>', HTML, re.S)[0]
        self.assertIn("top problem our company site from the free app", visible(ticket))
        page = Page(ticket)
        [image] = page.attrs("img")
        self.assertIn("High priority", image["alt"])
        self.assertIn("tappable tel: link", image["alt"])
        self.assertEqual(image["src"], "/assets/home-result-fix.webp")
        [phone] = page.attrs("source")
        self.assertEqual(phone["srcset"], "/assets/home-result-phone.webp")
        [sample] = page.attrs("a")
        self.assertEqual(sample["href"], "/assets/docket-sample-report.pdf")
        self.assertEqual(sample["data-ev-button"], "home-hero")

    def test_proof_is_visible_before_and_after_sale(self):
        for moment, text in ((TIME, DURING), (END, "$39 once.")):
            with self.subTest(moment=moment), tempfile.TemporaryDirectory() as tmp:
                offer = snapshot(datetime.fromisoformat(moment))
                with patch.object(home.site, "SITE", Path(tmp)), patch.object(home.site, "OFFER", offer):
                    raw = home.build().read_text(encoding="utf-8")
                [hero, _, _] = OFFER.findall(raw)
                self.assertIn(f'data-checkout-price="checkengine">{text}<', hero)
                self.assertEqual(raw.count('id="hero-recording"'), 1)
                self.assertRegex(raw, r'id="hero-recording">\s*<video\b')
                self.assertIn("the app found no phone number anywhere on it", visible(raw))
                self.assertIn(f'{home.N_CHECKS} checks', visible(raw))


if __name__ == "__main__":
    unittest.main()
