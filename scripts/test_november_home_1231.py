#!/usr/bin/env python3
"""Offline contract for the November sales copy in the current homepage."""
from collections import Counter
from html import unescape
import json
import re
import unittest

import render
from test_new_home_1227 import HTML, Page, SITE


HEADLINE = "See what to fix first on your website."
LEAD = "Check up to 25 pages here, or run a free SEO audit of your whole site on Mac or Windows."
NOVEMBER_HEADING = "Everything wrong with your website, in the order to fix it."
NOVEMBER_LEAD = ("For people who run their own website. One ranked list of fixes, with the markup to paste. "
                 "Runs on Mac and Windows.")
FREE = "Free version: your score and every problem by name."
SECTIONS = [
    HEADLINE,
    NOVEMBER_HEADING,
    "One real audit. Start to finish.",
    "Can ChatGPT, Claude and Perplexity read your site?",
    "Compare and decide",
    "This is the actual report. Run against our own site.",
    "Most tools hand you a list. This one hands you an order.",
    "Four things a crawler will not tell you.",
    "Can an AI answer even reach you?",
    "Is the page actually in there?",
    "We measured who's blocking AI search.",
    "What you actually get.",
    "What does an SEO audit cost elsewhere?",
    "Will it run on my computer?",
    "What if it doesn’t work for me?",
    "What Check Engine cannot do",
    "Not ready to buy? Try it free.",
    "Common questions",
    "Audit your site.",
]


def words(markup):
    # Keep the punctuation in the two adjacent price spans, including the following price.
    markup = re.sub(r"<(script|style|noscript|template)\b.*?</\1>|<!--.*?-->", "", markup, flags=re.S)
    markup = re.sub(r"<span [^>]*\bhidden>[^<]*</span>", "", markup)
    return " ".join(unescape(re.sub(r"<[^>]*>", "", markup)).split())


MAIN = HTML.split('<main id="main">')[1].split("</main>")[0]
HERO, NOTES, _ = MAIN.split("</section>", 2)
CSS = (SITE / "css/check-engine-home.css").read_text()


