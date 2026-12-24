#!/usr/bin/env python3
"""Offline regressions for the Ahrefs comparison's prices, sources and limits."""
from __future__ import annotations

import csv
import html
from pathlib import Path
import re
import sys
import unittest
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / 'articles')]
import ahrefs_first_screen as A
import comparisons as C
import render


class AhrefsComparisonTests(unittest.TestCase):
    def page(self):
        with patch.object(A, "render", side_effect=lambda **kwargs: kwargs):
            return A.build()

    def test_lite_entry_price_and_matching_read_dates(self):
        body = self.page()["body"]
        with (HERE.parent / "data" / "competitors.csv").open() as fh:
            rival = next(row for row in csv.DictReader(fh) if row["slug"] == "ahrefs-site-audit")
        tier = C._AH['site_audit_entry_plan']
        self.assertEqual(A.PLANS_READ[0][0], tier)
        self.assertEqual(int(C._AH_LO), C._AH_PRICE[tier])
        self.assertEqual(int(rival['annual_low']), 12 * C._AH_PRICE[tier])
        # The printed price date is held at 22 November on purpose (the note in the csv row says why); the row's note
        # must still record the re-read of the data file's own day.
        self.assertGreaterEqual(rival['price_checked'], '2026-11-22')
        self.assertIn(f"Re-read {C._AH['read']} in a real browser", rival['annual_basis'])
        self.assertTrue(rival['price_source'].startswith('https://ahrefs.com/'))
        self.assertEqual(C.CHECKED_HUMAN['ahrefs'], C._human_date(C.CHECKED_ISO['ahrefs']))
        self.assertIn(f"own pages on {A.READ}.", body)
        self.assertIn(f"lists {tier} at ${C._AH_PRICE[tier]:.2f} a month", body)
        self.assertNotRegex(body, r"Starter (?:includes|gives|offers) Site Audit")

    def test_plan_table_keeps_both_limits_and_computes_year_costs(self):
        table = self.page()['body'].split('<caption>Ahrefs monthly prices and Site Audit limits</caption>')[1].split('</table>')[0]
        for tier, monthly in C._AH_PRICE.items():
            saved = C.F.credits_for(tier).replace(',', '')
            credits = int(float(saved[:-1]) * 1_000_000) if saved.endswith('M') else int(saved)
            expected = (f'<th scope="row">{tier}</th><td>${monthly:.2f} a month</td>'
                        f'<td>{credits:,}</td><td>{C.F.max_pages_for(tier)}</td>')
            self.assertIn(expected, table)
            legacy = C._credit_rows().split(f"Ahrefs {tier}</th>", 1)[1].split("</tr>", 1)[0]
            self.assertIn(f"${monthly * 12:,}", legacy)
        self.assertNotIn('price per 1,000', table)
        self.assertGreaterEqual(C._months_past_docket(C._SEOPT_LO), 1)

    def test_one_decision_table_and_free_version_proof(self):
        page = self.page()
        body = page['body']
        self.assertEqual(body.count('<table'), 3)
        self.assertLess(body.index('What you pay over time'), body.index('<h2'))
        self.assertEqual(body.count('<caption>Ahrefs monthly prices and Site Audit limits</caption>'), 1)
        sheet = body.split('<h2>Repeat-crawl worksheet</h2>')[1].split('<h2>')[0]
        self.assertIn(A.READ, sheet)
        self.assertIn(render._human_date(C._AH['read']), sheet)
        rows = re.findall(r'<tr><th scope="row">.*?</th>(.*?)</tr>', sheet)
        self.assertEqual(len(rows), 4)
        totals = []
        for row in rows:
            pages, sites, runs, total = [int(n.replace(',', '')) for n in re.findall(r'<td>([\d,]+)</td>', row)]
            self.assertEqual(pages * sites * runs, total)
            totals.append(total)
        self.assertEqual(totals[2], A.PLANS_READ[0][2])
        self.assertGreater(totals[3], A.PLANS_READ[0][2])
        self.assertLess(body.index('What spends an Ahrefs Site Audit crawl credit?'), body.index('Read both paid crawl limits</h2>'))
        allowance = C._AH['credit_rules']['free_credits_per_verified_project_per_month']
        self.assertIn(f'{allowance:,} crawl credits per verified project per month', page['faq'][0][1])
        self.assertIn('Our arithmetic.', body)
        self.assertIn('the full plan and report exports need a license', body.lower())
        self.assertIn('/assets/vs-docket-run.webp', body)

    def test_honest_docket_limits_stay_visible(self):
        body = ' '.join(self.page()['body'].split())
        for wording in ('on your computer', 'only while the app is open', 'the computer is awake',
                        'a backlink index, a keyword index, rank tracking and shared team workspaces', 'Those are not part of Check Engine',
                        'If every one of those pages were an internal HTML page returning 200'):
            self.assertIn(wording, body)
        self.assertIn('Mac and 64-bit Windows', C.CTA_LINK_EXPERIMENT)

    def test_boost_prices_and_bulk_exports_have_dated_sources(self):
        body = ' '.join(self.page()['body'].split())
        for (seats, price), (tier, *_) in zip(A.EXTRA_SEATS, A.PLANS_READ):
            self.assertRegex(body, rf'{seats} (?:extra users )?on {tier} at \${price:.2f}')
        self.assertIn('using Site Audit to collect and export URLs', body)
        self.assertIn('Pick CSV if you want to work through findings in a spreadsheet', body)
        notes = re.findall(r'<p class="verified-note">.*?</p>', body)
        for wording, source in C.VERIFIED['ahrefs']:
            self.assertTrue(source.startswith('https://'), wording)
            self.assertTrue(any(source in note and A.READ in note for note in notes), wording)
        self.assertIn('No separate Content Audit tool was listed', body)

    def test_offer_uses_site_constants_and_changes_after_sale(self):
        for opened in (True, False):
            with self.subTest(opened=opened), patch.object(render, 'FOUNDING_OPEN', opened), \
                    patch.object(A, 'PRICE_COMPACT', render.PRICE_COMPACT), \
                    patch.object(A, 'CTA_LINK_EXPERIMENT', ''):
                page = self.page()
                offer = render.price_sentence()
                self.assertIn(offer, page['body'])
                self.assertEqual(render.SALE_NAME in page['body'], opened)
                self.assertNotIn(render.SALE_NAME, str(page['faq']))
                self.assertNotRegex(html.unescape(page['body']), r'[—–]')


if __name__ == '__main__':
    unittest.main()
