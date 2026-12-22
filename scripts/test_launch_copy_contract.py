#!/usr/bin/env python3
"""Check the launch copy on the built site after the sale has ended."""
from __future__ import annotations

import ast
import html
import io
import json
from pathlib import Path
import re
import sys
import unittest

sys.path.insert(1, str(Path(__file__).resolve().parent / "articles"))

import brand
import render
from articles import home
from test_rename_brand import Page


ROOT = Path(__file__).resolve().parent.parent


def words(raw):
    visible = re.sub(r"<(script|style|template|noscript)\b[^>]*>.*?</\1>", " ", raw, flags=re.S | re.I)
    visible = re.sub(r"<!--.*?-->", " ", visible, flags=re.S)
    visible = html.unescape(re.sub(r"<[^>]+>", " ", visible))
    return " ".join(visible.split())


def element_body(raw, tag, element_id):
    for match in re.finditer(rf"(<{tag}\b[^>]*>)(.*?)</{tag}\s*>", raw, re.S | re.I):
        if Page(match[1]).tags[0][1].get("id") == element_id:
            return match[2]


class LaunchCopyContract(unittest.TestCase):
    site = ROOT / "site"

    def html_pages(self):
        for path in sorted(self.site.rglob("*.html")):
            yield path.relative_to(self.site).as_posix(), path.read_text(encoding="utf-8")

    def test_product_hunt_greeting_is_gone(self):
        # Removed on 2026-12-16 on the CEO's order: the first screen is the same for every visitor.
        for name, raw in self.html_pages():
            self.assertNotIn("product-hunt-welcome", raw, name)
            self.assertNotIn("product-hunt-reveal", raw, name)
            self.assertNotIn("Hello, Product Hunt", raw, name)
        self.assertFalse(hasattr(home, "PRODUCT_HUNT_WELCOME"))

    def test_installer_note(self):
        note = brand.DOWNLOAD_NAME_NOTE
        marker = 'data-ev-button="download-steps"'
        steps = '<ol class="steps"'
        self.assertTrue((self.site / "download/index.html").is_file(), "download/index.html")
        for name, raw in self.html_pages():
            download = name == "download/index.html"
            self.assertEqual(raw.count(note), 1 if download else 0, name)
            if download:
                # The Buy block (data-ev-button="download-steps") sits on the
                # first screen, above the note; the note must still come before the install steps.
                self.assertIn(marker, raw, name)
                self.assertIn(steps, raw, name)
                self.assertLess(raw.index(note), raw.index(steps), name)
            for block in Page(raw).json_ld:
                self.assertNotIn(note, json.dumps(block, ensure_ascii=False), name)

    def test_licence_key_copy(self):
        old = "before it will run an audit"
        for name, raw in self.html_pages():
            self.assertFalse(old in raw or old in words(raw), f"{name} contains {old!r}")

        thanks = words((self.site / "thank-you/index.html").read_text(encoding="utf-8"))
        self.assertIn("needs it to show the full report and fix plan.", thanks, "thank-you/index.html")
        terms = words((self.site / "legal/terms/index.html").read_text(encoding="utf-8"))
        self.assertIn("the license key that shows the full report and fix plan.", terms, "legal/terms/index.html")
        for route in ("download", "help", "faq"):
            name = f"{route}/index.html"
            text = words((self.site / name).read_text(encoding="utf-8"))
            self.assertIn(render.KEY_REPORT_INSTRUCTION, text, name)
            self.assertNotIn("then run your audit", text, name)
            self.assertNotIn("unlock the full audit", text, name)

    def test_favicon(self):
        self.assertEqual((self.site / "favicon.ico").read_bytes()[:4], b"\x00\x00\x01\x00", "favicon.ico")
        self.assertNotIn("favicon.ico", (self.site / "sitemap.xml").read_text(encoding="utf-8"), "sitemap.xml")
        redirects = json.loads((self.site / "_redirect-map.json").read_text(encoding="utf-8"))
        self.assertIn("/favicon.ico", redirects, "_redirect-map.json")

    def test_price_contract(self):
        llms = " ".join((self.site / "llms.txt").read_text(encoding="utf-8").split())
        self.assertIn(f"Price: {render.prices_ahead()}", llms, "llms.txt")
        self.assertIn(render.price_sentence().rstrip("."), llms, "llms.txt")
        self.assertIn("offer.json whether a sale is open", llms, "llms.txt")
        self.assertNotIn("offer.json for the current price", llms, "llms.txt")

        offer = json.loads((self.site / "offer.json").read_text(encoding="utf-8"))
        self.assertIsNone(offer.get("founding"), "offer.json founding")
        # Read the app's price anchor without importing the site builder.
        build = ast.parse((ROOT / "scripts/build.py").read_text(encoding="utf-8"))
        app_price = next(
            node.value for node in build.body if isinstance(node, ast.Assign)
            for target in node.targets if isinstance(target, ast.Name) and target.id == "APP_LIST_PRICE_CENTS"
        )
        self.assertEqual(offer["price_cents"], ast.literal_eval(app_price), "offer.json price_cents")
        if "checkout_price_cents" in offer:
            self.assertEqual(offer["checkout_price_cents"], render.PRICE * 100, "offer.json checkout_price_cents")


if __name__ == "__main__":
    out = io.StringIO()
    runner = unittest.TextTestRunner(stream=out)
    result = runner.run(unittest.defaultTestLoader.loadTestsFromTestCase(LaunchCopyContract))
    if not result.wasSuccessful():
        sys.stderr.write(out.getvalue())
        raise SystemExit(1)
    print("LAUNCH COPY CONTRACT ok")
