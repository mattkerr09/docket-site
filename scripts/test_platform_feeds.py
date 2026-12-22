#!/usr/bin/env python3
"""A Mac release and a Windows release go out on their own, and no installed copy loses its update."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

import platform_feeds as feeds
import render


def manifest(version, *platforms):
    return {"version": version, "notes": f"Check Engine SEO {version}", "pub_date": "2026-12-22T00:00:00Z",
            "platforms": {p: {"signature": f"{p} {version}", "url": f"https://example.com/{version}/{p}"} for p in platforms}}


MACS, WINDOWS = ("darwin-aarch64", "darwin-x86_64"), ("windows-x86_64",)


class PlatformFeeds(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.site = Path(folder.name)
        feeds.write(manifest("1.3.177", *MACS, *WINDOWS), self.site)

    def versions(self):
        return [json.loads((self.site / name).read_text())["version"] for name in (feeds.SHARED, *feeds.FEEDS.values())]

    def test_a_release_for_both_moves_every_file(self):
        self.assertEqual(self.versions(), ["1.3.177"] * 3)
        self.assertEqual(feeds.problems(self.site), [])
        self.assertEqual(list(json.loads((self.site / "updater-windows.json").read_text())["platforms"]), list(WINDOWS))
        self.assertEqual(list(json.loads((self.site / "updater-darwin.json").read_text())["platforms"]), list(MACS))

    def test_one_system_moves_alone_and_the_shared_file_follows_when_both_have_it(self):
        for platforms, after in ((MACS, ["1.3.177", "1.3.178", "1.3.177"]), (WINDOWS, ["1.3.178"] * 3)):
            feeds.write(manifest("1.3.178", *platforms), self.site)
            self.assertEqual(self.versions(), after)
            self.assertEqual(feeds.problems(self.site), [])
        shared = json.loads((self.site / feeds.SHARED).read_text())
        self.assertEqual(shared, dict(manifest("1.3.178", *WINDOWS, *MACS)))

    def test_the_shared_file_moves_when_windows_catches_up_part_of_the_way(self):
        for version, platforms in (("1.3.178", MACS), ("1.3.179", MACS), ("1.3.178", WINDOWS)):
            feeds.write(manifest(version, *platforms), self.site)
        self.assertEqual(self.versions(), ["1.3.178", "1.3.179", "1.3.178"])
        self.assertEqual(feeds.problems(self.site), [])
        shared = json.loads((self.site / feeds.SHARED).read_text())["platforms"]
        self.assertIn("/1.3.179/", shared["darwin-aarch64"]["url"])
        self.assertIn("/1.3.178/", shared["windows-x86_64"]["url"])

    def test_a_shared_file_left_behind_both_systems_is_refused(self):
        old = (self.site / feeds.SHARED).read_text()
        feeds.write(manifest("1.3.178", *MACS, *WINDOWS), self.site)
        (self.site / feeds.SHARED).write_text(old)
        self.assertIn("both systems have 1.3.178", "; ".join(feeds.problems(self.site)))

    def test_each_way_to_strand_a_copy_is_named(self):
        for name, data, said in (
                (feeds.SHARED, manifest("1.3.177", *MACS), "has no windows entry"),
                (feeds.SHARED, manifest("1.3.178", *MACS, *WINDOWS), "behind updater.json"),
                ("updater-windows.json", manifest("1.3.177", *MACS), "must list windows builds and nothing else"),
                ("updater-darwin.json", manifest("1.3.177", "darwin-aarch64"), "point at different files")):
            path = self.site / name
            good = path.read_text()
            path.write_text(json.dumps(data))
            self.assertIn(said, "; ".join(feeds.problems(self.site)), name)
            path.write_text(good)
        (self.site / "updater-darwin.json").unlink()
        self.assertIn("can't be read", feeds.problems(self.site)[0])

    def test_the_files_the_site_serves(self):
        self.assertEqual(feeds.problems(), [])
        windows = json.loads((feeds.SITE / "updater-windows.json").read_text())
        self.assertEqual(windows["platforms"]["windows-x86_64"]["url"], render.WIN_SETUP)


if __name__ == "__main__":
    unittest.main()
