#!/usr/bin/env python3
"""A publish stops when an update file names a version nobody did a buyer's whole job on. Run by deploy.sh every time.

    python3 scripts/test_feed_guard.py
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path

GUARD = Path(__file__).resolve().parent / "feed_guard.sh"
NAMES = ("updater.json", "updater-darwin.json", "updater-windows.json")
# Stands in for the shared gate: says no as soon as one of the files it is given names 9.9.9, and shows what it was given.
GATE = """import sys
files = [sys.argv[i + 1] for i, word in enumerate(sys.argv) if word == "--feed"]
print(sys.argv[1:3], [f.rsplit("/", 1)[1] for f in files])
sys.exit(any("9.9.9" in open(f).read() for f in files))
"""


def main() -> int:
    with tempfile.TemporaryDirectory() as tmp:
        home, repo = Path(tmp) / "home", Path(tmp) / "a repo"
        (home / "ops/bin").mkdir(parents=True)
        repo.mkdir()
        gate = home / "ops/bin/feed-gate.py"
        gate.write_text(GATE)
        env = {**os.environ, "HOME": str(home), "GIT_CONFIG_GLOBAL": "/dev/null"}

        def git(*args):
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args], cwd=repo, env=env,
                           check=True, capture_output=True)

        def publish(branch="tmp:"):
            # The same shell options as deploy.sh, and a line after the guard that stands for the push.
            return subprocess.run(["bash", "-euo", "pipefail", "-c",
                                   f'source "{GUARD}"; buyer_job_guard "{branch}" || exit 1; echo PUSHED'],
                                  cwd=repo, env=env, capture_output=True, text=True)

        def commit(**versions):
            for name in NAMES:
                (repo / name).write_text('{"version": "%s"}' % versions.get(name.split(".")[0].replace("-", "_"), "1.0.0"))
            git("add", *NAMES)
            git("commit", "-qm", "x", "--allow-empty")
            git("branch", "-f", "tmp")

        git("init", "-q", "-b", "main")
        commit()
        same = publish()
        assert same.returncode == 0 and "PUSHED" in same.stdout, same
        assert "['passed', 'check-engine']" in same.stdout and str(list(NAMES)) in same.stdout, same.stdout
        for one in ("updater", "updater_darwin", "updater_windows"):
            commit(**{one: "9.9.9"})
            stopped = publish()
            assert stopped.returncode == 1 and "PUSHED" not in stopped.stdout, (one, stopped)
        # The commit counts, not the folder: a good file left in the folder must not hide a bad one in the commit.
        for name in NAMES:
            (repo / name).write_text('{"version": "1.0.0"}')
        assert "PUSHED" not in publish().stdout
        commit()
        assert "PUSHED" in publish().stdout
        gate.unlink()
        assert "PUSHED" not in publish().stdout, "without the gate nothing may go out"
        gate.write_text(GATE)
        git("rm", "-q", "updater-windows.json")
        git("commit", "-qm", "y")
        git("branch", "-f", "tmp")
        assert "PUSHED" not in publish().stdout, "a missing update file must stop the publish"

    deploy = (GUARD.parent / "deploy.sh").read_text()
    order = ['buyer_job_guard "HEAD:site/" || exit 1', "git push -q origin main", "stage_updates_mirror.py --publish gh-pages-tmp",
             'buyer_job_guard "gh-pages-tmp:" || exit 1', "git push -qf origin gh-pages-tmp:gh-pages"]
    places = [deploy.index(step) for step in order]
    assert places == sorted(places) and deploy.count("gh-pages-tmp:gh-pages") == 1, "the guard must run right before the push"
    print("FEED GUARD ok: a version nobody walked stops the publish, read from the commit that goes out, before both pushes")
    return 0


if __name__ == "__main__":
    sys.exit(main())
