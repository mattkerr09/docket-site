#!/usr/bin/env python3
"""Exercise only the start of deploy.sh in a disposable repo and linked worktree."""
import os
import shutil
import subprocess
import tempfile
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
GUARD = SCRIPTS / "deploy_main_guard.sh"


def main():
    with tempfile.TemporaryDirectory() as tmp:
        repo = Path(tmp) / "main checkout"
        worktree = Path(tmp) / "detached checkout"
        env = {"PATH": os.environ["PATH"], "HOME": tmp, "TMPDIR": tmp, "GIT_CONFIG_NOSYSTEM": "1"}

        def git(root, *args):
            return subprocess.check_output(["git", *args], cwd=root, env=env, text=True).strip()

        repo.mkdir()
        git(repo, "init", "-q", "-b", "main")
        git(repo, "config", "user.name", "Test")
        git(repo, "config", "user.email", "test@example.invalid")
        git(repo, "commit", "-qm", "base", "--allow-empty")
        base = git(repo, "rev-parse", "HEAD")
        git(repo, "worktree", "add", "-q", "--detach", str(worktree))
        git(worktree, "commit", "-qm", "candidate", "--allow-empty")
        candidate = git(worktree, "rev-parse", "HEAD")

        # Replace everything from Python setup onward with a marker. Only shell
        # options, changing directory and the guard may precede that marker.
        deploy = (SCRIPTS / "deploy.sh").read_text()
        prefix, boundary, _ = deploy.partition('\nPY="${PYTHON:-python3}"')
        assert boundary, "could not isolate deploy.sh startup"
        commands = [s.strip() for s in prefix.splitlines() if s.strip() and not s.lstrip().startswith("#")]
        setup = ["set -euo pipefail", 'cd "$(dirname "$0")/.."']
        guarded = setup + ["bash scripts/deploy_main_guard.sh"]
        assert commands in (setup, guarded), f"unexpected step before Python setup: {commands}"

        def startup(root):
            scripts = root / "scripts"
            scripts.mkdir(exist_ok=True)
            if GUARD.exists():
                shutil.copyfile(GUARD, scripts / GUARD.name)
            return subprocess.run(
                ["bash", "-c", prefix + "\necho reached-python", str(scripts / "deploy.sh")],
                cwd=repo, env=env, capture_output=True, text=True,
            )

        def refused(head, local_main):
            result = startup(worktree)
            assert result.returncode != 0 and not result.stdout, (
                f"main {local_main}, HEAD {head}: exit {result.returncode}, stdout {result.stdout!r}"
            )
            assert len(result.stderr.splitlines()) == 1, result
            assert f"main {local_main}" in result.stderr and f"HEAD {head}" in result.stderr, result
            assert f"git -C ~/Projects/docket-site merge --ff-only {head}" in result.stderr, result

        def passes(root):
            result = startup(root)
            assert (result.returncode, result.stdout, result.stderr) == (0, "reached-python\n", ""), result

        refused(candidate, base)
        assert commands == guarded, "the main guard must be the first step after cd"
        passes(repo)
        git(repo, "merge", "-q", "--ff-only", candidate)
        passes(worktree)
        git(repo, "commit", "-qm", "newer main", "--allow-empty")
        refused(candidate, git(repo, "rev-parse", "HEAD"))
        git(repo, "branch", "-m", "other")
        git(worktree, "tag", "main", candidate)
        refused(candidate, "missing")
    print("Deploy main guard passed before Python setup with main behind, equal, ahead and missing")


if __name__ == "__main__":
    main()
