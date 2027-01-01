#!/usr/bin/env python3
"""Refuse to publish an update manifest that would reject every update.

This is the quietest failure in the whole product. A manifest whose signature
does not match its tarball produces no error anybody sees: Tauri downloads the
update, fails the signature check, and gives up. Users sit on an old build
indefinitely, believing they are current, and nothing in any log says so.

So the manifest is checked against the artifacts on disk before the site goes
out, and the deploy fails if they disagree.

A missing local archive fails loudly so a renamed build cannot bypass the checks.
"""
from __future__ import annotations

import sys as _sys
from pathlib import Path as _Path
_sys.path.insert(0, str(_Path(__file__).resolve().parent))
import app_path  # noqa: E402
import facts  # noqa: E402
import release_names as names  # noqa: E402
import stage_updates_mirror as mirror  # noqa: E402
import platform_feeds  # noqa: E402

import base64
import json
import re
import pathlib
import plistlib
import shutil
import subprocess
import sys
import tarfile
import tempfile

SITE = pathlib.Path(__file__).resolve().parent.parent / "site"
APP = app_path.find()
MANIFEST = SITE / "updater.json"
TAURI_CONF = APP / "ui" / "src-tauri" / "tauri.conf.json"


def fail(message: str) -> None:
    print(f"UPDATER FAIL — {message}")
    sys.exit(1)


def _tarball_version(tgz: pathlib.Path) -> str:
    """`CFBundleShortVersionString` from the app inside the tarball.

    The manifest's `version` is what the updater compares against the *running*
    binary. If it claims a version the tarball does not contain, the update is
    offered, downloaded, installed, and then offered again on the next launch,
    for ever — no error, no end, and nothing in any log saying why.
    """
    with tarfile.open(tgz) as archive:
        members = archive.getmembers()
        bundles = {path.parts[0] for member in members
                   if (path := pathlib.PurePosixPath(member.name)).parts
                   and path.parts[0].endswith(".app")
                   and (len(path.parts) > 1 or member.isdir())}
        if len(bundles) != 1:
            fail(f"{tgz.name}: expected one top-level *.app directory, found {sorted(bundles)}")
        plist_name = f"{next(iter(bundles))}/Contents/Info.plist"
        plists = [m for m in members if pathlib.PurePosixPath(m.name).as_posix() == plist_name]
        if len(plists) != 1 or not plists[0].isfile():
            fail(f"{tgz.name}: expected one {plist_name}, found {len(plists)}")
        with archive.extractfile(plists[0]) as handle:
            version = plistlib.load(handle).get("CFBundleShortVersionString")
        if not version:
            fail(f"{tgz.name}: Info.plist has no CFBundleShortVersionString")
        return version


def _signature_verifies(published: str, tgz: pathlib.Path):
    """Does the published signature actually verify, under the app's own key?

    The string comparison below proves the manifest carries the same text as
    the selected archive's .sig file. It does not prove that text is a valid signature
    for that tarball under the public key compiled into the binary — and that is
    the failure this whole file exists to prevent. Sign with a key that is not
    the one in tauri.conf.json and both strings still agree with each other
    while every client rejects the update in silence.

    Returns None when minisign is absent: a check that could not run is reported
    as not run, never as a pass.
    """
    exe = shutil.which("minisign")
    if not exe:
        return None, "minisign not installed"
    try:
        pubkey = json.loads(TAURI_CONF.read_text())["plugins"]["updater"]["pubkey"]
    except (OSError, KeyError, json.JSONDecodeError) as exc:
        return None, f"could not read the updater pubkey from tauri.conf.json ({exc})"

    with tempfile.TemporaryDirectory() as tmp:
        pub = pathlib.Path(tmp) / "docket.pub"
        sig = pathlib.Path(tmp) / (tgz.name + ".sig")
        pub.write_bytes(base64.b64decode(pubkey))
        sig.write_bytes(base64.b64decode(published))
        result = subprocess.run(
            [exe, "-V", "-p", str(pub), "-x", str(sig), "-m", str(tgz)],
            capture_output=True, text=True)
    detail = (result.stdout + result.stderr).strip().splitlines()
    return result.returncode == 0, detail[-1] if detail else ""


