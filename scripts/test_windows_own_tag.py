"""Offline Windows-only release. Exercise real collectors and HTML, fake only the assets and transport."""
import hashlib
import io
import json
import re
import subprocess
import sys

import pytest

import facts
import test_bundle_sale_price as bundle_sale
import test_check_engine_release_names as fixtures
from test_thank_you_review_ask import environment, scratch_copy
import verify_action
import verify_download_path as path
import verify_live
import verify_release_assets as assets

BASE = "https://github.com/mattkerr09/docket-site/releases/download/"
MAC = facts.app_version()
WIN = f"1.3.{int(MAC.split('.')[-1]) + 1}"
MAIN = "v" + MAC
TAG = "v" + WIN + "-windows"
SETUP = f"Check-Engine-SEO-{WIN}-x64-setup.exe"
BUNDLE = f"Docket-{WIN}-windows-x64.mcpb"
DMG = f"Check-Engine-SEO-{MAC}-arm64.dmg"
LINUX = f"docket-{MAC}-linux-x86_64.tar.gz"
DOWNLOAD = dict(version=MAC, tag=MAIN, dmg_name=DMG, linux_name=LINUX,
                win_version=WIN, win_tag=TAG, win_setup_name=SETUP, win_setup_bytes=9)
APPLE = BASE + MAIN + "/"
WINDOWS = BASE + TAG + "/"


@pytest.fixture
def checkout():
    fixture = fixtures.ReleaseNameTests()
    fixture.setUp()
    try:
        yield fixture
    finally:
        fixture.doCleanups()


def test_collect_windows_and_return_to_standard_tag(checkout):
    case = checkout
    case.collect(case.fixture("new", MAC))
    site = case.root / "site"
    download = case.root / "data/download.json"
    old = json.loads(download.read_text())
    preserved = {p: p.read_bytes() for p in (site / "updater.json", site / "updater-darwin.json",
                                             case.root / "action.yml")}
    (case.dist / SETUP).write_bytes(b"installer")
    (case.dist / (SETUP + ".sig")).write_text("signature")
    case.run_script("collect_updater", args=("--version", WIN, "--notes", "Windows fixes",
                                             "--only", "windows", "--tag", TAG))
    assert all(p.read_bytes() == content for p, content in preserved.items())
    assert json.loads(download.read_text()) == dict(old, win_version=WIN, win_tag=TAG,
                                                    win_setup_name=SETUP, win_setup_bytes=9, win_setup_mb=0.0)
    feed = site / "updater-windows.json"
    assert json.loads(feed.read_text())["platforms"]["windows-x86_64"]["url"] == WINDOWS + SETUP
    case.run_script("verify_updater")
    case.collect(old["version"], only="mac")
    assert json.loads(download.read_text())["win_tag"] == TAG
    case.run_script("verify_updater")
    feed.write_text(feed.read_text().replace(TAG, "v" + WIN))
    assert "updater-windows.json" in case.run_script("verify_updater", ok=False).stdout
    case.collect(WIN, only="windows")
    assert "win_tag" not in json.loads(download.read_text())
    case.run_script("verify_updater")


def test_ordinary_tag_and_shared_release(checkout):
    case = checkout
    version = case.fixture("new")
    case.collect(version)
    assert facts.win_tag({"version": MAC}) == MAIN
    assert facts.win_tag({"version": MAC, "win_version": WIN}) == "v" + WIN
    assert "win_tag" not in json.loads((case.root / "data/download.json").read_text())
    case.run_script("verify_updater")


@pytest.mark.parametrize("mac_ahead", [False, True])
def test_refuse_separate_windows_tag_that_would_break_shared_feed(checkout, mac_ahead):
    case = checkout
    case.collect(case.fixture("new", MAC))
    version = MAC
    error = f"must be newer than updater.json ({MAC})"
    if mac_ahead:
        version = case.fixture("new", WIN)
        case.collect(version, only="mac")
        error = f"would leave updater.json ({MAC}) behind both systems"
    preserved = {p: p.read_bytes() for p in (case.root / "site").glob("updater*.json")}
    for p in (case.root / "data/download.json", case.root / "action.yml"):
        preserved[p] = p.read_bytes()

    result = case.run_script("collect_updater", args=("--version", version, "--notes", "Windows fixes",
                                                     "--only", "windows", "--tag", f"v{version}-windows"), ok=False)

    assert error in result.stderr
    assert all(p.read_bytes() == content for p, content in preserved.items())
    case.run_script("verify_updater")


