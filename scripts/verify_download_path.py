#!/usr/bin/env python3
"""Walk the path a customer walks: the page, the button, the file.

Every release is verified on the machine that built it — checksums against
`dist/`, `gh release download` against the tag, the installed app against its own
`--version`. All of that starts from an artifact somebody already knew was the
right one.

A customer starts somewhere else. They open the site, click a button, and open
what lands in their downloads folder. Nothing checked that path end to end until
it was walked by hand on 2026-08-15, and nothing compares **the file the site
links** against **the checksums the site links** — two things the site itself
offers, which can disagree with each other while every existing gate passes:

  * `verify_release_assets.py` compares the release against `download.json`.
  * `verify_updater.py` compares the manifest against the tarball in `dist/`.
  * `publish_checksums.sh` compares `SHA256SUMS` against `dist/`.

None of them reads a link off the rendered page. A tag that moved, a stale
button, a `SHA256SUMS` left behind from the previous release — each produces a
site that offers a file and a checksum that do not match, and each of those gates
stays green.

Two tiers, for the reason `verify_updater_live.py` gives: the cheap half belongs
in the deploy path, the full download does not.

    python3 scripts/verify_download_path.py           # links resolve, tag agrees
    python3 scripts/verify_download_path.py --full    # downloads and compares

`--full` is what a release should run. The default is what every deploy can
afford.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import re
import sys
import time
import urllib.error
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import own_hosts  # noqa: E402
import facts  # noqa: E402
from stage_updates_mirror import RELEASE  # noqa: E402
SITE = ROOT / "site"
#: Identifies as a robot (the ops convention, CEO 2026-09-29), so the download
#: counter it HEADs never tallies this check as a person.
UA = {"User-Agent": "kerr-ops/1.0 (verify_download_path)"}

RELEASE_ASSET = r'https://github\.com/[^"]*/releases/download/[^"]+'
LINK = re.compile(r'href="(' + RELEASE_ASSET + r')"')
COUNTER = f"https://{own_hosts.HUB}/dl/"
# Both the site's /dl/ links and the forwarder's manual hub link name the
# release in the last, unencoded to= parameter.
WRAPPED_LINK = re.compile(r'href="((?:/dl/\?src=|' + re.escape(COUNTER)
                          + r')[^"]*?[?&]to=(' + RELEASE_ASSET + r'))"')


def fail(message: str) -> int:
    print(f"DOWNLOAD PATH FAIL — {message}", file=sys.stderr)
    return 1


def release_links(markup: str) -> set[str]:
    """Release URLs offered as links, including those passed through /dl/."""
    html = markup.replace("&amp;", "&")
    return set(LINK.findall(html)) | {url for _, url in WRAPPED_LINK.findall(html)}


def _links() -> dict:
    """Every release-asset URL on the built site, and the pages linking it.
    A counter-wrapped link counts as the file it names."""
    found: dict = {}
    for page in sorted(SITE.rglob("*.html")):
        html = page.read_text(encoding="utf-8", errors="ignore")
        for url in release_links(html):
            found.setdefault(url, []).append(str(page.relative_to(SITE)))
    return found


def _wrapped() -> dict:
    """Counter URL -> the file it should forward to."""
    out: dict = {}
    for page in sorted(SITE.rglob("*.html")):
        html = page.read_text(encoding="utf-8", errors="ignore").replace("&amp;", "&")
        for wrapped, url in WRAPPED_LINK.findall(html):
            if wrapped.startswith("/dl/"):
                # The browser forwarder is tested offline. HEAD the same hub
                # endpoint it uses to check the rest of the path.
                wrapped = COUNTER + "docket?" + wrapped.partition("?")[2]
            out[wrapped] = url
    return out


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):  # noqa: D401
        return None


def _forwards_to(url: str) -> str:
    """Where the counter sends a visitor (Location of its redirect), or why not."""
    opener = urllib.request.build_opener(_NoRedirect)
    request = urllib.request.Request(url, method="HEAD", headers=UA)
    try:
        opener.open(request, timeout=30)
        return "no redirect"
    except urllib.error.HTTPError as err:
        return err.headers.get("Location", f"HTTP {err.code} with no Location")
    except Exception as err:  # noqa: BLE001
        return f"unreachable ({err})"


def _head(url: str) -> tuple:
    # HEAD_OPENER, not urlopen: urllib re-sends a redirected HEAD as a GET, so
    # this "HEAD" of a release link fetched the DMG behind GitHub's 302.
    request = urllib.request.Request(url, method="HEAD", headers=UA)
    try:
        with own_hosts.HEAD_OPENER.open(request, timeout=30) as response:
            return response.status, response.headers.get("content-length", "")
    except urllib.error.HTTPError as exc:
        return exc.code, ""
    except Exception as exc:                                  # noqa: BLE001
        return 0, type(exc).__name__


def _get(url: str, timeout: int = 300) -> bytes:
    with urllib.request.urlopen(
            urllib.request.Request(url, headers=UA), timeout=timeout) as response:
        return response.read()


def checksum(sums: str, name: str) -> str | None:
    """Exactly one SHA256SUMS entry for the file, never its .sig or a substring."""
    entries = [parts[0] for line in sums.splitlines()
               if len(parts := line.split()) == 2 and parts[1].removeprefix("*") == name]
    if len(entries) == 1 and re.fullmatch(r"[0-9a-fA-F]{64}", entries[0]):
        return entries[0].lower()
    return None


def release_errors(data: dict, links: set[str]) -> list[str]:
    """Check the exact release folders, including both checksum links for a split tag."""
    main = f"{RELEASE}/{data['tag']}"
    windows = f"{RELEASE}/{facts.win_tag(data)}"
    sums = {main + "/SHA256SUMS"}
    problems = []
    if "win_tag" in data:
        sums.add(windows + "/SHA256SUMS")
        for url in sorted(sums - links):
            problems.append(f"missing checksum link {url}")
        setup = data.get("win_setup_name")
        if not setup or f"{windows}/{setup}" not in links:
            problems.append(f"missing Windows installer {windows}/{setup}")
    for url in sorted(links - sums):
        folder, name = url.rsplit("/", 1)
        expected = windows if name.endswith(("-x64-setup.exe", "-windows-x64.mcpb")) else main
        if folder != expected:
            problems.append(f"{url} is not from {expected}")
    return problems


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--full", action="store_true",
                        help="check the DMG, and for a separate Windows tag all linked files, "
                             "against their own release's SHA256SUMS")
    args = parser.parse_args()

    data_path = ROOT / "data" / "download.json"
    if not data_path.is_file():
        return fail("data/download.json is missing, so there is no tag to "
                    "check the links against")
    data = json.loads(data_path.read_text())
    tag = data.get("tag", "")
    if not tag:
        return fail("download.json names no tag")

    links = _links()
    if not links:
        return fail("no release-download links on the built site at all. Either "
                    "the download button is gone or its markup changed — both "
                    "are worth stopping for")

    # 1. Only the Windows installer, extension and their checksum list may use the Windows tag.
    failures = release_errors(data, set(links))
    if "win_tag" in data:
        for url, pages in links.items():
            if url.endswith("/SHA256SUMS") and "download/index.html" not in pages:
                failures.append(f"{url} is missing from the download page")

    # 2. and each one actually resolves
    for url in sorted(links):
        status, detail = _head(url)
        if status != 200:
            failures.append(
                f"{url} answers {status or detail}. The page offers it and "
                f"GitHub does not have it.")
        else:
            print(f"  ok  {url.rsplit('/', 1)[-1]} ({detail} bytes)")

    # 2b. every counter-wrapped button forwards to exactly the file it names.
    # A HEAD, so the counter's own tally is not inflated by this gate.
    for wrapped, url in sorted(_wrapped().items()):
        went = _forwards_to(wrapped)
        # About 2,900 probes in one run: a lone connection reset is the network, not a broken link. Only an
        # "unreachable" answer is tried again (three more times, a second apart); a wrong target fails at once.
        for pause in (1, 2, 3):
            if not went.startswith("unreachable"):
                break
            time.sleep(pause)
            went = _forwards_to(wrapped)
        if went != url:
            failures.append(f"the download counter {wrapped} forwards to {went}, not {url}")
        else:
            print(f"  ok  counter -> {url.rsplit('/', 1)[-1]}")

    if failures:
        print("DOWNLOAD PATH FAIL", file=sys.stderr)
        for f in failures:
            print(f"  {f}", file=sys.stderr)
        return 1

    if not args.full:
        print(f"\nDOWNLOAD PATH ok — {len(links)} linked asset(s), all on their expected tags "
              f"and all served. Run --full to download and check the checksum.")
        return 0

    # 3. the file the site links against the checksums the site links
    #
    # Deliberately not against dist/ or against a `gh release download`. Those
    # answer "did we build what we think we built". This answers "does what the
    # site offers agree with itself", which is the only version of the question a
    # customer can be affected by.
    dmg_url = next((u for u in links if u.endswith(".dmg")), "")
    if not dmg_url:
        return fail("the site links no DMG")
    files = [dmg_url]
    if "win_tag" in data:
        files = sorted(u for u in links if not u.endswith("/SHA256SUMS"))

    lists = {}
    for url in files:
        folder, name = url.rsplit("/", 1)
        sums_url = folder + "/SHA256SUMS"
        if sums_url not in links:
            return fail(f"no link to {sums_url} for {name}")
        try:
            if sums_url not in lists:
                lists[sums_url] = _get(sums_url, timeout=60).decode("utf-8", "replace")
            published = checksum(lists[sums_url], name)
            if not published:
                return fail(f"expected one checksum for {name} in {sums_url}")
            blob = _get(url)
        except Exception as exc:                                  # noqa: BLE001
            return fail(f"could not check {url} against {sums_url}: {exc}")
        got = hashlib.sha256(blob).hexdigest()
        if got != published:
            return fail(f"{name} does not match {sums_url}: published {published}, downloaded {got}")
        print(f"DOWNLOAD PATH ok — {name} ({len(blob):,} bytes) matches {sums_url}: {got}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
