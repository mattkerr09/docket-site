#!/usr/bin/env python3
"""Check the Windows installer's old name beside the installer on the download page, and nowhere on the home page."""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import brand  # noqa: E402
import render as R  # noqa: E402

NOTE = "The Windows installer is titled Docket, our earlier name."


def main() -> int:
    assert brand.WIN_INSTALLER_NOTE == NOTE
    # the rename pass must keep the literal "Docket" in this sentence, and still rename ordinary prose
    assert NOTE in brand.text(NOTE + " Docket is great.")
    assert "Check Engine is great" in brand.text(NOTE + " Docket is great.")
    # shown under the Windows download paragraph (home, /download/, /pricing/), for the Check Engine brand only
    if brand.SITE_BRAND == "checkengine" and R.WINDOWS:
        assert NOTE in R.windows_download("t")
    # A buyer needs the note beside the installer, not on the front page.
    src = (ROOT / "scripts" / "articles" / "home.py").read_text(encoding="utf-8")
    assert '"Yes. Same product, new name."' in src
    raw = (ROOT / "site/index.html").read_text(encoding="utf-8")
    hero = re.search(r'<section class="wrap hero"[^>]*>.*?</section>', raw, re.S)
    faq = re.search(r'<section class="entry" id="faq"[^>]*>.*?</section>', raw, re.S)
    assert faq and raw.count(NOTE) == 0
    assert hero and NOTE not in hero[0]
    download = (ROOT / "site/download/index.html").read_text(encoding="utf-8")
    assert download.count(NOTE) >= 1, "the download page lacks the Windows installer note"
    learn = (ROOT / "site/learn/index.html").read_text(encoding="utf-8")
    assert NOTE not in learn, "the note belongs beside the Windows download only"
    print("WINDOWS INSTALLER NOTE ok: helper, rename-pass protection, /download/, not on the home page")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