def test_split_build_and_link_checks(tmp_path):
    scratch_copy(tmp_path)
    env = environment(tmp_path)
    app = tmp_path / "app"
    marker = app / "backend/seo_engine/registry.py"
    marker.parent.mkdir(parents=True)
    marker.touch()
    env["DOCKET_APP"] = str(app)
    (app / "dist").mkdir()
    with (app / "dist" / SETUP).open("wb") as installer:
        installer.truncate(19_000_000)  # An installer-sized fixture so the decimal MB label is nonempty.
    (app / "dist" / (SETUP + ".sig")).write_text("fixture signature")

    def run(script, *args, ok=True):
        result = subprocess.run([sys.executable, "scripts/" + script + ".py", *args],
                                cwd=tmp_path, env=env, capture_output=True, text=True)
        assert (result.returncode == 0) == ok, (result.stdout + result.stderr)[-1500:]

    site = tmp_path / "site"
    preserved = {p: p.read_bytes() for p in (site / "updater.json", site / "updater-darwin.json")}
    run("collect_updater", "--version", WIN, "--only", "windows", "--tag", TAG, "--notes", "Windows fixes")
    run("build")
    assert all(p.read_bytes() == content for p, content in preserved.items())
    run("test_platform_feeds")
    run("test_dl_links_stay_on_our_domain")
    bundle_sale.check_build(tmp_path)
    bundle = subprocess.check_output(
        [sys.executable, "-c", "from scripts import build; print(build.ai_assistants._bundle('windows-x64'))"],
        cwd=tmp_path, env=env, text=True,
    ).strip()
    assert bundle == WINDOWS + BUNDLE
    page = (site / "download/index.html").read_text()
    for url in (WINDOWS + SETUP, WINDOWS + "SHA256SUMS", APPLE + DMG, APPLE + LINUX, APPLE + "SHA256SUMS"):
        assert url in path.release_links(page)
    assert f"curl -LO {APPLE}SHA256SUMS" in page
    assert WINDOWS + BUNDLE in path.release_links((site / "ai-assistants/index.html").read_text())
    dl = (site / "dl/index.html").read_text()
    targets = json.loads(re.search(r'id="dl-targets">(.*?)</script>', dl)[1])
    assert {WINDOWS + SETUP, WINDOWS + BUNDLE} <= set(targets)
    assert BASE + "v" + WIN + "/" not in dl
    run("verify_download_links", "--self-test")
    run("verify_download_links")
    run("verify_version_strings")
    # A stale runtime target list can coexist with correct visible links.
    (site / "dl/index.html").write_text(dl.replace(json.dumps(targets), json.dumps(targets[:-1])))
    run("verify_download_links", ok=False)
    (site / "dl/index.html").write_text(dl.replace(TAG, "v" + WIN))
    run("verify_download_links", ok=False)
    run("verify_version_strings", ok=False)
    (site / "dl/index.html").write_text(dl + f"<p>Mac v{WIN}</p>")
    run("verify_version_strings", ok=False)


@pytest.fixture
def split(tmp_path, monkeypatch):
    data = tmp_path / "data/download.json"
    data.parent.mkdir()
    data.write_text(json.dumps(DOWNLOAD))
    monkeypatch.setattr(assets, "DOWNLOAD", data)
    monkeypatch.setattr(facts, "download", lambda: DOWNLOAD)
    monkeypatch.setattr(path, "ROOT", tmp_path)
    monkeypatch.setattr(path, "SITE", tmp_path / "site")
    (path.SITE / "download").mkdir(parents=True)
    return path.SITE / "download/index.html"


