#!/usr/bin/env python3
"""Check the proof, platform trust and free-to-Pro claims on the new homepage."""
import re
import unittest

from articles import home
from test_new_home_1227 import HTML, Page, visible


class HomeTrustFreeRecordingsTests(unittest.TestCase):
    def test_free_version_runs_full_audit_and_has_no_key_or_time_limit(self):
        block = HTML.split('aria-labelledby="free"', 1)[1].split("</section>", 1)[0]
        words = visible(block)
        self.assertIn("the same full audit in the free app as in pro", words)
        self.assertIn(home.FREE_STRONG.lower(), words)
        self.assertIn(home.FREE_RESULT.lower(), words)
        self.assertIn("the report you’re reading opens in full".replace("’", "'"), words)
        self.assertIn(home.PRO_RESULT.lower(), words)

    def test_platform_signing_and_refund_copy_are_next_to_related_actions(self):
        systems = HTML.split('id="downloads"', 1)[1].split("</section>", 1)[0]
        self.assertIn("apple has notarized the app", visible(systems))
        self.assertIn("signed by kerr & company llc", visible(systems))
        [store] = [a for a in Page(systems).attrs("a") if a.get("data-ev-button") == "home-msstore"]
        self.assertEqual(store["href"],
                         "https://apps.microsoft.com/detail/xpdf21r6w95n99?cid=docketseo-home")
        faq = HTML.split('id="faq"', 1)[1].split("</section>", 1)[0]
        self.assertIn(f"within {home.site.REFUND_DAYS} days for a full refund", visible(faq))
        self.assertIn('href="/legal/refunds/"', faq)

    def test_one_recording_names_the_site_and_real_capture_date(self):
        [video] = Page(HTML).attrs("video")
        self.assertIn(f"auditing {home.DEMO_SITE}", video["aria-label"])
        caption = re.search(r'<figcaption[^>]*id="recording-note">(.*?)</figcaption>', HTML, re.S)[1]
        self.assertIn(f"We ran Check Engine on {home.DEMO_SITE} on {home.DEMO_DATE}.", caption)
        self.assertIn("We sped up the crawl.", caption)
        self.assertNotIn(str(home.DEMO["score"]) + "/100", caption)
        self.assertIn("preload", video)
        self.assertEqual(video["preload"], "none")

    def test_privacy_and_pdf_scope_are_plain(self):
        words = visible(HTML)
        self.assertIn("the report stays on your computer", words)
        self.assertIn("anonymous usage counts without site addresses or findings", words)
        self.assertIn("you can turn those checks off and measure speed locally", words)
        self.assertIn('href="/legal/privacy/"', HTML)
        self.assertIn("what the audit covered and what it couldn't measure", words)


if __name__ == "__main__":
    unittest.main()
