#!/usr/bin/env python3
"""Offline checks for measured-site anonymity and the shared launch offer.

Build first. Published per-site downloads are deliberately outside this test:
the CEO's decision here covers page copy, metadata, JSON-LD and llms.txt.
"""
from __future__ import annotations

import html
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import render  # noqa: E402
from verify_structured_data_matches_page import blocks, visible  # noqa: E402


# Hosts removed from measured results, including dynamically rendered sample
# lists. Operator names, vendor documentation and placeholder subdomains remain
# allowed. Match complete hosts so en.wikipedia.org examples still work.
STRIPPED_HOSTS = frozenset("""
academia.edu airtable.com amazon.com amplitude.com apnews.com asana.com
bbc.co.uk calendly.com canva.com cnn.com dell.com edx.org f95zone.to figma.com
forbes.com foreignpolicy.com forth.gr ft.com hostedemail.com hubspot.com intercom.com
launchpad.net linear.app madewell.com mailchimp.com monday.com nature.com
notion.so office.com pinterest.com reuters.com seekingalpha.com sentry.io
shopify.com slack.com squarespace.com st-andrews.ac.uk stripe.com sudoku.com
theatlantic.com theguardian.com tiktok.com upstart.com utwente.nl vercel.com
washingtonpost.com webflow.com wikipedia.org wix.com wsj.com zendesk.com zoom.us
""".split())
HOST = re.compile(r"(?<![\w.-])(?:" + "|".join(re.escape(h) for h in sorted(STRIPPED_HOSTS))
                  + r")(?![\w-]|\.[a-z0-9])", re.I)
STAFF = re.compile(r"\b(?:our\s+(?:(?:support|engineering|development|research)\s+)?"
                   r"(?:team|staff|engineers|developers|analysts|researchers|experts)"
                   r"|the team at Docket|we are a team)\b", re.I)


def published_copy(raw: str) -> str:
    """Include metadata and JSON-LD, excluding scripts and documentation URLs."""
    metadata = re.findall(r'<meta\b[^>]*\bcontent=(["\'])(.*?)\1[^>]*>', raw, re.I)
    return " ".join([visible(raw), *(html.unescape(s) for _, s in metadata),
                     *(str(block) for block in blocks(raw))])


SALE_COMPARISON = re.compile(
    r"%\s*off|\bNovember\s+price\b|\$29\.50(?!\d)|\$107(?![\d.])|"
    r"\bbought apart\b|\bwas\s+\$|<(?:s|del)\b[^>]*>[^<]*\$", re.I)
# The owner line on the home page (CEO, 2026-12-16, lever L14) is the one sentence with "% off" that is not the live
# offer label: the hub's single-use 25% code for a second app. It is exempt as this exact sentence and nothing around it.
OWNER_LINE = ("Already own one of our apps? 25% off your second: its thank-you page shows your code, good for 60 days. "
              "During a sale you pay whichever price is lower.")
LLMS_DISCOUNT = re.compile(
    r"^(Holiday sale: )50% off (?=Check Engine SEO with code HOLIDAY at checkout\b)"
    r"|^(New Year sale: )33% off (?=Check Engine SEO with code NEWYEAR at checkout\b)", re.M)


def without_llms_discounts(text: str) -> str:
    return LLMS_DISCOUNT.sub(r"\1\2", text)


