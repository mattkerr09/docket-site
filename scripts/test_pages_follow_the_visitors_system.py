#!/usr/bin/env python3
"""Check the installer routes on guides, host pages, and tool results."""
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch
from urllib.parse import parse_qs, urlsplit

import render

sys.path.append(str(Path(__file__).resolve().parent / "articles"))
import ai_bot_host_pages
import cloudflare_gptbot
import learn
import rendering
import tool_ai_crawlers
from test_real_questions_2026_11_11 import Document, article, normal, text


def host_page():
    data = ai_bot_host_pages.load_data()
    page = next(page for page in data["pages"] if page["slug"] == "vercel")
    return ai_bot_host_pages.build_page(page, data)


PAGES = (
    (learn.seo_audit, ("learn-seo-audit", "learn-seo-audit-box", "learn-seo-audit"),
     "learn-seo-audit-box-intel"),
    (cloudflare_gptbot.cloudflare_gptbot, ("learn-does-cloudflare-block-gptbot",), None),
    (host_page, ("host-vercel",), None),
    (rendering.javascript_rendering, ("learn-javascript-rendering",), None),
    (tool_ai_crawlers.checker, ("tools-checker-result-try-free",), "tools-checker-result-try-free-intel"),
)


def installers(node):
    for link in node.all("a"):
        url = urlsplit(link.attrs.get("href", ""))
        if url.path == "/dl/":
            yield link, parse_qs(url.query).get("src", [""])[0]


class PageDownloadTests(unittest.TestCase):
    def assert_download(self, link, src, target):
        url = urlsplit(link.attrs["href"])
        self.assertEqual((url.scheme, url.netloc, url.path), ("", "", "/dl/"))
        self.assertEqual(parse_qs(url.query), {"src": [src], "to": [target]})

    def check_pages(self, *, windows):
        with tempfile.TemporaryDirectory(prefix="test-page-downloads-") as tmp, \
                patch.object(render, "SITE", Path(tmp)), patch.object(render, "WINDOWS", windows):
            for build, sources, intel_src in PAGES:
                with self.subTest(builder=build.__name__, windows=windows):
                    raw = build().read_text(encoding="utf-8")
                    body = article(Document(raw))
                    links = list(installers(body))
                    mac_links = [(link, src) for link, src in links if src in sources]
                    self.assertEqual(tuple(src for _, src in mac_links), sources)
                    for mac, src in mac_links:
                        self.assert_download(mac, src, render.DMG)
                        siblings = list(installers(mac.parent))
                        self.assertEqual(len(siblings), 2 if windows else 1)
                        self.assertEqual("dl-mac" in mac.attrs.get("class", "").split(), windows)
                        if windows:
                            win_links = [link for link, _ in siblings
                                         if "dl-win" in link.attrs.get("class", "").split()]
                            self.assertEqual(len(win_links), 1)
                            self.assertEqual(sum("dl-mac" in link.attrs.get("class", "").split()
                                                 for link, _ in siblings), 1)
                            win = win_links[0]
                            self.assert_download(win, src + "-win", render.WIN_SETUP)
                            self.assertEqual(win.attrs.get("data-ev"), "Download")
                            self.assertEqual(win.attrs.get("data-ev-button"), src + "-win")
                            mac_label = normal(text(mac))
                            win_label = normal(text(win, {"noscript"}))
                            self.assertEqual(win_label, mac_label.replace(" for Mac", " for Windows"))
                    if intel_src:
                        intel = [link for link, src in links if src == intel_src]
                        self.assertEqual(len(intel), 1)
                        self.assert_download(intel[0], intel_src, render.INTEL_DMG)
                        self.assertIn("dl-mac", intel[0].parent.attrs.get("class", "").split())
                    if windows:
                        self.assertIn(render.WIN_HEAD_JS, raw)
                    else:
                        self.assertTrue(all("dl-win" not in link.attrs.get("class", "").split()
                                            for link, _ in links))

    def test_downloads_follow_the_visitors_system(self):
        self.check_pages(windows=True)

    def test_no_windows_download_without_an_installer(self):
        self.check_pages(windows=False)


if __name__ == "__main__":
    unittest.main(verbosity=2)