def _download_links_point_at_this_release() -> None:
    """Every filename in download.json must belong to the release it names.

    render.py builds each download link as `{REPO}/releases/download/{tag}/
    {filename}` — the tag from this release, the filename from this file. So a
    filename left over from the previous release produces a URL that is
    well-formed, looks right in the HTML, passes the link-graph gate (which
    does not fetch GitHub) and 404s for the user.

    `collect_updater.py` used to leave exactly that behind: it overwrote the
    Linux keys when the tarball was present and wrote the dict back untouched
    when it was not, so a release built without one inherited the last one's
    filename. That is now fixed at the source, and this is the gate for it —
    because the source fix only helps when collect_updater.py is the thing that
    wrote the file, and download.json is a small JSON file that anyone can edit.

    Checked against the version string rather than the tag, since the artifacts
    are named for the version (`docket-0.1.37-linux-x86_64.tar.gz`) while the
    URL uses the tag (`v0.1.37`).
    """
    path = SITE.parent / "data" / "download.json"
    if not path.is_file():
        # ⚠️ THIS USED TO BE A BARE `return`. A gate that cannot see its
        # reference and says nothing is indistinguishable from a gate that
        # passed — and this function ends by printing "UPDATER ok", so the
        # skip was reported as a success. Outlier lost a whole day of live-claim
        # coverage to exactly this shape (CEO, 2026-09-16 17:47Z).
        print(f"UPDATER SKIPPED — {path.name} is absent, so the DMG filename "
              f"was NOT checked against the tag")
        return
    try:
        data = json.loads(path.read_text())
    except json.JSONDecodeError as exc:
        fail(f"download.json is not valid JSON ({exc}); the download page "
             f"cannot be built and every download link would be wrong")

    version = data.get("version")
    if not version:
        fail("download.json names no version, so nothing can be checked "
             "against it")

    for key, candidates in (("dmg_name", names.arm64_dmg(version)),
                            ("intel_dmg_name", names.intel_dmg(version)),
                            ("win_setup_name", names.windows_setup(data.get("win_version") or version))):
        if (name := data.get(key)) and name not in candidates:
            fail(f"download.json {key} is {name!r}. Expected one of: {', '.join(candidates)}")

    for key in ("dmg_name", "linux_name"):
        name = data.get(key)
        if not name:
            continue
        if version not in name:
            fail(f"download.json is publishing {version} but its {key} is "
                 f"{name!r}, which is a different release. The link is built "
                 f"from this release's tag and that filename, so it would "
                 f"404 — rebuild the artifact for {version}, or remove the "
                 f"key so the page offers nothing rather than something "
                 f"broken.")


#: Pages that tell a reader the Linux CLI exists, in prose that does not check
#: whether one was published. Read from the rendered site rather than listed
#: here, so removing the promise relaxes the gate instead of silently outliving
#: it.
_LINUX_PROMISE = re.compile(
    r"Linux (x86_64|CLI|tarball|command[ -]line)", re.I)


