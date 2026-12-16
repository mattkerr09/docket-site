#!/usr/bin/env python3
"""The agencies page has no batch-edition list any more (16 Dec 2026): the form, its source name and the privacy paragraph
about it are gone, and the page keeps its plain statement of what Docket does for an agency, its download and Buy buttons
and its price line. Offline: reads the page source and the built page when site/ is fresh."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "articles"))


def main() -> int:
    src = (ROOT / "scripts" / "articles" / "pages.py").read_text(encoding="utf-8")
    assert "__AGENCY_FORM__" not in src and "_agency_form_privacy" not in src, "agency form still in the page source"
    assert "checkengine-agency" not in src and "batch edition" not in src
    assert "What it does for an agency today" in src
    assert "__AGENCY_PRICE__" in src and "__AGENCY_DOWNLOADS__" in src and 'href="/buy/?src=for-agencies"' in src

    page = ROOT / "site" / "for" / "agencies" / "index.html"
    fresh = page.exists() and page.stat().st_mtime >= (ROOT / "scripts" / "articles" / "pages.py").stat().st_mtime
    if not fresh:
        print("AGENCY FORM REMOVED ok: page source (no fresh build to read)")
        return 0
    raw = page.read_text(encoding="utf-8")
    assert "<form" not in raw, "a form is still on the agencies page"
    assert "data-interest" not in raw and "checkengine-agency" not in raw and "kerr-subscribe" not in raw
    assert "batch edition" not in raw.lower() and "tell me when" not in raw.lower()
    assert "What it does for an agency today" in raw
    assert raw.count('href="/buy/?src=for-agencies"') == 1, "one Buy button on the agencies page"
    assert 'class="price-line"' in raw and "buy-btn" in raw, "price line and Buy button stay on the page"
    assert 'data-ev-button="for-agencies"' in raw
    privacy = (ROOT / "site" / "legal" / "privacy" / "index.html").read_text(encoding="utf-8")
    assert "batch edition" not in privacy and "The agencies page has a one-field form" not in privacy
    print("AGENCY FORM REMOVED ok: page source, built page, privacy page")
    return 0


if __name__ == "__main__":
    sys.exit(main())
