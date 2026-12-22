#!/usr/bin/env python3
"""The update notes open with the sale line exactly as every page says it, once, and drop it when the sale ends."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import build

FREE = "**Check Engine is free to try: run a full audit.**\n\nWhat changed."
LINE = "50% off, only $19.50 until December 24"


class UpdateNotesSaleLine(unittest.TestCase):
    def notes(self, start, offer):
        with TemporaryDirectory() as tmp, patch.dict(build.OFFER, offer):
            path = Path(tmp) / "updater.json"
            path.write_text(json.dumps({"version": "1.3.175", "notes": start}, indent=2) + "\n")
            build.sale_line_in_update_notes(path)
            build.sale_line_in_update_notes(path)
            return json.loads(path.read_text())["notes"]

    def test_the_line_is_the_one_on_every_page(self):
        old = "**Check Engine is only $19.50 until December 24, paid once.** [Buy Check Engine](https://example.com)\n\n"
        for before in ("", old, f"**{LINE}.** [Buy Check Engine](https://example.com)\n\n"):
            said = self.notes("Check Engine SEO 1.3.175\n\n" + before + FREE, {"sale": True, "text": LINE + "."})
            self.assertTrue(said.startswith(f"Check Engine SEO 1.3.175\n\n**{LINE}.** [Buy Check Engine]("), said)
            self.assertEqual(said.count("$19.50"), 1)
            self.assertTrue(said.endswith(FREE))
            self.assertEqual(self.notes(said, {"sale": False}), "Check Engine SEO 1.3.175\n\n" + FREE)


if __name__ == "__main__":
    unittest.main()