def _a_promised_linux_build_exists() -> None:
    """Prose that offers a Linux CLI, with no Linux CLI on the release.

    Found 2026-08-15, publishing 1.1.30. The Mac app was built and the Linux
    tarball was not, so `collect_updater.py` printed `linux : MISSING` and
    dropped the three Linux keys from download.json — which is right, because a
    stale filename renders a link that 404s.

    Then every gate went green. `verify_release_assets.py` passed, reporting
    "all 4 advertised assets", because Linux was no longer advertised. This
    gate passed too: its loop reads `if not name: continue`. And
    `collect_updater.py` says in a comment that "verify_updater.py refuses the
    deploy either way" — a claim about a gate that was not there. I ran it in
    exactly that state and it printed OK.

    **What the reader would have got.** Six pages promise the Linux CLI in
    prose with no condition on it — counted by running this gate in that state,
    after writing "four" here from reading the sources by hand. The about page
    links to a "Linux x86_64 command line build", the download page names it as
    one of the two things Docket ships, and the monitoring page tells anyone
    wanting scheduled runs to use it. The download link would simply have been
    absent while all six kept promising it — a mention standing in for a
    product.

    So the rule is not "always require Linux". It is: **if the site says the
    Linux build exists, the release has to carry it.** Reading the promise out
    of the rendered HTML keeps the two in step. Deleting the prose is a
    legitimate way to satisfy this; quietly shipping nothing is not.
    """
    path = SITE.parent / "data" / "download.json"
    if not path.is_file():
        # Same shape, and worse here: this is the check whose own docstring says
        # "quietly shipping nothing is not" a legitimate way to satisfy it. If
        # its reference vanishes it must not be the one doing the quiet part.
        print(f"UPDATER SKIPPED — {path.name} is absent, so the site's Linux "
              f"promise was NOT checked against the release")
        return
    data = json.loads(path.read_text())
    if data.get("linux_name"):
        return

    promising = sorted(
        str(p.relative_to(SITE))
        for p in SITE.rglob("*.html")
        if _LINUX_PROMISE.search(p.read_text(encoding="utf-8", errors="ignore")))
    if not promising:
        return

    shown = ", ".join(promising[:4]) + (" …" if len(promising) > 4 else "")
    fail(f"{len(promising)} page(s) tell the reader Docket ships a Linux build "
         f"and this release carries none, so download.json has no linux_name: "
         f"{shown}. The pages still say it exists; only the link is gone. "
         f"Build docket-{data.get('version', '?')}-linux-x86_64.tar.gz and "
         f"re-run collect_updater.py, or remove the promise from those pages.")


