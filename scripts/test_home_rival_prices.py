#!/usr/bin/env python3
"""The home page's price table: open, dated, sourced, and the same figures as the shared price file."""
from __future__ import annotations

import csv
from pathlib import Path
import re
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT / "scripts"), str(ROOT / "scripts/articles")]
import home  # noqa: E402

HTML = (ROOT / "site/index.html").read_text(encoding="utf-8")
SECTION = HTML.split('id="compare"', 1)[1].split("</section>", 1)[0]
TABLE = re.search(r'<table class="cmp prices".*?</table>', SECTION, re.S)[0]


def money(text: str) -> list[int]:
    return [int(n.replace(",", "")) for n in re.findall(r"\$([\d,]+)", text)]


class RivalPrices(unittest.TestCase):
    def test_the_table_is_open_and_our_row_comes_first(self):
        self.assertLess(SECTION.index(TABLE), SECTION.index("<details"))
        names = [name.strip() for name in re.findall(r'<th scope="row">([^<]+)', TABLE)]
        self.assertEqual(names, ["Check Engine", *(row[0] for row in home.RIVAL_PRICES)])
        self.assertIn('data-checkout-price="checkengine"', TABLE)
        self.assertIn("All your sites.", TABLE)
        self.assertIn("Nothing more to pay", TABLE)

    def test_each_price_matches_the_shared_file_and_its_year(self):
        with (ROOT / "data/competitors.csv").open(encoding="utf-8") as f:
            notes = {row["name"]: row["price_note"] for row in csv.DictReader(f)}
        files = {"Sitebulb": "Sitebulb", "Ahrefs": "Ahrefs Site Audit", "Semrush": "Semrush Site Audit"}
        for name, _, price, lowest in home.RIVAL_PRICES:
            with self.subTest(name):
                self.assertEqual(min(money(price)), lowest)
                self.assertIn(f"<td>{price}</td><td>${lowest * 12:,}</td>", TABLE)
                if name in files:
                    self.assertEqual(money(price), money(notes[files[name]].split("(")[0].split(",")[0]))

    def test_the_date_and_every_source_stand_under_the_table(self):
        under = SECTION.split("</table>", 1)[1].split("</p>", 1)[0]
        self.assertIn(home.PRICES_READ, under)
        for url in (home.SITEBULB_URL, home.AHREFS_URL, home.SEMRUSH_URL, home.AGENCY_URL):
            self.assertIn(f'href="{url}"', under)

    def test_no_rival_price_reaches_the_data_for_search_engines(self):
        data = " ".join(re.findall(r'<script type="application/ld\+json">(.*?)</script>', HTML, re.S))
        for _, _, price, _ in home.RIVAL_PRICES:
            self.assertNotIn(price, data)


if __name__ == "__main__":
    unittest.main()