def test_release_assets_checked_separately(split, monkeypatch):
    def listing(*names):
        return {"assets": [{"name": n, "size": 9} for n in names]}

    main = listing(DMG, LINUX, "Check-Engine-SEO.app.tar.gz", "Check-Engine-SEO.app.tar.gz.sig", "SHA256SUMS")
    win = listing(SETUP, SETUP + ".sig", "SHA256SUMS", BUNDLE)
    releases = {MAIN: main, TAG: win}
    monkeypatch.setattr(assets, "_release", lambda repo, tag: releases.get(tag))
    assets.main()
    for tag, name in ((MAIN, "SHA256SUMS"), (TAG, "SHA256SUMS"), (TAG, SETUP), (TAG, SETUP + ".sig")):
        with monkeypatch.context() as patch:
            patch.setitem(releases[tag], "assets", [a for a in releases[tag]["assets"] if a["name"] != name])
            with pytest.raises(SystemExit, match="1"):
                assets.main()
    for change in (dict(draft=True), dict(tag_name="v" + WIN), dict(assets=win["assets"] * 2),
                   dict(assets=[dict(win["assets"][0], size=10), *win["assets"][1:]]),
                   dict(assets=win["assets"] + [{"name": DMG}])):
        with monkeypatch.context() as patch:
            patch.setitem(releases, TAG, dict(win, **change))
            with pytest.raises(SystemExit, match="1"):
                assets.main()


def payloads():
    files = {APPLE + DMG: b"macOS", APPLE + LINUX: b"linux",
             WINDOWS + SETUP: b"installer", WINDOWS + BUNDLE: b"bundle"}
    for folder in (WINDOWS, APPLE):
        files[folder + "SHA256SUMS"] = "".join(
            f"{hashlib.sha256(blob).hexdigest()}  {url.removeprefix(folder)}\n"
            for url, blob in files.items() if url.startswith(folder)).encode()
    return files


def links(files):
    return "".join(f'<a href="{url}">file</a>' for url in files)


def test_download_path_needs_both_lists_and_matches_bytes_by_tag(split, monkeypatch):
    files = payloads()
    monkeypatch.setattr(path, "_head", lambda url: (200, 9))
    monkeypatch.setattr(path, "_get", lambda url, **kwargs: files[url])
    for args in ([], ["--full"]):
        monkeypatch.setattr(sys, "argv", ["verify_download_path.py", *args])
        split.write_text(links(files))
        assert path.main() == 0
        for folder in (WINDOWS, APPLE):
            split.write_text(links(files).replace(folder + "SHA256SUMS", ""))
            assert path.main() == 1
        split.write_text(links(files).replace(TAG, "v" + WIN))
        assert path.main() == 1
    split.write_text(links(files))
    with monkeypatch.context() as patch:
        patch.setitem(files, WINDOWS + "SHA256SUMS", files[APPLE + "SHA256SUMS"])
        assert path.main() == 1
    for url in (WINDOWS + SETUP, WINDOWS + BUNDLE, APPLE + DMG, APPLE + LINUX):
        with monkeypatch.context() as patch:
            patch.setitem(files, url, b"wrong")
            assert path.main() == 1


def test_live_requires_linked_lists_and_exact_entries(split, monkeypatch):
    files = payloads()

    def respond(request, **kwargs):
        result = io.BytesIO(files[request.full_url])
        result.status = 200
        result.headers = {"Content-Length": str(len(result.getvalue()))}
        return result

    monkeypatch.setattr(verify_live, "_open_with_retry", respond)
    assert not verify_live._check_downloads(links(files))
    page = links(set(files) - {WINDOWS + BUNDLE})
    with monkeypatch.context() as patch:
        patch.setitem(files, WINDOWS + "SHA256SUMS", files[WINDOWS + "SHA256SUMS"].splitlines()[0])
        assert verify_live._check_downloads(page, {WINDOWS + BUNDLE})
    for folder in (APPLE, WINDOWS):
        assert verify_live._check_downloads(links(files).replace(folder + "SHA256SUMS", ""))
    files[WINDOWS + "SHA256SUMS"] = files[WINDOWS + "SHA256SUMS"].replace(SETUP.encode(), (SETUP + ".sig").encode())
    assert verify_live._check_downloads(links(files))


def test_action_uses_newest_mac_release_even_when_windows_was_published_last(monkeypatch):
    monkeypatch.setattr(verify_action, "_committed", verify_action.ACTION.read_text)
    releases = [{"tagName": TAG, "isLatest": False}, {"tagName": MAIN, "isLatest": True}]
    monkeypatch.setattr(verify_action.subprocess, "run", lambda *a, **k: subprocess.CompletedProcess(
        a, 0, json.dumps(releases)))
    assert verify_action.main() == 0
    releases[0]["isLatest"] = True
    assert verify_action.main() == 1
    releases[0]["isLatest"] = False
    releases.insert(1, {"tagName": "v" + WIN, "isLatest": False})
    assert verify_action.main() == 1
