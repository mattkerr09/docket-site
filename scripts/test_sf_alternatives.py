#!/usr/bin/env python3
"""Offline checks for the alternatives page's data, dates and tool counts."""
from __future__ import annotations

import copy
import html
import json
from pathlib import Path
import re
import sys
import tempfile
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE / "articles"))
import comparisons  # noqa: E402
import render  # noqa: E402
from brand import text as brand_text  # noqa: E402
import sf_alternatives  # noqa: E402
from best_compared_sources import CRAWLERS, READ, READ_ISO  # noqa: E402


class ScreamingFrogAlternativesTests(unittest.TestCase):
    def page(self):
        with patch.object(sf_alternatives, "render", side_effect=lambda **kwargs: kwargs):
            return sf_alternatives.sf_alternatives()

    def test_claim_dates_default_to_file_date(self):
        data = comparisons._SFA
        claims = comparisons._sfa_facts(data)
        for tool, (claim, source) in zip(data["tools"], claims):
            expected = comparisons._human_date(tool.get("read", data["read"]))
            self.assertIn(f"; read {expected}", claim)
            self.assertEqual(source, tool["source"])
        self.assertEqual(len(claims), len(data['tools']) + len(data['sources_extra']))
        self.assertEqual(comparisons.CHECKED_ISO['sf-alternatives'],
                         READ_ISO)
        self.assertIn(f"Checked {comparisons._human_date(comparisons.CHECKED_ISO['sf-alternatives'])}", comparisons._verified_note('sf-alternatives'))

    def test_legacy_rows_without_read_still_build_claims(self):
        data = copy.deepcopy(comparisons._SFA)
        for tool in data["tools"]:
            tool.pop("read", None)
        claims = comparisons._sfa_facts(data)
        self.assertTrue(all(f"; read {comparisons._human_date(data['read'])}" in claim
                            for claim, source in claims[:len(data["tools"])]))

    def test_every_rival_is_in_table_and_new_sections(self):
        page = self.page()
        body = page['body']
        rows = re.findall(r'<tr data-tool="([^"]+)">(.*?)</tr>', body, re.S)
        sections = dict(re.findall(r'<section data-rival="([^"]+)">(.*?)</section>', body, re.S))
        tools = sorted(CRAWLERS, key=lambda t: (not t.has_free, t.annual is None, t.annual or 0, t.name.casefold()))
        self.assertEqual([html.unescape(name) for name, _ in rows], [tool.name for tool in tools])
        self.assertEqual(set(sections), {name for name, _ in rows})
        for (name, row), tool in zip(rows, tools):
            for field in (tool.kind, tool.free, tool.feature, tool.price):
                self.assertIn(html.escape(field), row)
            year = 'Year cost not confirmed.' if tool.annual is None else f'Year comparison: ${tool.annual:,.2f}.'
            self.assertIn(year, row)
            section = sections[name]
            self.assertIn(html.escape(tool.detail), section)
            for _, url in tool.sources:
                for fragment in (row, section):
                    self.assertIn(f'href="{url}"', fragment)
                    self.assertIn(READ, fragment)
        self.assertNotIn('data-tool="Check Engine', body)

    def test_current_counts_and_short_answers(self):
        page = self.page()
        body = page['body']
        self.assertEqual(body.count('data-tool='), len(CRAWLERS))
        self.assertEqual(body.count('data-rival='), len(CRAWLERS))
        reference = next(tool for tool in CRAWLERS if tool.name == 'Screaming Frog SEO Spider')
        cap = re.search(r'\d+', reference.free)[0]
        answer = re.search(r'<p id="measured-answer">(.*?)</p>', body, re.S)[1]
        self.assertIn(f'{cap} URLs per free crawl', answer)
        for phrase in ('desktop crawl', 'cloud audit', 'continuous monitor'):
            self.assertIn(phrase, answer)
        for value in (body, page['desc'], *(answer for _, answer in page['faq'])):
            self.assertNotRegex(value, '[\u2013\u2014]')

    def test_structured_data_matches_visible_answers_and_count(self):
        page = self.page()
        with tempfile.TemporaryDirectory() as directory:
            with patch.object(render, "SITE", Path(directory)):
                output = sf_alternatives.sf_alternatives().read_text(encoding="utf-8")
        schemas = [json.loads(block) for block in
                   re.findall(r'<script type="application/ld\+json">(.*?)</script>', output, re.S)]
        faq = next(block for block in schemas if block.get("@type") == "FAQPage")
        self.assertEqual([(item["name"], item["acceptedAnswer"]["text"]) for item in faq["mainEntity"]],
                         [(brand_text(q), brand_text(a)) for q, a in page["faq"]])
        article = next(block for block in schemas if "headline" in block)
        self.assertEqual(article["description"], brand_text(page["desc"]))
        self.assertEqual(output.count('data-tool='), len(CRAWLERS))
        self.assertEqual(len(faq['mainEntity']), len(page['faq']))
        for question, answer in page['faq']:
            self.assertIn(f'<h3>{brand_text(question)}</h3>', output)
            self.assertIn(brand_text(answer), html.unescape(output))

    def test_counts_and_names_follow_added_data(self):
        from dataclasses import replace

        extra = replace(CRAWLERS[0], name='Test tool', annual=None)
        with patch.object(sf_alternatives, 'CRAWLERS', (*CRAWLERS, extra)):
            body = self.page()['body']
        self.assertIn('<th scope="row">Test tool</th>', body)
        self.assertIn('<h2>Test tool</h2>', body)
        self.assertEqual(body.count('data-tool='), len(CRAWLERS) + 1)
        self.assertEqual(body.count('data-rival='), len(CRAWLERS) + 1)


if __name__ == "__main__":
    unittest.main()
