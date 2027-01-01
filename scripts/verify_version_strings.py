#!/usr/bin/env python3
"""Does any page name a version that is not the one being shipped?

**The failure this exists for happened on a sibling site, not this one.**
bookbreaker.bet served "Bookbreaker 0.1.0 is out" on all 116 of its pages while
`/download/` handed over the 0.1.2 dmg. The version sat inline in a site-wide
banner where the generator's model could not reach it, so it stopped moving at
0.1.1 and nothing noticed for two releases. Every other number on that site was
derived and correct; this one was typed.

Docket ships a version roughly every twenty minutes at the moment, which makes
it the same accident waiting for the same conditions. Checked on 2026-08-18
across all 57 live pages: exactly one version string is served, `1.1.50`, and it
is the release. So this gate starts green — which is the point. A gate that is
red the day it is written gets switched off, and then it protects nothing.

**What it deliberately does NOT do.** It does not care where the string came
from. A version rendered from `_data` and a version typed by hand look identical
to a reader, and the reader is who this is for; the only question worth asking
is whether what a page says matches what the release is. `verify_numbers.py`
already refuses a *typed* number where a derived one belongs, and that is a
different question from this one.

    python3 scripts/verify_version_strings.py
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import render  # noqa: E402

SITE = Path(__file__).resolve().parent.parent / "site"

#: Docket's scheme. Deliberately narrow: a looser `\d+\.\d+\.\d+` matches
#: "Chrome/126.0.0.0" in a user-agent string and CSS values, and a gate that
#: fires on those is one nobody reads.
#: The `v` prefix is optional and matters: the first draft used `\b1\.` and
#: silently saw nothing on the pages that write "v1.1.50", because there is no
#: word boundary between a letter and a digit. It reported three strings and
#: missed the majority — and a control that injected a stale version into one of
#: those pages passed. A gate that cannot see the thing it guards is worse than
#: no gate, because it reports OK.
_VERSION = re.compile(r"(?<![\w.])v?(1\.\d+\.\d+)\b")

_TAGS = re.compile(r"(?is)<(script|style)[^>]*>.*?</\1>")


def visible(html: str) -> str:
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", _TAGS.sub(" ", html)))


#: The one page that is a record of past releases. It may name a release that is not the current one, and
#: only the releases it lists in data/corrections.json, each of which scripts/verify_corrections.py checks
#: against GitHub on every deploy. Any other old version on that page, or any old version on any other page,
#: still fails: the exemption is a list of verified releases, not a blind spot.
HISTORY_PAGE = "learn/what-docket-got-wrong/index.html"


def past_releases() -> set:
    try:
        data = json.loads((SITE.parent / "data" / "corrections.json").read_text(encoding="utf-8"))
        return {e["release"] for e in data["entries"]}
    except (OSError, ValueError, KeyError):
        return set()


#: A dated run summary ("Check Engine 1.3.161 audited checkengineseo.com on 11 November 2026") records which build
#: made a real run on a real day, so it keeps naming that build after the next release. It is exempt only while its
#: version is the one the run's own file recorded (data/real-questions-*/audit.json, or the timed crawl in
#: data/windows-crawl-test-*.json; the same file the page derives it from). A typed version, or any other old version in that paragraph or elsewhere on the page, still fails.
RUN_SUMMARY = re.compile(r'(?is)<p\b[^>]*data-run-summary="true"[^>]*>.*?</p>')


def recorded_run_versions() -> set:
    found = set()
    for path in (SITE.parent / "data").glob("real-questions-*/audit.json"):
        try:
            found.add(str(json.loads(path.read_text(encoding="utf-8"))["version"]))
        except (OSError, ValueError, KeyError):
            continue
    for path in (SITE.parent / "data").glob("windows-crawl-test-*.json"):
        try:
            found.add(str(json.loads(path.read_text(encoding="utf-8"))["check_engine"]["version"]))
        except (OSError, ValueError, KeyError):
            continue
    return found


def without_recorded_runs(text: str, recorded: set) -> str:
    """`text` with each run-summary paragraph removed whose every version is one a run recorded."""
    def keep_or_drop(match):
        versions = set(_VERSION.findall(match.group(0)))
        return " " if versions and versions <= recorded else match.group(0)
    return RUN_SUMMARY.sub(keep_or_drop, text)


#: One dated fact on the privacy page: from which version "Keep it private" contacts only the audited site. It never
#: moves (scripts/verify_numbers.py holds the same fact). Only this sentence, on this page, may name that version.
SINCE = {"legal/privacy/index.html": "From version 1.3.181, with the box ticked, the audit contacts only the site you audit."}


def without_since(rel: str, text: str) -> str:
    return text.replace(SINCE[rel], " ", 1) if rel in SINCE else text


def stale(rel: str, text: str, release: str, past: set) -> list:
    """Versions on page `rel` that are neither the release nor a verified past release on the history page."""
    allowed = past if rel == HISTORY_PAGE else set()
    text = without_since(rel, text)
    return sorted(m for m in set(_VERSION.findall(text)) if m != release and m not in allowed)


def _self_test() -> int:
    past = {"1.3.80", "1.3.97"}
    text = "fixed in 1.3.80 and v1.3.97"
    ok = (not stale(HISTORY_PAGE, text, "1.3.110", past)
          and stale(HISTORY_PAGE, text + " and 1.3.5", "1.3.110", past) == ["1.3.5"]
          and stale("about/index.html", text, "1.3.110", past) == ["1.3.80", "1.3.97"]
          and not stale("about/index.html", "1.3.110", "1.3.110", past))
    summary = '<p data-source="audit.json" data-run-summary="true">Check Engine 1.3.109 audited a site.</p>'
    ok = (ok and not stale("x", without_recorded_runs(summary, {"1.3.109"}), "1.3.110", past)
          and stale("x", without_recorded_runs(summary, {"1.3.108"}), "1.3.110", past) == ["1.3.109"]
          and stale("x", without_recorded_runs("<p>Check Engine 1.3.109 audited.</p>", {"1.3.109"}), "1.3.110", past) == ["1.3.109"]
          and stale("x", without_recorded_runs(summary.replace("</p>", " And 1.3.5.</p>"), {"1.3.109"}), "1.3.110", past) == ["1.3.109", "1.3.5"])
    page, since = next(iter(SINCE.items()))
    ok = (ok and not stale(page, since, "1.3.190", past)
          and stale(page, since + " Get 1.3.181.", "1.3.190", past) == ["1.3.181"]
          and stale("about/index.html", since, "1.3.190", past) == ["1.3.181"])
    if not ok:
        print("VERSION FAIL — self-test: an exemption is not exactly the listed releases, runs and sentence")
    return 0 if ok else 1


def main() -> int:
    if _self_test():
        return 1
    pages = sorted(SITE.rglob("*.html"))
    if not pages:
        print("VERSION FAIL — no built pages; run scripts/build.py first")
        return 1

    # `render.RELEASE` is the TAG ("v1.1.50"); pages render the bare
    # version ("1.1.50"). The first draft compared them directly and
    # reported three pages wrong while printing "says 1.1.50 — the
    # release is v1.1.50", which is the same version with a prefix.
    release = render.RELEASE.lstrip("v")
    problems: list[str] = []
    seen = 0
    past = past_releases()
    recorded = recorded_run_versions()
    # Windows can stay on its last release after a Mac-only one. Its own file links may name that release, and the
    # sentence that says which version has the Windows installer. Nothing else on a page may.
    windows = re.escape(render._facts.win_version())
    win_release = re.escape(render.WIN_RELEASE)
    windows_own = re.compile(
        rf"{win_release}/(?:Check-Engine-SEO-{windows}-x64-setup\.exe|Docket-{windows}-windows-x64\.mcpb)(?=[\"'\s<])"
        rf"|v{windows} has an installer for 64-bit Windows")

    for path in pages:
        raw = path.read_text(encoding="utf-8", errors="replace")
        # Raw, not just visible: a stale version inside a download URL or
        # a JSON-LD softwareVersion is the worst kind and both are
        # stripped by `visible()`. The pattern is narrow enough that CSS
        # and script bodies do not trip it.
        rel = path.relative_to(SITE)
        if render.WIN_OWN_TAG and rel.as_posix() == "download/index.html":
            raw = raw.replace(f'href="{render.WIN_SUMS}"', " ", 1)
            raw = raw.replace(f'<code>Get-FileHash .\\{render.WIN_SETUP_NAME}</code>', " ", 1)
        text = without_recorded_runs(windows_own.sub(" ", raw), recorded)
        seen += len(set(_VERSION.findall(text)))
        for match in stale(str(rel), text, release, past):
            problems.append(
                f"    {rel} says {match} — the release is {release}. "
                f"A reader is being told about a build they cannot download.")

    if problems:
        print(f"VERSION FAIL — {len(problems)} page(s) name a version that is "
              f"not {release}:")
        for p in sorted(problems):
            print(p)
        print("\n  bookbreaker.bet shipped two releases past a banner with the")
        print("  version typed inline. Derive it, or delete it.")
        return 1

    print(f"VERSION ok — {len(pages)} pages, {seen} version string(s), "
          f"all {release}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
