"""December redirect destinations and article length measurements."""

import csv
import html
from pathlib import Path
import re
from urllib.parse import urlsplit

from lint import visible_text

DATA = Path(__file__).resolve().parents[1] / "data"
MAIN = re.compile(r"<main\b[^>]*>(.*?)</main>", re.I | re.S)
WORDS = re.compile(r"\b\w+\b")


def related_pages() -> dict[str, str]:
    # Historical 9 December pairs only. Both sides are published again.
    # Do not import the old CSV as redirect rules.
    with (DATA / "search-quality-redirects-2026-12-09.csv").open(encoding="utf-8", newline="") as stream:
        return {urlsplit(source).path: target.removeprefix("https://checkengineseo.com")
                for source, target, _ in csv.reader(stream)}


def body_word_count(raw: str) -> int:
    """Count words in main, excluding scripts, styles, navigation and footers."""
    main = MAIN.search(raw)
    return len(WORDS.findall(html.unescape(visible_text(main[1], body_only=True)))) if main else 0
