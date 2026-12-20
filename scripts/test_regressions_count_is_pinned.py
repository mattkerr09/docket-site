#!/usr/bin/env python3
"""Check the regression count, stale diagnostics, and published readers."""
from __future__ import annotations

import contextlib
import hashlib
import io
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import app_path
import collect_regressions
import facts
import verify_derived_data


class RegressionsCount(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.app = self.root / "app"
        tests = self.app / "tests"
        tests.mkdir(parents=True)
        (tests / "test_a.py").write_text("# The bug was a false positive.\n")
        (tests / "test_b.py").write_text("# A general test.\n")
        self.output = self.root / "data" / "regressions.json"
        self.output.parent.mkdir()

    def test_collection_records_sorted_counts_and_pins_pytest(self):
        proc = subprocess.CompletedProcess([], 0, "tests/test_b.py: 3\ntests/test_a.py: 2\n")
        with mock.patch.object(app_path, "find", return_value=self.app), \
                mock.patch.object(collect_regressions, "OUT", self.output), \
                mock.patch.dict("os.environ", {
                    "PATH": "/test/bin",
                    "HOME": str(self.root),
                    "PYTEST_ADDOPTS": "-k test_a",
                    "PYTHONHASHSEED": "42",
                }), \
                mock.patch.object(collect_regressions.subprocess, "run", return_value=proc) as run, \
                contextlib.redirect_stdout(io.StringIO()):
            collect_regressions.main()

        data = json.loads(self.output.read_text())
        hashed = "sha256:" + hashlib.sha256(b"test_b.py").hexdigest()[:16]
        self.assertEqual(data["files"], ["test_a.py"])
        self.assertEqual(list(data["tests_by_file"].items()), [(hashed, 3), ("test_a.py", 2)])
        self.assertEqual(data["tests_total"], sum(data["tests_by_file"].values()))
        run.assert_called_once()
        argv, = run.call_args.args
        self.assertEqual(argv, [sys.executable, "-m", "pytest", "--collect-only", "-q",
                                "-p", "no:cacheprovider"])
        self.assertEqual(run.call_args.kwargs["cwd"], self.app)
        self.assertEqual(run.call_args.kwargs["env"], {
            "PATH": "/test/bin", "HOME": str(self.root), "PYTHONHASHSEED": "0",
        })

    def test_mismatched_sum_stops_collection_before_writing(self):
        proc = subprocess.CompletedProcess(
            [], 0, "tests/test_a.py: 2\ntests/test_b.py: 3\ntests/other/test_a.py: 1\n")
        with mock.patch.object(app_path, "find", return_value=self.app), \
                mock.patch.object(collect_regressions, "OUT", self.output), \
                mock.patch.object(collect_regressions.subprocess, "run", return_value=proc), \
                self.assertRaisesRegex(SystemExit, "per-file counts do not add up"):
            collect_regressions.main()
        self.assertFalse(self.output.exists())

    def test_hash_collision_stops_collection_before_writing(self):
        (self.app / "tests" / "test_c.py").write_text("# A general test.\n")
        counts = {"tests/test_a.py": 2, "tests/test_b.py": 3, "tests/test_c.py": 1}
        with mock.patch.object(app_path, "find", return_value=self.app), \
                mock.patch.object(collect_regressions, "OUT", self.output), \
                mock.patch.object(collect_regressions, "_collected", return_value=counts), \
                mock.patch.object(collect_regressions, "hashed_test_name",
                                  return_value="sha256:0000000000000000"), \
                self.assertRaisesRegex(SystemExit, "hash collision") as error:
            collect_regressions.main()

        self.assertNotIn("test_b.py", str(error.exception))
        self.assertNotIn("test_c.py", str(error.exception))
        self.assertFalse(self.output.exists())

    def test_verifier_prints_changed_counts_and_restores_original(self):
        hashed = collect_regressions.hashed_test_name("test_b.py")
        missing = collect_regressions.hashed_test_name("test_missing.py")
        before = json.dumps({"tests_by_file": {
            "test_a.py": 2, hashed: 3, missing: 2, "test_removed.py": 1,
        }}) + "\n"

        def regenerate(*args, **kwargs):
            self.output.write_text(json.dumps({"tests_by_file": {
                "test_a.py": 4, hashed: 5, "test_added.py": 1,
            }}))
            return subprocess.CompletedProcess([], 0)

        for available in (True, False):
            with self.subTest(app_available=available):
                self.output.write_text(before)
                out = io.StringIO()
                with mock.patch.object(verify_derived_data, "ROOT", self.root), \
                        mock.patch.object(verify_derived_data, "DERIVED", [
                            ("collect_regressions.py", "data/regressions.json"),
                        ]), \
                        mock.patch.object(verify_derived_data, "APP_CHECKS", []), \
                        mock.patch.object(app_path, "find", return_value=self.app,
                                          side_effect=None if available else FileNotFoundError), \
                        mock.patch.object(verify_derived_data.subprocess, "run",
                                          side_effect=regenerate), \
                        mock.patch.object(sys, "argv", ["verify_derived_data.py"]), \
                        contextlib.redirect_stdout(out):
                    code = verify_derived_data.main()

                self.assertEqual(code, 1)
                self.assertEqual(self.output.read_bytes(), before.encode())
                name = "test_b.py" if available else hashed
                lines = out.getvalue().splitlines()
                self.assertEqual(
                    lines[0],
                    "STALE  data/regressions.json — regenerate it:  python3 scripts/collect_regressions.py",
                )
                self.assertCountEqual(lines[1:6], [
                    f"  tests/{name}: 3 -> 5",
                    f"  tests/{missing}: 2 -> absent",
                    "  tests/test_a.py: 2 -> 4",
                    "  tests/test_added.py: absent -> 1",
                    "  tests/test_removed.py: 1 -> absent",
                ])

    def test_published_per_file_counts_only_name_already_public_files(self):
        data = json.loads(collect_regressions.OUT.read_text())
        public_names = set(data["files"])
        counts = data["tests_by_file"]
        self.assertEqual(data["tests_total"], 11601)
        self.assertEqual(data["test_files"], 768)
        self.assertEqual(data["files_pinning_a_past_mistake"], 199)
        self.assertEqual(len(counts), data["test_files"])
        self.assertEqual(len(public_names), data["files_pinning_a_past_mistake"])
        self.assertEqual(counts.keys() & public_names, public_names)
        self.assertEqual(sum(counts.values()), data["tests_total"])
        for key in counts.keys() - public_names:
            self.assertRegex(key, r"^sha256:[0-9a-f]{16}$")

    def test_published_readers_return_the_same_values_with_per_file_counts(self):
        data = {"test_files": 2, "files_pinning_a_past_mistake": 1, "pct": 50.0, "tests_total": 5}
        readers = (facts.test_files, facts.regression_files, facts.regression_pct, facts.tests_total)
        self.addCleanup(facts.regressions.cache_clear)
        with mock.patch.object(facts, "ROOT", self.root):
            for payload in (data, dict(data, tests_by_file={"test_a.py": 2, "test_b.py": 3})):
                self.output.write_text(json.dumps(payload))
                facts.regressions.cache_clear()
                self.assertEqual(tuple(read() for read in readers), (2, 1, 50.0, 5))


if __name__ == "__main__":
    unittest.main()