class NovemberHome(unittest.TestCase):
    def test_headline_and_lead(self):
        self.assertEqual([words(h) for h in re.findall(r"<h1\b[^>]*>(.*?)</h1>", HTML, re.S)], [HEADLINE])
        self.assertEqual(words(re.search(r'<p class="lead">(.*?)</p>', HERO, re.S)[1]), LEAD)
        self.assertTrue(words(HERO).startswith(f"{HEADLINE} {LEAD} Website address No account needed Check it free"))

    def test_title_description_and_address_stay_put(self):
        self.assertEqual(re.findall(r"<title>(.*?)</title>", HTML), ["Check Engine: SEO audit for Mac and Windows"])
        page = Page(HTML)
        self.assertEqual([m["content"] for m in page.attrs("meta") if m.get("name") == "description"], [
            "Check up to 25 pages online or audit your whole site free on Mac or Windows. "
            "Pay once for the full SEO fix plan and PDF reports across all your sites."])
        self.assertEqual([a["href"] for a in page.attrs("link") if a.get("rel") == "canonical"],
                         ["https://checkengineseo.com/"])

    def test_checker_then_buy_with_one_offer_then_outlined_downloads(self):
        before, marker, rest = HERO.partition('<form class="home-check" id="home-check"')
        self.assertTrue(marker, "Missing free checker")
        self.assertNotRegex(before, r'<(?:a|button|summary|form)\b')
        form, box = rest.split("</form>", 1)
        self.assertIn('id="home-check-url"', form)
        self.assertIn("No account needed", words(form))
        self.assertEqual(Page(form).attrs("button"), [{"type": "submit"}])
        self.assertNotRegex(form, r'<(?:a|summary)\b')
        actions = [(tag, attrs) for tag, attrs in Page(box).tags
                   if tag in ("summary", "button") or
                   (tag == "a" and {"button", "btn"} & set(attrs.get("class", "").split()))]
        self.assertEqual([a.get("data-ev-button", a.get("href", tag)) for tag, a in actions],
                         ["home-hero", "home-phone-line", "summary", "home-hero-win",
                          "#download-mac", "#download-windows"])
        # The two Buy links have separate attribution. Only one is shown per device.
        for (_, control), device in zip(actions[:2], ("desktop-buy", "mobile-buy")):
            self.assertEqual(control["data-ev"], "Buy")
            self.assertIn("button", control["class"].split())
            self.assertIn(device, control["class"].split())
            self.assertNotIn("outline", control["class"].split())
        for _, control in actions[2:]:
            self.assertIn("outline", control["class"].split())
        self.assertEqual(re.findall(r'<a [^>]*data-ev="Buy"[^>]*>(.*?)</a>', box), ["Buy Check Engine"] * 2)
        price = 'data-checkout-price="checkengine"'
        self.assertEqual(HERO.count(price), 1)
        self.assertEqual(HERO.count('data-checkout-time'), 1)
        self.assertLess(box.index('data-ev-button="home-phone-line"'), box.index(price))
        self.assertLess(box.index(price), box.index("Download for Mac"))
        self.assertLess(box.index("Download for Mac"), box.index("Download for Windows"))
        self.assertRegex(CSS, r':is\(\.button,[^{]+\{[^}]*background:\s*var\(--brand\)')
        self.assertRegex(CSS, r'\.button\.outline\s*\{[^}]*background:\s*transparent')
        self.assertRegex(CSS, r'\.checker-row button\s*\{[^}]*background:\s*transparent')
        self.assertRegex(CSS, r'\.hero \.purchase\s*\{[^}]*grid-template-columns:\s*\d+px minmax\(0,1fr\)')
        self.assertRegex(CSS, r'@media \(max-width:710px\)\s*\{[^@]*'
                              r'\.hero \.purchase\s*\{[^}]*grid-template-columns:\s*1fr')

    def test_phone_choices_reach_the_existing_platform_downloads(self):
        [send] = [a for a in Page(HERO).attrs("a") if "data-phone-send" in a]
        self.assertEqual((send["data-ev"], send["data-ev-button"], send["href"]),
                         ("Send Mac Link", "phone-card", "/download/"))
        self.assertNotIn("button", send["class"].split())
        systems = MAIN.split('id="downloads"', 1)[1].split("</section>", 1)[0]
        for system, sources in (("Mac", ["home-free-block", "home-free-block-intel"]),
                                ("Windows", ["home-free-block-win", "home-msstore"])):
            target = "download-" + system.lower()
            self.assertIn(f'href="#{target}">Download for {system}</a>', HERO)
            row = systems.split(f'<dt id="{target}" tabindex="-1">{system}</dt>', 1)[1].split("</dd>", 1)[0]
            self.assertEqual([link["data-ev-button"] for link in Page(row).attrs("a")], sources)
        self.assertIn('[data-platform="phone"] .phone-choice', CSS)

    def test_trust_line_follows_downloads(self):
        self.assertLess(HERO.rindex("Download for Windows"), HERO.index('class="trust"'))
        trust = re.search(r'<ul class="trust">(.*?)</ul>', HERO, re.S)[1]
        self.assertEqual([words(li) for li in re.findall(r'<li>(.*?)</li>', trust, re.S)], [
            "Pay once for every fix.", "Notarized by Apple", f"Signed by {render.WIN_PUBLISHER}",
            f"{render.REFUND_DAYS}-day refund", "One license, all your sites"])
        self.assertIn(f'<a href="/legal/refunds/">{render.REFUND_DAYS}-day refund</a>', trust)

    def test_trust_stays_in_the_address_column_and_wraps_between_items(self):
        trust = re.search(r'\.hero \.trust\s*\{([^}]*)\}', CSS)[1]
        self.assertRegex(trust, r'grid-column:\s*1\s*;')
        self.assertRegex(trust, r'display:\s*flex\b')
        self.assertRegex(trust, r'flex-wrap:\s*wrap\b')
        self.assertRegex(CSS, r'\.hero \.trust li\s*\{[^}]*white-space:\s*nowrap\b')

    def test_november_copy_opens_the_paragraphs_below_the_hero(self):
        self.assertEqual([words(h) for h in re.findall(r'<h2\b[^>]*>(.*?)</h2>', NOTES, re.S)], [NOVEMBER_HEADING])
        self.assertTrue(words(NOTES).startswith(f"{NOVEMBER_HEADING} {NOVEMBER_LEAD} {FREE}"))
        self.assertEqual('href="#downloads">On the Microsoft Store</a>' in NOTES, bool(render.MS_STORE))

    def test_check_buttons_name_their_own_check(self):
        forms = re.findall(r'<form\b[^>]*action="(/tools/[^"]+)"[^>]*>(.*?)</form>', MAIN, re.S)
        submit = re.compile(r'<button\b[^>]*type="submit"[^>]*>(.*?)</button>', re.S)
        self.assertEqual([(action, words(submit.search(form)[1])) for action, form in forms], [
            ("/tools/website-checker/", "Check it free"),
            ("/tools/ai-crawler-checker/", "Check AI access"),
        ])
        self.assertIn("free SEO audit of your whole site on Mac or Windows", words(HERO.split('<form', 1)[0]))

    def test_narrow_downloads_stack_with_equal_heights_and_single_line_labels(self):
        self.assertRegex(CSS, r'\.hero \.downloads\s*\{[^}]*grid-template-columns:\s*repeat\(2,minmax\(0,1fr\)\)')
        narrow = CSS.partition("@media (max-width:480px)")[2].split("@media", 1)[0]
        self.assertRegex(narrow, r'\.hero \.downloads\s*\{[^}]*grid-template-columns:\s*'
                                 r'repeat\(auto-fit,minmax\(min\(100%,171px\),1fr\)\)')
        self.assertRegex(narrow, r'\.close \.actions :is\(\.choose,\.windows\)\s*\{[^}]*flex-basis:\s*100%')
        buttons = re.search(r'\.actions :is\(\.choose summary,\.windows\)\s*\{([^}]*)\}', narrow)
        self.assertIsNotNone(buttons)
        self.assertRegex(buttons[1], r'white-space:\s*nowrap\b')
        self.assertRegex(buttons[1], r'(?:^|;)\s*height:\s*48px\b')

    def test_checker_and_purchase_share_the_page_background(self):
        self.assertNotRegex(CSS, r'\.hero [^{]*(?:\.buy-block|\.home-check|\.intro|\.checkout-cta)\s*'
                                 r'\{[^}]*(?:background:|padding-inline:)')
        self.assertIn("hero-background", HERO)

    def test_current_offer_and_no_retired_claims(self):
        self.assertNotIn("WebKit engine macOS", HTML)
        offer = render.OFFER
        line = re.search(r'<p class="offer checkout-price"[^>]*><span>(.*?)</span>(?:<span class="small|</p>)',
                         HERO, re.S)[1]
        expected = render.price_sentence() + (" " + offer["then"] if offer["then"] else "")
        self.assertEqual(words(line), expected)
        self.assertEqual(re.findall(r'\$[\d.]+', words(HERO)), re.findall(r'\$[\d.]+', expected))
        if offer["valid"] == "2027-01-31":
            self.assertEqual(words(line), "Only $19.99 until January 31. Then $39.")
        self.assertNotRegex(words(MAIN), r"(?i)black friday|formerly docket|installer is titled docket|"
                            r"\b99[ -]checks|\b1\.3\.169\b|\b(?:31\.5|18\.1) MB|\$19\.50|\$199\b|"
                            r"\bDecember (?:2|3|24)\b|\b(?:23|24) November 2026|\bNovember (?:23|24), 2026")
        self.assertNotRegex(MAIN, r'(?i)<(?:del|s|strike)\b|line-through')
        self.assertNotRegex(words(HERO), r"(?i)\b(?:was|save)\b|\d+%")
        for block in re.findall(r'<script type="application/ld\+json">(.*?)</script>', HTML, re.S):
            self.assertNotRegex(json.dumps(json.loads(block)), r"(?i)Then \$|\$39\b")
        self.assertIn(f"{render.N_CHECKS} checks", words(MAIN))

    def test_proof_matches_the_recorded_runs(self):
        sample = json.loads((render.DATA / "sample-run.json").read_text())
        notice_count = sample["counts"]["notice"]
        report = words(MAIN.split('id="client-reports"', 1)[1].split("</section>", 1)[0])
        self.assertIn(render._human_date(sample["report_date"]), report)
        self.assertIn(f"{sample['pages']} pages crawled in {sample['seconds']} seconds", report)
        self.assertIn(f"{sample['score']}/{sample['grade']}", report)
        self.assertIn(f"{sample['issues'] - notice_count} problems and {notice_count} notices", report)
        result = json.loads((render.DATA / "home-result.json").read_text())
        self.assertEqual(re.findall(r"\d+/100", words(NOTES)), [f"{result['score']}/100"])
        self.assertIn(f"{result['problems']} problems", words(NOTES))
        demo = json.loads((render.DATA / "demo-recording.json").read_text())
        recording = MAIN.split('id="watch"', 1)[1].split("</section>", 1)[0]
        self.assertIn(f"{demo['score']}/100", words(recording))
        self.assertIn(result["fix"]["file"], HERO)
        self.assertIn(result["phone"]["file"], HERO)

    def test_section_order_and_unique_headings(self):
        sections = re.findall(r'<section\b[^>]*>(.*?)</section>', MAIN, re.S)
        self.assertEqual([words(re.search(r'<h[12]\b[^>]*>(.*?)</h[12]>', s, re.S)[1]) for s in sections],
                         SECTIONS)
        counts = Counter(words(h).strip(".?").casefold()
                         for h in re.findall(r"<h[1-6]\b[^>]*>(.*?)</h[1-6]>", MAIN, re.S))
        self.assertEqual([h for h, n in counts.items() if n > 1], [])

    def test_recording_immediately_follows_the_dark_strip(self):
        after_strip = MAIN.split('<div class="lights">', 1)[1].split('</div>', 1)[1]
        self.assertEqual([s.get("id") for s in Page(after_strip).attrs("section")[:2]],
                         ["watch", "ai-check"])


if __name__ == "__main__":
    unittest.main()
