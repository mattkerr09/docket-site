#!/usr/bin/env python3
"""The vendor claims re-read on 16 December 2026 or later: the dated data files are no older than that, the Ahrefs Site Audit count
is 180+, the SEOmator page names release 8.1.0 and the Mac disk image, and Sitechecker is described by the plans its page
lists today (Basic $99, Standard $149, Custom through sales). Offline: reads data, page sources and the built pages."""
from __future__ import annotations

import csv
import datetime as dt
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "articles"))

DAY = "2026-12-16"


def read_since(day):
    """A later reading is fine; an older one, or one dated ahead of today, is not."""
    return DAY <= day <= dt.datetime.now(dt.timezone.utc).date().isoformat()


def human(day):
    d = dt.date.fromisoformat(day)
    return f"{d.day} {d:%B %Y}"


def main() -> int:
    for name in ("white-label-audit-tools.json", "screaming-frog-alternatives.json", "ahrefs-credits-2026-09.json"):
        data = json.loads((ROOT / "data" / name).read_text(encoding="utf-8"))
        assert read_since(data["read"]), (name, data["read"])
    ahrefs = json.loads((ROOT / "data" / "ahrefs-credits-2026-09.json").read_text(encoding="utf-8"))
    assert ahrefs["site_audit"]["issues"] == "180+", ahrefs["site_audit"]["issues"]

    import comparisons as C
    for key in ("seomator", "sitechecker", "wl-tools"):
        assert read_since(C.CHECKED_ISO[key]) and C.CHECKED_HUMAN[key] == human(C.CHECKED_ISO[key]), key
    seomator = " ".join(what for what, _ in C.VERIFIED["seomator"])
    assert "8.1.0" in seomator and "signed Mac disk image" in seomator and "release 8.0.1" not in seomator
    sitechecker = " ".join(what for what, _ in C.VERIFIED["sitechecker"])
    assert "99 and 149" in sitechecker and "449" not in sitechecker and "Premium" not in sitechecker
    assert "GSC dashboard" not in sitechecker and "200,000" not in sitechecker

    row = next(r for r in csv.DictReader((ROOT / "data" / "competitors.csv").open(encoding="utf-8"))
               if r["name"] == "Sitechecker")
    assert row["price_note"] == "$99-$149/mo" and read_since(row["price_checked"]) and row["annual_high"] == "1788", row
    home = (ROOT / "scripts" / "articles" / "home.py").read_text(encoding="utf-8")
    # The home page of 27 December gives no issue count. If one comes back it is the current one.
    assert set(re.findall(r"\b(\d+)\+ issues", home)) <= {"180"} and "170+" not in home

    def built(rel):
        page = ROOT / "site" / rel / "index.html"
        return re.sub(r"<[^>]+>", " ", page.read_text(encoding="utf-8"))

    seo = built("vs/seomator-alternative")
    assert human(C.CHECKED_ISO["seomator"]) in seo and "8.1.0" in seo
    assert "read 24 November 2026" not in seo and "read on 24 November 2026" not in seo
    assert "release 8.0.1" not in seo and "builds the desktop app from source" not in seo
    sc = built("vs/sitechecker-alternative")
    assert "200,000" not in sc and "Premium" not in sc and "$99\u2013$149/mo" in sc
    assert human(C.CHECKED_ISO["sitechecker"]) in sc
    wl = built("best/white-label-seo-audit-tools")
    assert "$449" not in wl and "Sitechecker Premium" not in wl and human(C.CHECKED_ISO["wl-tools"]) in wl
    print("VENDOR CLAIMS 16 DEC ok: data files, claim sets, csv row, home count" + ", built pages")
    return 0


if __name__ == "__main__":
    sys.exit(main())
