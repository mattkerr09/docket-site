#!/usr/bin/env python3
"""One update file for the Macs and one for Windows, so neither waits for the other's release.

`site/updater.json` holds ONE version for every computer. On 22 December 2026 the Mac build of 1.3.176 waited for the
Windows one because of it. From 1.3.178 the app reads `updater-darwin.json` or `updater-windows.json` instead.

The shared file stays for the copies already installed, and it moves only when both systems have the release: with an
entry missing, the updater those copies carry (tauri-plugin-updater 2.10.1) answers "Update check failed" to everybody
on that system, even to a copy that is up to date.

    python3 scripts/platform_feeds.py           # write both files again from the shared one
"""
from __future__ import annotations

import json
from pathlib import Path

SITE = Path(__file__).resolve().parent.parent / "site"
SHARED = "updater.json"
FEEDS = {"darwin": "updater-darwin.json", "windows": "updater-windows.json"}


def version_key(version: str) -> tuple[int, ...]:
    return tuple(int(part) for part in version.split("."))


def split(manifest: dict) -> dict[str, dict]:
    """The file for each system the manifest has an entry for, with that system's entries only."""
    out = {}
    for system, name in FEEDS.items():
        entries = {k: v for k, v in manifest["platforms"].items() if k.startswith(system + "-")}
        if entries:
            out[name] = dict(manifest, platforms=entries)
    return out


def write(manifest: dict, site: Path = SITE) -> list[str]:
    """Write the files this release has builds for, and the shared one only when it has them all."""
    files = split(manifest)
    if len(files) == len(FEEDS):
        files[SHARED] = manifest
    for name, data in files.items():
        (site / name).write_text(json.dumps(data, indent=2) + "\n")
    return sorted(files)


def problems(site: Path = SITE) -> list[str]:
    """What would leave an installed copy without its update."""
    feeds, out = {}, []
    for name in (SHARED, *FEEDS.values()):
        try:
            feeds[name] = json.loads((site / name).read_text())
            version_key(feeds[name]["version"])
        except (OSError, ValueError, KeyError) as exc:
            return [f"{name} can't be read: {exc}"]
    shared = feeds[SHARED]
    for system, name in FEEDS.items():
        entries = feeds[name]["platforms"]
        old = {k: v for k, v in shared["platforms"].items() if k.startswith(system + "-")}
        if not entries or any(not k.startswith(system + "-") for k in entries):
            out.append(f"{name} must list {system} builds and nothing else, and lists {sorted(entries)}")
        if not old:
            out.append(f"{SHARED} has no {system} entry, so every installed copy there would say the update check failed")
        if version_key(shared["version"]) > version_key(feeds[name]["version"]):
            out.append(f"{name} is on {feeds[name]['version']}, behind {SHARED} on {shared['version']}")
        elif shared["version"] == feeds[name]["version"] and entries != old:
            out.append(f"{name} and {SHARED} are both {shared['version']} and point at different files")
    return out


if __name__ == "__main__":
    print("wrote " + ", ".join(write(json.loads((SITE / SHARED).read_text()))))
