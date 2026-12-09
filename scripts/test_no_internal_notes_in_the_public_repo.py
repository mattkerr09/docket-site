#!/usr/bin/env python3
"""Check tracked files for internal notes before they reach the public repo."""

import os
from pathlib import Path
import subprocess
import unittest


ROOT = Path(__file__).resolve().parent.parent
MARKDOWN_ALLOWED = {
    # Public documentation for the GitHub Action defined in action.yml.
    "ACTION.md",
    "README.md",
    "CHANGELOG.md",
    # The audit report page reads this sample to check the score it quotes.
    "data/real-questions-2026-11-11/audit.md",
    # Public documentation for the AI crawler checker worker.
    "workers/ai-crawler-check/README.md",
}
MARKERS = (
    b"~/ops",
    b"/Users/matthewkerr",
    b"kerr-ops",
    b"launch/ORG",
    b"the CEO chat",
    b"Codex job",
)


class PublicRepoTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        tracked = subprocess.check_output(["git", "ls-files", "-z"], cwd=ROOT)
        cls.paths = [os.fsdecode(path) for path in tracked.split(b"\0") if path]

    def test_allowed_paths(self):
        offenders = [
            path for path in self.paths
            if path.startswith("docs/") or (
                path.lower().endswith(".md")
                and Path(path).name.lower() != "license.md"
                and path not in MARKDOWN_ALLOWED
            )
        ]
        self.assertFalse(offenders, "Unexpected tracked files:\n" + "\n".join(offenders))

    def test_internal_markers(self):
        # Existing hits elsewhere are tracked for a follow-up.
        hits = []
        for path in self.paths:
            if not path.startswith(("docs/", "data/real-questions-2026-11-11/")):
                continue
            file = ROOT / path
            if file.is_symlink() or not file.is_file():
                continue
            if file.name.startswith(".env") or file.suffix == ".env" or file.name == ".dev.vars":
                continue
            for number, line in enumerate(file.read_bytes().split(b"\n"), 1):
                for marker in MARKERS:
                    if marker in line:
                        hits.append(f"{path}:{number}: {marker.decode('ascii')}")
        self.assertFalse(hits, "Internal markers in tracked files:\n" + "\n".join(hits))


if __name__ == "__main__":
    unittest.main()
