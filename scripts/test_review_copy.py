#!/usr/bin/env python3
"""Offline regression checks for the review copy. Run against either built brand."""
from __future__ import annotations

import datetime as dt
import html
from html.parser import HTMLParser
import json
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import brand
import facts
import render
from articles import pages
from lint import is_redirect_stub
from test_rename_brand import CONTENT_UPDATED
from verify_structured_data_matches_page import blocks, norm, visible


class Metadata(HTMLParser):
    def __init__(self, raw):
        super().__init__()
        self.values = {}
        self.feed(raw)

    def handle_starttag(self, tag, attrs):
        if tag == "meta":
            attrs = dict(attrs)
            self.values[attrs.get("name", attrs.get("property"))] = attrs.get("content", "")


def is_verification(page, raw):
    return (re.fullmatch(r"google[0-9a-f]+\.html", page.name) is not None
            and raw.strip() == f"google-site-verification: {page.name}")


class ReviewCopyTests(unittest.TestCase):
    def raw(self, route):
        return (render.SITE / route / "index.html").read_text()

    def text(self, route):
        return visible(self.raw(route))

    def faq(self, route, question):
        block = next(b for b in blocks(self.raw(route)) if b.get("@type") == "FAQPage")
        return next(q["acceptedAnswer"]["text"] for q in block["mainEntity"]
                    if q["name"] == question)

    @unittest.skipUnless(brand.SITE_BRAND == "checkengine", "Check Engine copy limits")
    def test_all_indexable_descriptions_and_faq_answers(self):
        checked = 0
        check_descriptions = {}
        for row in facts.check_pages()["rows"]:
            answer = row["answer"]
            if len(answer) < 70:
                answer += " What it measures, when it fails and how to fix it."
            check_descriptions[f"checks/{row['slug']}/index.html"] = brand.text(answer)
        for page in render.SITE.rglob("*.html"):
            raw = page.read_text()
            if is_verification(page, raw):
                continue
            if "<main" not in raw and is_redirect_stub(raw):
                continue
            meta = Metadata(raw).values
            if "noindex" in meta.get("robots", "").lower():
                continue
            checked += 1
            with self.subTest(page=str(page.relative_to(render.SITE))):
                desc = meta.get("description", "")
                relative = page.relative_to(render.SITE).as_posix()
                if relative in check_descriptions:
                    self.assertEqual(desc, check_descriptions[relative])
                    self.assertGreaterEqual(len(desc), 40)
                else:
                    self.assertGreaterEqual(len(desc), 70)
                self.assertLessEqual(len(desc), 160)
                self.assertEqual(meta.get("og:description"), desc)
                self.assertEqual(meta.get("twitter:description"), desc)
                text = visible(raw)
                for block in blocks(raw):
                    if "headline" in block and "mainEntityOfPage" in block:
                        self.assertEqual(block.get("description"), desc)
                    if block.get("@type") == "FAQPage":
                        for question in block["mainEntity"]:
                            self.assertIn(norm(question["acceptedAnswer"]["text"]), text)
        self.assertGreater(checked, 0)

    @unittest.skipUnless(brand.SITE_BRAND == "checkengine", "Check Engine visible prose")
    def test_visible_copy_uses_areas(self):
        for page in render.SITE.rglob("*.html"):
            with self.subTest(page=str(page.relative_to(render.SITE))):
                raw = page.read_text()
                if is_verification(page, raw):
                    continue
                self.assertIn("<body", raw)
                raw = raw.split("<body", 1)[1]
                prose = re.sub(r"<(pre|code)\b[^>]*>.*?</\1>", " ", raw, flags=re.S | re.I)
                prose = re.sub(r"(?:https?://|www\.|/)\S+", " ", visible(prose))
                self.assertNotRegex(prose, re.compile(r"\blanes?\b", re.I))

    def test_support_report_covers_both_platforms(self):
        for route, guidance in (
            ("contact", "open an issue with your app version, your macos or windows version"),
            ("faq", "include your macos or windows version"),
        ):
            with self.subTest(page=route):
                self.assertIn(guidance, self.text(route))

    def test_download_yearly_discount_grammar(self):
        text = self.text("download")
        self.assertIn("quote a monthly price and offer a discount", text)
        self.assertNotIn("quote a monthly price and offers", text)

    def test_former_address_explained_once(self):
        phrase = "this site's address until november 2026"
        routes = ("contact", "how-to/fix-missing-security-headers",
                  "how-to/outrank-a-bigger-competitor", "how-to/redirect-http-to-https",
                  "how-to/sitemap-urls-that-are-not-stale", "", "learn/ai-substitution",
                  "learn/dead-contact-address", "learn/internal-link-equity",
                  "ai-assistants")
        for route in routes:
            with self.subTest(page=route, brand=brand.SITE_BRAND):
                text = visible(self.raw(route).split('<main id="main">', 1)[1])
                # Mail and the live mcp.docketseo.app address are not former page addresses.
                human_host = re.search(r"(?<![\w@./])docketseo\.app\b", text)
                self.assertEqual(text.count(phrase),
                                 1 if brand.SITE_BRAND == "checkengine" and human_host else 0)
                # A page that no longer names the former address has nothing to explain.
                if brand.SITE_BRAND == "checkengine" and route != "ai-assistants" and human_host:
                    # Ignore mail addresses and retained download URLs. The note
                    # belongs in the first paragraph or caption naming the host.
                    paragraphs = re.findall(r"<(p|figcaption|li)\b[^>]*>(.*?)</\1>",
                                            self.raw(route), flags=re.S | re.I)
                    first = next(visible(body) for _, body in paragraphs
                                 if re.search(r"(?<![\w@/])docketseo\.app\b", visible(body)))
                    self.assertIn(phrase, first)

    def test_shared_platform_sentence(self):
        matched = 0
        for page in (render.SITE / "vs").rglob("index.html"):
            text = visible(page.read_text())
            self.assertNotIn("one-time purchase for macos:", text)
            if "one-time purchase for mac and windows:" in text:
                matched += 1
        self.assertEqual(matched, 13)
        self.assertIn("mac and windows", self.text("vs/semrush-site-audit-alternative"))

    def test_company_site_captions(self):
        # The home page (27 December 2026) labels the finding as our company site's, and the recording names its site.
        self.assertIn("top problem our company site from the free app", self.text(""))
        demo = json.loads((render.DATA / "demo-recording.json").read_text())
        site = demo["target"].removeprefix("https://").removesuffix("/")
        self.assertIn(f'id="recording-note">We ran Check Engine on {site} on ', self.raw(""))
        # The /best/ pages became plain comparisons with a published method (7dd4901bc): the caption now says the audit was
        # recorded on our own company site, and names the site in the next sentence.
        text = self.text("best/screaming-frog-alternatives")
        self.assertIn("on our own company site", text)
        self.assertIn("kerrandcompanyholdings.com", text)

    def test_comparison_stays_within_recorded_evidence(self):
        text = self.text("vs/se-ranking-vs-screaming-frog")
        self.assertIn("se ranking is a cloud platform used in a browser", text)
        self.assertIn("screaming frog runs on windows, macos and ubuntu", text)
        for phrase in ("all three run", "every vendor figure", "ten projects", "manager seat",
                       "two thousand keywords", "25 prompts", "five ai engines", "thirty projects",
                       "permanently", "without telling anyone", "their hardware", "xpath",
                       "across a whole crawl", "both were read"):
            self.assertNotIn(phrase, text)
        for phrase in ("250k pages per month in audit", "25k api credits & mcp access",
                       "2m pages per month in audit", '"javascript rendering"'):
            self.assertIn(phrase, text)

    def test_free_tools_limits_and_faq(self):
        route = "best/free-seo-audit-tools"
        text = self.text(route)
        # The page states each free tool's own limit as the vendor words it (read 20 November 2026), not Search Console quotas.
        self.assertIn("1 demo project and 10 reports per day", text)
        self.assertIn("5,000 crawl credits per verified project per month", text)
        for phrase in ("nothing free is better", "only source of real google data",
                       "cannot be inspected page by page", "whether you need to pay depends"):
            self.assertNotIn(phrase, text)
        answer = self.faq(route, "Which free crawler fits a small site?")
        self.assertNotIn("None of them", answer)
        self.assertNotIn("on your computer", answer)
        self.assertIn("up to 500 URLs", answer)
        self.assertIn("5,000 crawl credits per verified project per month", answer)

    def test_audit_findings_and_faq_match_the_body(self):
        text = self.text("learn/seo-audit")
        self.assertNotIn("every one of these is invisible", text)
        self.assertIn("the three that most audits skip", text)
        audits = json.loads((render.DATA / "field-audits.json").read_text())["audits"]
        areas = {key for a in audits for key in a["by_area"]}
        every = sum(all(a["by_area"].get(key, 0) > 0 for a in audits) for key in areas)
        self.assertIn(f"in {every} of the {len(areas)} areas, all {len(audits)} sites had at least one finding", text)
        answer = self.faq("learn/seo-audit", "What does an SEO audit include?")
        self.assertNotIn("outbound links", answer)
        self.assertNotIn("security", answer)

    def test_canonical_hint_and_single_crawler_paragraph(self):
        text = self.text("how-to/fix-paginated-pages-that-canonicalise-to-page-1")
        self.assertIn("a canonical is a hint", text)
        self.assertIn("may stop fetching them", text)
        self.assertNotIn("items behind them go with them", text)
        text = self.text("tools/robots-txt-tester")
        self.assertEqual(text.count("a separate check requests your homepage"), 1)
        self.assertEqual(text.count("checks robots.txt rules for"), 1)

    def test_terms_offer_and_delivery_follow_shared_constants(self):
        for opened in (True, False):
            with self.subTest(opened=opened), patch.object(pages, "FOUNDING_OPEN", opened), \
                    patch.object(render, "FOUNDING_OPEN", opened), \
                    patch.object(pages, "WIN_SETUP_SIZE", "test installer size"), \
                    patch.object(pages, "render", side_effect=lambda **kwargs: kwargs):
                body = pages.terms()["body"]
                price = body.split("<h2>What it costs</h2>", 1)[1].split("<h2>", 1)[0]
                if opened:
                    self.assertIn(render.founding_price_sentence(), price)
                else:
                    self.assertNotIn(render.SALE_NAME, price)
                    self.assertIn(render.price_sentence(), price)
                if render.WINDOWS:
                    self.assertIn("a Windows installer of test installer size", body)
        end = dt.datetime.fromisoformat(render.FOUNDING_ENDS_AT.replace("Z", "+00:00"))
        self.assertFalse(render.founding_open(end))
        self.assertIn("not worth the price to you", self.text("legal/refunds"))

    def test_privacy_names_and_superlative(self):
        text = self.text("legal/privacy")
        self.assertEqual("price-reminder list" in text, render.FOUNDING_OPEN)
        self.assertIn("news list", text)
        self.assertNotIn("docket-price-reminder", text)
        self.assertNotIn("docket-news", text)
        self.assertIn("it keeps the address, the list name, the site name and the date", text)
        self.assertNotIn("price-to-power ratio is unmatched", self.text("vs/screaming-frog-alternative"))

    def test_shipped_comments_name_no_sister_site(self):
        # CSS, JS and HTML comments ship in every page.
        sisters = re.compile(r"outlier\.host|builtbykerr\.com|crispvideo\.app|adplaybook\.app|matthewkerr\.dev|bookbreaker", re.I)
        comment = re.compile(r"/\*.*?\*/|<!--.*?-->", re.S)
        for path in sorted(render.SITE.rglob("*.html")):
            with self.subTest(page=str(path.relative_to(render.SITE))):
                for found in comment.findall(path.read_text(errors="ignore")):
                    self.assertIsNone(sisters.search(found), found[:160])

    def test_terms_name_the_publisher_and_dodo_as_merchant_of_record(self):
        terms = self.text("legal/terms")
        self.assertIn("Licenses are sold through Dodo Payments, the reseller and merchant of record for each sale".lower(), terms)
        self.assertIn("Dodo Payments, as merchant of record, calculates any sales tax or VAT due and shows it at checkout".lower(), terms)
        self.assertIn("the total liability of Kerr & Company LLC, as licensor of the software".lower(), terms)
        self.assertNotIn("published and sold by".lower(), terms)
        self.assertNotIn("this paragraph will say which it is".lower(), terms)
        refunds = self.text("legal/refunds")
        self.assertIn("Licenses are sold through Dodo Payments".lower(), refunds)
        self.assertIn("we issue it through Dodo Payments".lower(), refunds)
        self.assertIn("support at Dodo Payments can also help".lower(), refunds)
        self.assertNotIn("Docket is sold by".lower(), refunds)
        self.assertNotIn("Check Engine is sold by".lower(), refunds)
        self.assertIn("published by his company, Kerr & Company LLC".lower(), self.text("about"))

    def test_privacy_says_the_advertising_pixel_was_removed_on_6_november(self):
        # Quality Desk / CEO 7 Nov item: a dated line, like Crisp's and Outlier's. Matches verify_pixel: no "Meta pixel" wording.
        text = self.text("legal/privacy")
        self.assertIn("no advertising pixel. until 6 november 2026 every page here also loaded meta", text)
        self.assertIn("a cookie named _fbp", text)
        self.assertIn("all of it has been removed", text)

    def test_changed_pages_metadata_and_full_faq_answers(self):
        for route in CONTENT_UPDATED:
            with self.subTest(page=str(route), brand=brand.SITE_BRAND):
                raw = (render.SITE / route).read_text()
                title = re.search(r"<title>(.*?)</title>", raw, re.S)[1]
                desc = re.search(r'<meta name="description" content="(.*?)"', raw, re.S)[1]
                self.assertLessEqual(len(html.unescape(title)), 60)
                self.assertLessEqual(len(html.unescape(desc)), 160)
                text = visible(raw)
                for block in blocks(raw):
                    if block.get("@type") == "FAQPage":
                        for question in block["mainEntity"]:
                            self.assertIn(norm(question["acceptedAnswer"]["text"]), text)


if __name__ == "__main__":
    unittest.main()
