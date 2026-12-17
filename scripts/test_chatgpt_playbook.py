#!/usr/bin/env python3
"""The ChatGPT playbook for Check Engine SEO (research/chatgpt-playbook-2026-12-16.md, items B, C and E).

Crisp is named and clicked in ChatGPT because ChatGPT's crawlers are let in, one plain "is it free, what does it cost"
block says the same thing on the home page and in llms.txt, and the page that answers the buyer's question shows a
Download button in its first screen. This pins the three for Check Engine SEO, against the BUILT site.
"""
from __future__ import annotations

import html
import re
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

from build import home  # noqa: E402  (importing build puts the article modules on the path)
import comparisons  # noqa: E402
from render import PLATFORMS, price_sentence  # noqa: E402

CHATGPT_SRC = comparisons.CHATGPT_SRC

SITE = ROOT / "site"
CHATGPT_APP = "https://chatgpt.com/plugins/plugin_asdk_app_6aef6b89f90481919a4b2260f5bb14d1"


def words(text: str) -> str:
    """Text with tags gone, entities decoded and every run of whitespace one space."""
    return " ".join(html.unescape(re.sub(r"<[^>]+>", " ", text)).split())


class RobotsLetsChatGPTIn(unittest.TestCase):
    def test_the_three_chatgpt_agents_are_named_and_allowed(self):
        robots = (SITE / "robots.txt").read_text(encoding="utf-8")
        groups = {}
        for block in re.split(r"\n\s*\n", robots):
            agents = re.findall(r"(?im)^user-agent:\s*(\S+)", block)
            allows = re.findall(r"(?im)^allow:\s*(\S+)", block)
            disallows = [d for d in re.findall(r"(?im)^disallow:\s*(\S*)", block) if d]
            for agent in agents:
                groups[agent] = (allows, disallows)
        for agent in ("GPTBot", "OAI-SearchBot", "ChatGPT-User"):
            self.assertIn(agent, groups, f"robots.txt does not name {agent}")
            allows, disallows = groups[agent]
            self.assertIn("/", allows, f"{agent} is not allowed")
            # Only the tracked Buy and Download hand-off links are closed; no page is.
            self.assertEqual(sorted(disallows), ["/buy/", "/dl/"], f"{agent} is disallowed somewhere")


class LlmsTxtAndHomeAgree(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.llms = (SITE / "llms.txt").read_text(encoding="utf-8")
        cls.home_text = words((SITE / "index.html").read_text(encoding="utf-8"))

    def block(self) -> str:
        heads = re.findall(r"(?m)^## Is Check Engine SEO free\? What does it cost\?\s*$", self.llms)
        self.assertEqual(len(heads), 1, "llms.txt needs exactly one 'Is Check Engine SEO free? What does it cost?' block")
        after = self.llms.split(heads[0], 1)[1]
        return words(after.split("\n## ", 1)[0])

    def test_the_free_tier_is_the_home_pages_own_words(self):
        block = self.block()
        free = f"{home.FREE_STRONG} {home.FREE_REST}"
        self.assertIn(free, block)
        self.assertIn(free, self.home_text, "the home page no longer carries the free-version paragraph llms.txt quotes")

    def test_the_price_is_the_one_the_home_page_states(self):
        block = self.block()
        price = price_sentence()
        self.assertIn(price, block)
        # The home page prints the same offer in its price span, without the closing full stop.
        self.assertIn(price.rstrip("."), self.home_text)

    def test_the_computers_it_runs_on_are_named(self):
        self.assertIn(f"It runs on {PLATFORMS}.", self.block())
        self.assertIn(f"For {PLATFORMS}", self.home_text)

    def test_no_subscription_and_one_payment_are_said_plainly(self):
        block = self.block()
        self.assertIn("no subscription", block.lower())
        self.assertIn("pay once", block.lower())


class ScreamingFrogPageAnswersFirst(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.page = (SITE / "vs/screaming-frog-alternative/index.html").read_text(encoding="utf-8")
        h1 = cls.page.index("<h1>")
        cls.first_screen = cls.page[h1:cls.page.index("<h2>", h1)]

    def test_one_quotable_sentence_answers_the_question_before_the_first_heading(self):
        lede = re.search(r'<p class="lede">(.*?)</p>', self.first_screen, re.S)
        self.assertIsNotNone(lede, "no lede before the first heading after the h1")
        first = words(lede.group(1)).split(". ")[0]
        for needed in ("Screaming Frog alternative", "Mac", "one-time purchase", "free version"):
            self.assertIn(needed, first, f"the answer sentence does not say {needed!r}: {first!r}")

    def test_the_download_and_buy_box_sits_under_the_answer_in_the_first_screen(self):
        self.assertIn('class="buy-block compact"', self.first_screen)
        self.assertLess(self.first_screen.index('class="lede"'), self.first_screen.index('class="buy-block'))

    def test_every_download_and_buy_link_in_that_box_carries_the_source_tag(self):
        links = re.findall(r'href="(/(?:dl|buy)/[^"]*)"', self.first_screen)
        self.assertTrue(links, "no Download or Buy link in the first screen")
        for href in links:
            self.assertIn(f"src={CHATGPT_SRC}", href, href)

    def test_the_lower_box_keeps_its_own_tag(self):
        self.assertIn("src=vs-page", self.page.split('id="buy"', 1)[1])


class TheChatGPTAppIsLinked(unittest.TestCase):
    def test_ai_assistants_links_the_chatgpt_app(self):
        page = (SITE / "ai-assistants/index.html").read_text(encoding="utf-8")
        self.assertIn(CHATGPT_APP, page)

    def test_the_answer_page_is_in_the_sitemap(self):
        sitemap = (SITE / "sitemap.xml").read_text(encoding="utf-8")
        self.assertIn("/vs/screaming-frog-alternative/", sitemap)


if __name__ == "__main__":
    unittest.main()
