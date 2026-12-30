"""Regression cases for cached prices, bundle wording and page parity, using both Git baselines."""
import hashlib
from pathlib import Path
import re
import subprocess
import unittest
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import urlsplit
from xml.etree import ElementTree

from offer_clock import snapshot
from test_noindex_list_2026_12 import BASE, Page, SITE


def paths(data):
    return {urlsplit(loc.text).path for loc in ElementTree.fromstring(data).iterfind(".//{*}loc")}


class CheckoutPriceParity(unittest.TestCase):
    def test_history(self):
        current = paths((SITE / "sitemap.xml").read_bytes())
        for rev in ("7314eb262d", "03dd5a5fc2"):
            old = paths(subprocess.check_output(["git", "show", rev + ":site/sitemap.xml"]))
            old.discard("/learn/what-docket-got-wrong/")   # redirects to /learn/audit-tool-accuracy/ since 22 December 2026
            self.assertFalse(old - current, (rev, sorted(old - current)))
            files = subprocess.check_output(["git", "ls-tree", "-r", "--name-only", rev, "site"],
                                            text=True).splitlines()
            self.assertFalse([p for p in files if p.endswith(".html") and not Path(p).is_file()])
        for path in current:
            raw = (SITE / path.lstrip("/") / "index.html").read_text()
            page = Page(raw)
            self.assertEqual(page.canonicals, [BASE + path])
            self.assertFalse(page.robots, path)
            self.assertNotRegex(raw, r'(?i)<meta[^>]*http-equiv="refresh"')
            self.assertIn('<main id="main">', raw)

    def test_sitemap_grows_past_both_builds(self):
        import build
        count = len(list(SITE.rglob("*.html"))) + 100
        with TemporaryDirectory() as scratch:
            site = Path(scratch)
            pages = []
            for index in range(count):
                page = site / str(index) / "index.html"
                page.parent.mkdir()
                page.write_text(f"<article>Example {index}</article>")
                pages.append(page)
            with patch.object(build, "SITE", site), patch.object(build, "LASTMOD", site / "dates.json"):
                build.write_sitemap(pages)
            self.assertEqual(paths((site / "sitemap.xml").read_bytes()),
                             {f"/{i}/" for i in range(count)})

    def test_bundle(self):
        standard, holiday, january = snapshot()["variants"]
        self.assertEqual(standard["bundle"], "for $69 once")
        self.assertEqual(holiday["bundle"], "only $34.99 until December 24. Then $69")
        self.assertEqual(january["bundle"], "only $34.99 until January 31. Then $69")

    def test_version(self):
        stamp = hashlib.sha256((SITE / "checkout-offers.js").read_bytes()).hexdigest()[:16]
        self.assertIn(f'src="/checkout-offers.js?v={stamp}"', (SITE / "index.html").read_text())

    def test_stream(self):
        for file in SITE.rglob("*.html"):
            raw = file.read_text()
            first = re.search(r'<a [^>]*data-ev="Buy"(?! data-ev-button="nav")', raw)
            if first:
                prefix = raw[:first.start()]
                self.assertIn('window.addEventListener("click", activate, true)', prefix, file)
                self.assertIn('mountCheckoutOffers(window,', prefix, file)

    def test_fallback(self):
        raw = (SITE / "buy/index.html").read_text()
        for tag in ('id="buy-go"', '<noscript><p>JavaScript is off.'):
            link = raw.split(tag, 1)[1].split("</a>", 1)[0]
            self.assertNotIn("$", link)   # apps and pages say different sale prices
            self.assertIn("Continue to checkout", link)


if __name__ == "__main__":
    unittest.main()
