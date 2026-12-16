#!/usr/bin/env python3
"""Check installer links on article endings and hub next steps."""
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import render
from test_buy_links_stay_on_our_domain import Anchors


def downloads(raw):
    return [attrs for attrs, _ in Anchors(raw).anchors if attrs.get("data-ev") == "Download"]


class GuideStripTests(unittest.TestCase):
    def render_page(self, cat, slug, body):
        return render.render(cat=cat, slug=slug, title="A title", desc="An answer",
                             h1="A title", crumb="Home", body=body,
                             published="2026-11-30", browser_only=True).read_text(encoding="utf-8")

    def assert_download(self, attrs, src, target):
        url = urlsplit(attrs["href"])
        self.assertEqual((url.scheme, url.netloc, url.path), ("", "", "/dl/"))
        self.assertEqual(parse_qs(url.query), {"src": [src], "to": [target]})
        self.assertEqual(attrs["data-ev-button"], src)

    def assert_system_links(self, raw, mac_src, win_src):
        links = downloads(raw)
        for cls, src, target in (("dl-mac", mac_src, render.DMG), ("dl-win", win_src, render.WIN_SETUP)):
            matching = [attrs for attrs in links if cls in attrs.get("class", "").split()]
            self.assertEqual(len(matching), 1, cls)
            self.assert_download(matching[0], src, target)

    def assert_intel_link(self, raw, src):
        links = downloads(raw)
        self.assertEqual(len(links), 1)
        self.assert_download(links[0], src, render.INTEL_DMG)

    def test_guide_comparison_and_for_strips(self):
        with tempfile.TemporaryDirectory(prefix="test-guide-strip-") as tmp, patch.object(render, "SITE", Path(tmp)):
            for cat in ("how-to", "vs", "for"):
                with self.subTest(cat=cat):
                    page = self.render_page(cat, "sample", "<p>A useful answer.</p>")
                    strips = re.findall(r'<aside class="buy-strip">(.*?)</aside>', page, re.S)
                    self.assertEqual(len(strips), 1)
                    src = f"{cat}-sample-try-free"
                    self.assert_system_links(strips[0], src, src + "-win")
                    intel = re.search(r'<span class="dl-mac">(.*?)</span>', strips[0], re.S)
                    self.assertIsNotNone(intel)
                    self.assert_intel_link(intel[1], src + "-intel")
                    self.assertIn('<span class="dl-win"><span class="dl-mac"> &middot; </span>'
                                  '<a rel="nofollow" class="dl-win"', strips[0])
                    self.assertIn(render.WIN_HEAD_JS, page)
                    head = page.split("</head>", 1)[0]
                    self.assertIn('<noscript><style>.buy-strip .dl-win{display:inline}</style></noscript>', head)

    def test_hub_next_step(self):
        with tempfile.TemporaryDirectory(prefix="test-guide-strip-") as tmp, patch.object(render, "SITE", Path(tmp)):
            page = self.render_page("how-to", "", render.next_step_block("hub-how-to"))
        step = re.search(r'<div class="callout compact" id="try">.*?</p>\s*</div>\s*'
                         r'<p class="intel-dl dl-mac">.*?</p>\s*</div>', page, re.S)
        self.assertIsNotNone(step)
        self.assert_system_links(step[0], "hub-how-to-try-free", "hub-how-to-win")
        intel = re.search(r'<p class="intel-dl dl-mac">(.*?)</p>', step[0], re.S)
        self.assert_intel_link(intel[1], "hub-how-to-try-free-intel")

    def test_strip_without_windows(self):
        with patch.object(render, "WINDOWS", False):
            links = downloads(render.buy_strip("test"))
        self.assertEqual([attrs["data-ev-button"] for attrs in links], ["test-try-free", "test-try-free-intel"])
        self.assertTrue(all("dl-win" not in attrs.get("class", "").split() for attrs in links))


if __name__ == "__main__":
    unittest.main(verbosity=2)
