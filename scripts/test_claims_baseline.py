#!/usr/bin/env python3
"""Fact sets built at import time are dated by their recorded wording fingerprint, and a changed wording is an edit today.

Before this, sf-alternatives, wl-tools and wordpress-compared (built from best_compared_sources.py) had no revision the gate
could read, so it called them "edited today" on every day after their read date and refused every deploy.
"""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import brand, render, build  # noqa: E401,F401
sys.path.insert(1, str(HERE / "articles"))
import comparisons as C  # noqa: E402
import verify_competitive_claims as V  # noqa: E402

KEYS = ("sf-alternatives", "wl-tools", "wordpress-compared")


def _read_baseline():
    return json.loads(V.WORDING_BASELINE.read_text(encoding="utf-8"))


class Baseline(unittest.TestCase):
    def test_unchanged_wording_keeps_its_recorded_day(self):
        baseline = _read_baseline()
        today = date.today()
        edits, _, _ = V._facts_last_edited(C.VERIFIED, C.DATA_CLAIM_SETS)
        for key in KEYS:
            recorded_day = baseline[key]["day"]
            parsed_day = date.fromisoformat(recorded_day)
            self.assertEqual(parsed_day.isoformat(), recorded_day, key)
            self.assertLessEqual(parsed_day, today, key)
            self.assertEqual(edits[key], recorded_day, key)

    def test_changed_wording_is_an_edit_today(self):
        changed = {k: list(v) for k, v in C.VERIFIED.items()}
        changed["wl-tools"][0] = (changed["wl-tools"][0][0] + " and one more claim", changed["wl-tools"][0][1])
        edits, _, _ = V._facts_last_edited(changed, C.DATA_CLAIM_SETS)
        self.assertEqual(edits["wl-tools"], date.today().isoformat())
        self.assertEqual(edits["sf-alternatives"], _read_baseline()["sf-alternatives"]["day"])

    def test_a_set_missing_from_the_baseline_is_still_an_edit_today(self):
        with mock.patch.object(V, "WORDING_BASELINE", Path("/nonexistent/claims-wording-baseline.json")):
            edits, _, _ = V._facts_last_edited(C.VERIFIED, C.DATA_CLAIM_SETS)
        self.assertEqual(edits["wordpress-compared"], date.today().isoformat())

    def test_unchanged_wording_uses_the_day_from_a_replacement_baseline(self):
        baseline = _read_baseline()
        key = "sf-alternatives"
        recorded_day = date.fromisoformat(baseline[key]["day"])
        altered_day = (recorded_day - timedelta(days=1)).isoformat()
        baseline[key]["day"] = altered_day
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / V.WORDING_BASELINE.name
            path.write_text(json.dumps(baseline), encoding="utf-8")
            with mock.patch.object(V, "WORDING_BASELINE", path):
                edits, _, _ = V._facts_last_edited(C.VERIFIED, C.DATA_CLAIM_SETS)
        self.assertEqual(edits[key], altered_day)


if __name__ == "__main__":
    unittest.main()
