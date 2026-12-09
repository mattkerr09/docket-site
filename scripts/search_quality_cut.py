"""Apply the December search exclusions to assembled pages."""

import csv
import html
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from lint import visible_text

DATA = Path(__file__).resolve().parents[1] / "data"
SCOPED = ("/ai-crawlers/", "/checks/", "/how-to/")
EXPLICIT_NOINDEX = frozenset({"/ai-crawlers/qodercli/", "/ai-crawlers/azureai-searchbot/"})
MIN_BODY_WORDS = 400
MAIN = re.compile(r"<main\b[^>]*>(.*?)</main>", re.I | re.S)
WORDS = re.compile(r"\b\w+\b")
ROBOTS = re.compile(r'<meta name="robots" content="([^"]*)">', re.I)
TAG = '<meta name="robots" content="noindex,follow">'


def redirects() -> dict[str, str]:
    # This CSV can be imported as Cloudflare Bulk Redirects for the HTTP 301s.
    # The same rules also supply the browser fallback for GitHub Pages.
    with (DATA / "search-quality-redirects-2026-12-09.csv").open(encoding="utf-8", newline="") as stream:
        return {urlsplit(source).path: target.removeprefix("https://checkengineseo.com")
                for source, target, _ in csv.reader(stream)}


def body_word_count(raw: str) -> int:
    """Count words in main, excluding scripts, styles, navigation and footers."""
    main = MAIN.search(raw)
    return len(WORDS.findall(html.unescape(visible_text(main[1], body_only=True)))) if main else 0


def apply(pages: list[Path], site: Path) -> frozenset[str]:
    cut = json.loads((DATA / "search-quality-cut-2026-12-09.json").read_text(encoding="utf-8"))
    excluded = set(cut["sitemap_cap_exclusions"]) | EXPLICIT_NOINDEX
    for page in pages:
        path = "/" + page.relative_to(site).as_posix().removesuffix("index.html")
        raw = page.read_text(encoding="utf-8")
        head, end, body = raw.partition("</head>")
        current = ROBOTS.search(head)
        if path in excluded or (path.startswith(SCOPED) and body_word_count(raw) < MIN_BODY_WORDS):
            excluded.add(path)
            updated = ROBOTS.sub(TAG, head, count=1) if current else head + TAG + "\n"
            if updated != head:
                page.write_text(updated + end + body, encoding="utf-8")
        elif current and "noindex" in {value.strip().lower() for value in current[1].split(",")}:
            excluded.add(path)
    return frozenset(excluded)
