#!/usr/bin/env python3
"""Check shipped discount wording and the homepage download buttons."""

from html import unescape
from pathlib import Path
import re
import unittest

from verify_structured_data_matches_page import visible


ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
OLD_WORDING = re.compile(
    r"\bonce\s+with\s+code\b|\$\s*\d[\d,]*(?:\.\d+)?\s+with\s+(?:code\s+)?(?:HOLIDAY|NEWYEAR(?:27)?)\b"
    r"|[\"'](?:[^\"'\r\n]*: )?\$[\"']\s*\+[^;\n]*\+\s*[\"']\s*with\s+code\b",
    re.I,
)
COPY_FILES = {".html", ".js", ".json", ".mjs", ".py", ".txt", ".xml"}
HOME_BUTTONS = {
    "home-try-free": "Apple silicon",
    "home-try-free-intel": "Intel Mac",
    "home-hero-win": "Download for Windows",
}


class FiftyOffWordingTests(unittest.TestCase):
    def test_no_old_sale_wording_in_shipped_copy_or_generators(self):
        for directory in (SITE, ROOT / "scripts", ROOT / "data", ROOT / "workers"):
            for path in sorted(directory.rglob("*")):
                if (path.suffix not in COPY_FILES or path.name.startswith(".") or ".env" in path.name
                        or "node_modules" in path.parts or path.is_symlink() or not path.is_file()):
                    continue
                if directory != SITE and path.name.startswith("test_"):
                    continue
                with self.subTest(path=path.relative_to(ROOT)):
                    raw = path.read_text(encoding="utf-8")
                    copies = [unescape(raw)]
                    if path.suffix == ".html":
                        copies.append(visible(raw))
                    for copy in copies:
                        match = OLD_WORDING.search(copy)
                        self.assertIsNone(match, match[0] if match else "")

    def test_old_wording_controls(self):
        for old in ("$19.50 with code HOLIDAY", "$28.47 with code NEWYEAR27", "once with code",
                    "sale.name + ': $' + (total / 100).toFixed(2) + ' with code '"):
            self.assertRegex(old, OLD_WORDING)
        self.assertRegex(visible("<p><strong>$19.50</strong> with code <b>HOLIDAY</b></p>"), OLD_WORDING)
        self.assertNotRegex("50% off Check Engine SEO with code HOLIDAY at checkout, so it costs $19.50",
                            OLD_WORDING)

    def test_home_hero_download_labels(self):
        raw = (SITE / "index.html").read_text(encoding="utf-8")
        self.assertNotIn("product-hunt-welcome", raw)  # the greeting was removed on 2026-12-16 (CEO)
        hero = re.search(r'<section class="wrap hero"[^>]*>.*?</section>', raw, re.S)
        self.assertIsNotNone(hero)
        labels = {button: visible(words) for button, words in re.findall(
            r'<a\b[^>]*data-ev="Download" data-ev-button="([^"]+)"[^>]*>(.*?)</a>', hero[0], re.S)}
        for button, label in HOME_BUTTONS.items():
            self.assertEqual(labels.get(button, "").strip().lower(), label.lower(), button)


if __name__ == "__main__":
    unittest.main()