def sale_comparison(raw: str, name: str):
    """Check every copy surface, with the job's exact hidden-mount exception."""
    if name == "llms.txt":
        raw = without_llms_discounts(raw)
    # The CEO owns founding.js. The job requires these attributes to stay
    # until that worker is ready. No other attribute or copy gets this exception.
    raw = raw.replace('<div data-founding data-ref="$29.50" data-was="$39" '
                      'data-now="$19.99" hidden></div>', '')
    # Preserve the exact historical bug records, as test_launch_price_copy
    # already requires. The job permits corrections.json changes only for live
    # offer copy. Check each whole record before excluding it from current copy.
    if name == "learn/what-docket-got-wrong/index.html":
        from articles import corrections
        import brand
        for entry in corrections.load():
            section = brand.html(corrections._entry(entry))
            assert section in raw, (name, entry["release"])
            raw = raw.replace(section, "", 1)
    # The sale rules require the exact
    # percentage label on both bundle links. No other copy gets this exception.
    if name in {"pricing/index.html", "download/index.html"}:
        bundle = (f'<span data-checkout-price="bundle" data-list-cents="{render.OFFER["bundleCents"]}">'
                  f'{render.OFFER["labels"]["bundle"]}</span>')
        raw = raw.replace(bundle, "", 1)
    raw = raw.replace(OWNER_LINE, "")
    for key in ("checkengine", "crisp", "outlier"):
        label = render.OFFER["labels"][key]
        if name == "llms.txt":
            raw = re.sub(r"(?m)^> ?", "", raw)
            raw = " ".join(raw.split())
        raw = raw.replace(label, "")
    return SALE_COMPARISON.search(html.unescape(raw)) or SALE_COMPARISON.search(published_copy(raw))


class SitewideCopyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.pages = sorted(render.SITE.rglob("*.html"))
        if not cls.pages:
            raise AssertionError("build the site before running these checks")

    def test_built_pages_do_not_name_the_stripped_hosts(self):
        for path in self.pages:
            with self.subTest(page=str(path.relative_to(render.SITE))):
                self.assertIsNone(HOST.search(published_copy(path.read_text())))
        self.assertIsNone(HOST.search((render.SITE / "llms.txt").read_text()))

    def test_host_check_catches_prose_metadata_and_schema(self):
        for host in STRIPPED_HOSTS:
            for raw in (f"<p>{host.upper()}</p>",
                        f"<p>We measured {host}.</p>",
                        f'<meta name="description" content="Measured {host}">',
                        '<script type="application/ld+json">'
                        f'{{"description": "Measured {host}"}}</script>'):
                with self.subTest(host=host, raw=raw):
                    self.assertIsNotNone(HOST.search(published_copy(raw)))
        for raw in ('<code>https://en.wikipedia.org/wiki/Your_Company</code>',
                    '<a href="https://vercel.com/blog/crawler-study">Vercel study</a>',
                    '<p>chatgpt.com, bigsur.ai, mistral.ai, example.com</p>'):
            self.assertIsNone(HOST.search(published_copy(raw)))

    def test_built_pages_and_llms_do_not_claim_staff(self):
        for path in self.pages:
            with self.subTest(page=str(path.relative_to(render.SITE))):
                self.assertIsNone(STAFF.search(published_copy(path.read_text())))
        self.assertIsNone(STAFF.search((render.SITE / "llms.txt").read_text()))

    def test_built_copy_has_no_sale_comparison(self):
        for path in sorted(render.SITE.rglob("*")):
            if path.suffix not in (".html", ".txt", ".json"):
                continue
            name = path.relative_to(render.SITE).as_posix()
            with self.subTest(file=name):
                self.assertIsNone(sale_comparison(path.read_text(), name))

    def test_bundle_comparison_controls(self):
        for name in ("pricing/index.html", "download/index.html"):
            raw = (render.SITE / name).read_text()
            for label in ("32% off", "50% off, $0.01 until December 24", "was $69"):
                self.assertIsNotNone(sale_comparison(raw + f"<p>{label}</p>", name))
                self.assertIsNotNone(sale_comparison(raw.replace(render.OFFER["labels"]["bundle"], label), name))

    def test_sale_comparison_controls_cover_all_copy_surfaces(self):
        for forbidden in ("32% off", "November price", "$29.50", "$107 bought apart",
                          "was $39", '<del>$39</del>'):
            for raw in (f"<p>{forbidden}</p>",
                        f'<meta name="description" content="{forbidden}">',
                        f'<img alt="{forbidden}">',
                        '<script type="application/ld+json">'
                        f'{{"description": "{forbidden}"}}</script>',
                        f'{{"label": "{forbidden}"}}', forbidden):
                with self.subTest(raw=raw):
                    self.assertIsNotNone(sale_comparison(raw, "control.html"))
        mount = ('<div data-founding data-ref="$29.50" data-was="$39" '
                 'data-now="$19.99" hidden></div>')
        self.assertIsNone(sale_comparison(mount, "control.html"))
        self.assertIsNotNone(sale_comparison(mount + '<p>$29.50</p>', "control.html"))
        for line in ("Black Friday sale: $19.99 once through December 2. Then $39.",
                     "$34.99 once through December 2. Then $79.", "$39 once.", "$79 once."):
            self.assertIsNone(sale_comparison(line, "control.txt"))

    def test_history_exception_keeps_checks_on_the_rest_of_the_page(self):
        name = "learn/what-docket-got-wrong/index.html"
        raw = (render.SITE / name).read_text()
        self.assertIsNone(sale_comparison(raw, name))
        for forbidden in ("32% off", "November price", "$29.50"):
            self.assertIsNotNone(sale_comparison(raw + f"<p>{forbidden}</p>", name))

    def test_llms_discount_exception_requires_the_right_code_on_the_same_line(self):
        for lead, percentage, code, wrong_code in (("Holiday", "50%", "HOLIDAY", "NEWYEAR"),
                                                  ("New Year", "33%", "NEWYEAR", "HOLIDAY")):
            line = f"{lead} sale: {percentage} off Check Engine SEO with code {code} at checkout"
            with self.subTest(line=line):
                self.assertIsNone(sale_comparison(line, "llms.txt"))
                self.assertIsNotNone(sale_comparison(line, "control.html"))
                for forbidden in (line.replace(code, wrong_code), line.replace(percentage, "32%"),
                                  line.replace("with code", "\nwith code"), line + ", was $39",
                                  line + " <del>$39</del>"):
                    self.assertIsNotNone(sale_comparison(forbidden, "llms.txt"))

    def test_offer_sentence_uses_constants_and_closes_with_the_offer(self):
        with patch.multiple(render, FOUNDING_OPEN=True, SALE_NAME="Black Friday sale",
                            FOUNDING_NOW="$12.34", FOUNDING_END_DAY_US="a last day",
                            FOUNDING_AFTER_DAY="a next day", LATER_STR="$56", PRICE_STR="$78"):
            self.assertEqual(render.founding_price_sentence(),
                             "Black Friday sale: $12.34 once through a last day. Then $56.")
        with patch.object(render, "FOUNDING_OPEN", False):
            self.assertEqual(render.founding_price_sentence(), "")
            self.assertNotIn(render.SALE_NAME, render.buy_strip("test"))
            self.assertNotIn("data-founding-until", render.buy_strip("test"))

    def test_guide_strip_and_faqs_use_the_exact_offer(self):
        if not render.FOUNDING_OPEN:
            self.skipTest("the launch offer is closed")
        line = render.founding_price_sentence().lower()
        strips = 0
        for path in self.pages:
            raw = path.read_text()
            for strip in re.findall(r'<aside class="buy-strip">.*?</aside>', raw, re.S):
                strips += 1
                self.assertIn(line, visible(strip), str(path))
                self.assertIn(render.FOUNDING_UNTIL, strip, str(path))
                self.assertIn(render.CHECKOUT_HELP, strip, str(path))
                self.assertNotIn(render.FOUNDING_CODE, strip, str(path))
            self.assertNotRegex(visible(raw), r"at the launch price until|launch price \$")
        self.assertGreater(strips, 0)
        for rel in ("index.html", "for/agencies/index.html", "for/saas/index.html"):
            raw = (render.SITE / rel).read_text()
            answers = [q["acceptedAnswer"]["text"] for block in blocks(raw)
                       if block.get("@type") == "FAQPage" for q in block["mainEntity"]]
            self.assertTrue(any(line in answer.lower() for answer in answers), rel)


if __name__ == "__main__":
    unittest.main()
