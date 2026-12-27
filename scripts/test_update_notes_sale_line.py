#!/usr/bin/env python3
"""The update notes up to 1.3.180 open with the sale line, once, and drop it when the sale ends. Later ones carry no price."""
from datetime import datetime, timezone
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import build
import platform_feeds
from offer_clock import snapshot

FREE = "**Check Engine is free to try: run a full audit.**\n\nWhat changed."
LINE = "50% off, only $19.50 until December 24"


class UpdateNotesSaleLine(unittest.TestCase):
    def notes(self, start, offer, version="1.3.175"):
        with TemporaryDirectory() as tmp, patch.dict(build.OFFER, offer):
            path = Path(tmp) / "updater.json"
            path.write_text(json.dumps({"version": version, "notes": start}, indent=2) + "\n")
            build.sale_line_in_update_notes(path)
            build.sale_line_in_update_notes(path)
            return json.loads(path.read_text())["notes"]

    def test_the_line_is_the_one_on_every_page(self):
        old = "**Check Engine is only $19.50 until December 24, paid once.** [Buy Check Engine](https://example.com)\n\n"
        for before in ("", old, f"**{LINE}.** [Buy Check Engine](https://example.com)\n\n"):
            said = self.notes("Check Engine SEO 1.3.175\n\n" + before + FREE, {"sale": {"code": "HOLIDAY"}, "text": LINE + "."})
            self.assertTrue(said.startswith(f"Check Engine SEO 1.3.175\n\n**{LINE}.** [Buy Check Engine]("), said)
            self.assertEqual(said.count("$19.50"), 1)
            self.assertTrue(said.endswith(FREE))
            self.assertEqual(self.notes(said, {"sale": False}), "Check Engine SEO 1.3.175\n\n" + FREE)

    def test_from_1_3_181_on_the_notes_carry_no_price(self):
        sale = snapshot(datetime(2026, 12, 27, 5, 0, 1, tzinfo=timezone.utc))
        start = "Check Engine SEO 1.3.181\n\n"
        for before in ("", "**33% off, only $26.13 until January 31.** [Buy Check Engine](https://example.com)\n\n"):
            for version in ("1.3.181", "1.3.200", "1.4.0"):
                self.assertEqual(self.notes(start + before + FREE, sale, version), start + FREE)
        self.assertIn("33% off, only $26.13", self.notes(start + FREE, sale, "1.3.180"))

    def test_each_sale_date_changes_only_the_notes_of_the_live_feed(self):
        live = json.loads((build.SITE / "updater.json").read_text(encoding="utf-8"))
        if platform_feeds.version_key(live["version"]) > build.LAST_NOTES_WITH_A_PRICE:
            self.assertNotIn("% off, only $", live["notes"])
            return
        title, _, rest = live["notes"].partition("\n\n")
        for moment, line in ((datetime(2026, 12, 25, 5, 0, 1, tzinfo=timezone.utc), "33% off, only $26.13 until January 31"),
                             (datetime(2027, 2, 1, 5, 0, 1, tzinfo=timezone.utc), "")):
            with TemporaryDirectory() as tmp, patch.dict(build.OFFER, snapshot(moment)):
                path = Path(tmp) / "updater.json"
                path.write_bytes((build.SITE / "updater.json").read_bytes())
                build.sale_line_in_update_notes(path)
                after = json.loads(path.read_text(encoding="utf-8"))
            self.assertEqual({k: v for k, v in after.items() if k != "notes"}, {k: v for k, v in live.items() if k != "notes"})
            self.assertEqual(after["notes"].count("% off, only $"), 1 if line else 0)
            self.assertNotIn("$19.50", after["notes"])
            if line:
                self.assertTrue(after["notes"].startswith(f"{title}\n\n**{line}.** [Buy Check Engine]("))


if __name__ == "__main__":
    unittest.main()
