# Deploying the site while app 1.3.170 is held

Written 2026-12-04 by the CEO session, after the Crisp $19 thank-you deploy (commit ceee55e68, live build 23fe785210a9).

## Why a plain `bash scripts/deploy.sh` fails right now

The site describes the released app, 1.3.169 (site/updater.json, 99 checks in data/checks.csv). App main is ahead
(202 checks) and the real `docket-app/dist` holds only 1.3.170 builds, which are held. So with the default app path:

- the catalogue gate compares data/checks.csv (99) with app main (202) and fails;
- the derived-data gate rebuilds data/regressions.json from app main and calls it stale;
- the updater gate finds no 1.3.169 tarball in dist and fails.

## What to do until 1.3.170 ships

1. Make a worktree of docket-app at 643c8f7 (the 1.3.169 release commit) outside the repo, and symlink its
   `ui/node_modules` to the real one.
2. Download the release v1.3.169 updater files from mattkerr09/docket-site (both `.app.tar.gz` files, their `.sig`
   files and SHA256SUMS) into that worktree's `dist/`, and check the sums.
3. Deploy with `DOCKET_APP=<that worktree> bash scripts/deploy.sh "<message>"`.
4. Afterwards unlink the node_modules symlink first, then `git -C ~/Projects/docket-app worktree remove --force <path>`.

data/regressions.json now comes from 1.3.169 too (6387 tests, commit 56c763e44), so it matches data/checks.csv.

## When 1.3.170 ships

Regenerate data/checks.csv and data/regressions.json from the new release in the same commit as the updater.json
bump, then the default app path works again and this note can go.