def main() -> None:
    _download_links_point_at_this_release()
    _a_promised_linux_build_exists()

    if not MANIFEST.is_file():
        fail(f"Missing {MANIFEST}")

    try:
        data = json.loads(MANIFEST.read_text())
    except json.JSONDecodeError as exc:
        fail(f"updater.json is not valid JSON ({exc}); every client would fail "
             f"to parse it and no user would ever be offered an update")

    for key in ("version", "platforms", "pub_date"):
        if key not in data:
            fail(f"updater.json has no {key!r}")

    if wrong := platform_feeds.problems(SITE):
        fail("; ".join(wrong))
    # Each system's own feed can be ahead of the shared one.
    offered = len(data["platforms"])
    windows = json.loads((SITE / platform_feeds.FEEDS["windows"]).read_text())
    shared, data = data, json.loads((SITE / platform_feeds.FEEDS["darwin"]).read_text())

    download_path = SITE.parent / "data" / "download.json"
    if download_path.is_file():
        download = json.loads(download_path.read_text())
        entry = windows["platforms"].get("windows-x86_64", {})
        if "win_tag" in download or entry.get("url", "").startswith(mirror.RELEASE + "/"):
            version = download.get("win_version") or download["version"]
            setup = download.get("win_setup_name")
            expected = f"{mirror.RELEASE}/{facts.win_tag(download)}/{setup}"
            if not setup or windows["version"] != version or entry.get("url") != expected:
                fail(f"updater-windows.json must offer {version} at {expected}")

    platforms = data["platforms"] | windows["platforms"]
    if not platforms:
        fail("updater.json lists no platforms, so it offers nothing to anybody")

    for name, entry in platforms.items():
        for key in ("signature", "url"):
            if not entry.get(key):
                fail(f"{name} has no {key}")
        if not entry["url"].startswith("https://"):
            fail(f"{name} url is not https — an update channel over plain http "
                 f"is a remote code execution vector")

    # darwin-x86_64 only alongside a published Intel build (from 1.3.98), and
    # never pointing at the Apple silicon tarball: that would hand an arm64
    # binary to an Intel Mac, failing after the download rather than before it.
    if "darwin-x86_64" in platforms:
        import json as _json
        intel = _json.loads((SITE.parent / "data" / "download.json").read_text()).get("intel_dmg_name")
        if not intel:
            fail("updater.json offers darwin-x86_64 and no Intel build is published")
        classified = names.classify(platforms["darwin-x86_64"]["url"])
        if classified and classified[1] == "arm64":
            fail("darwin-x86_64 points at the Apple silicon tarball")
        if platforms["darwin-x86_64"].get("signature") == platforms.get("darwin-aarch64", {}).get("signature"):
            fail("darwin-x86_64 carries the Apple silicon signature")

    # ⚠️ THE ONE FIELD A PERSON READS, AND THE ONLY ONE NOTHING CHECKED.
    # 1.2.4 and 1.2.5 both published `"notes": "/tmp/notes-1.2.4.md"` — the
    # filename the notes were in, not the notes. Every installed copy offering
    # an update showed the reader a path that does not exist on their machine.
    #
    # Nothing caught it because everything else was right: the tarball agreed
    # with the version, the signature verified against the app's public key,
    # and this gate printed UPDATER ok. Every mechanism was green and the only
    # broken thing was the sentence a human sees, which is exactly the class of
    # defect a shape check does not reach.
    notes = str(data.get("notes", ""))
    stripped = notes.strip()
    if not stripped:
        fail("updater.json has empty notes — the update dialog would describe "
             "this release with nothing at all")
    if "\n" not in stripped and (
            "/" in stripped or stripped.endswith((".md", ".txt"))):
        fail(f"updater.json notes look like a filename rather than release "
             f"notes: {stripped[:80]!r}. This is what the update dialog shows "
             f"the customer, so publishing it would show them a path.")

    try:
        for feed in (shared, data, windows):
            mirror.mirror_entries(feed)
        TGZ, SIG = names.signed_asset(APP / "dist", names.apple_updater())
    except (OSError, ValueError) as exc:
        fail(str(exc))

    local = SIG.read_text().strip()
    published = platforms.get("darwin-aarch64", {}).get("signature", "")
    if published != local:
        fail("the signature in updater.json does not match "
             "the selected archive's .sig file. Every update would be silently "
             "rejected and users would never be told. Re-run "
             "scripts/collect_updater.py after the build.")

    inside = _tarball_version(TGZ)
    if inside and inside != data["version"]:
        fail(f"updater.json says {data['version']} but the tarball contains "
             f"{inside}. The updater compares the manifest against the running "
             f"binary, so this update would be offered, installed, and offered "
             f"again on every launch for ever, with no error anywhere.")

    verified, detail = _signature_verifies(published, TGZ)
    if verified is False:
        fail(f"the published signature does not verify against the updater "
             f"pubkey in tauri.conf.json ({detail}). The manifest and the .sig "
             f"agree with each other, so the check above passed — but every "
             f"client would reject this update in silence. The tarball was "
             f"signed with a different key than the one compiled into the app.")

    size = TGZ.stat().st_size // 1024 if TGZ.is_file() else 0
    crypto = ("signature verifies against the app's pubkey" if verified
              else f"SIGNATURE NOT CRYPTOGRAPHICALLY CHECKED — {detail}")
    print(f"UPDATER ok — {data['version']} (tarball agrees), {crypto} "
          f"({size} KB tarball), {offered} platform(s)"
          + (f"; Windows is on {windows['version']}, and older copies are offered {shared['version']}"
             if shared["version"] != data["version"] or windows["version"] != data["version"] else ""))


if __name__ == "__main__":
    main()
