"""Check the December search exclusions against the built site."""

import hashlib
import re
import sys
from html.parser import HTMLParser
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import urlsplit
from xml.etree import ElementTree

from search_quality_cut import MIN_BODY_WORDS, body_word_count, redirects as quality_redirects

import noindex_list

SITE = Path(__file__).resolve().parent.parent / "site"
BASE = "https://checkengineseo.com"
NAME_PAGE = re.compile(r"/(ai-crawlers|checks)/[a-z0-9-]+/")
PROTECTED = """exasearchbot keenablebot qodercli kangaroo-bot yak azureai-searchbot
channel3bot chatglm-spider echobot-bot shap-user shapbot aiwebindex""".split()

sys.path.append(str(SITE.parent / "scripts" / "articles"))
import check_merges


class Page(HTMLParser):
    def __init__(self, raw):
        super().__init__()
        self.in_head = False
        self.robots = []
        self.canonicals = []
        self.json_ld = False
        self.links = set()
        self.buy_block = False
        self.feed(raw)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "head":
            self.in_head = True
        elif tag == "meta" and attrs.get("name", "").lower() == "robots":
            self.robots.append((self.in_head, attrs.get("content", "")))
        elif self.in_head and tag == "link" and attrs.get("rel") == "canonical":
            self.canonicals.append(attrs.get("href"))
        elif self.in_head and tag == "script" and attrs.get("type") == "application/ld+json":
            self.json_ld = True
        elif tag == "a" and "href" in attrs:
            self.links.add(attrs["href"])
        if not self.in_head and {"buy-block", "buy-strip"} & set(attrs.get("class", "").split()):
            self.buy_block = True

    def handle_endtag(self, tag):
        if tag == "head":
            self.in_head = False


def test_built_site():
    listed = noindex_list.paths()
    merges = check_merges.load()
    assert len(listed) == 140, len(listed)
    digest = hashlib.sha256("\n".join(sorted(listed)).encode("utf-8")).hexdigest()
    assert digest == "630ba91b0f2b1440d0992ab79b8f0aa405503db63cd9c0733fc44890155a3661", digest
    assert all(NAME_PAGE.fullmatch(path) and path != "/ai-crawlers/hosts/" for path in listed)
    assert listed.isdisjoint(f"/ai-crawlers/{slug}/" for slug in PROTECTED)

    redirects = {row["check_path"]: row["guide_path"] + "#check"
                 for row in merges if row["outcome"] == "redirect"}
    redirects.update(quality_redirects())
    excluded = listed | {row["check_path"] for row in merges if row["outcome"] != "left"}
    sitemap = ElementTree.parse(SITE / "sitemap.xml")
    urls = [entry.findtext("{*}loc") for entry in sitemap.findall("{*}url")]
    assert len(urls) == len(set(urls)) == 309, len(urls)
    assert excluded.isdisjoint(urlsplit(url).path for url in urls)
    urls = set(urls)

    for path in sorted(excluded - redirects.keys()):
        raw = (SITE / path.lstrip("/") / "index.html").read_text(encoding="utf-8")
        page = Page(raw)
        robots = "noindex,follow" if body_word_count(raw) < MIN_BODY_WORDS else "noindex"
        assert page.robots == [(True, robots)], (path, page.robots)
        assert page.canonicals == [BASE + path], (path, page.canonicals)
        assert re.search(r"<title>[^<]+</title>", raw.split("</head>", 1)[0]), path
        assert page.json_ld, path
        assert page.buy_block and any(href.startswith(("/buy/", "/dl/")) for href in page.links), path

    for group, count in (("ai-crawlers", 168), ("checks", 99)):
        folder = SITE / group
        hub = Page((folder / "index.html").read_text(encoding="utf-8"))
        built = set()
        for file in sorted(folder.glob("*/index.html")):
            path = f"/{group}/{file.parent.name}/"
            if not NAME_PAGE.fullmatch(path) or path == "/ai-crawlers/hosts/":
                continue
            built.add(path)
            if path not in redirects:
                page = Page(file.read_text(encoding="utf-8"))
                indexed = not any(re.search(r"\bnoindex\b", value, re.I) for _, value in page.robots)
                assert (BASE + path in urls) == indexed, path
        assert len(built) == count, (group, len(built))
        destinations = {redirects.get(path, path) for path in built} - {f"/{group}/"}
        assert destinations <= hub.links, (group, destinations - hub.links)

    for line in (SITE / "robots.txt").read_text(encoding="utf-8").splitlines():
        directive, _, value = line.partition("#")[0].partition(":")
        pattern = value.strip()
        if directive.strip().lower() == "disallow" and pattern:
            prefix = re.escape(pattern.removesuffix("$")).replace(r"\*", ".*")
            if pattern.endswith("$"):
                prefix += "$"
            assert not any(re.match(prefix, path) for path in excluded), line


def test_empty_list():
    import ai_crawler_pages as crawlers
    import check_pages as checks
    import facts as F
    import render

    listed = noindex_list.paths()
    crawler_rows = F.ai_crawler_pages()["rows"]
    for group, rows, generator in (
        ("ai-crawlers", crawler_rows, lambda row: crawlers._page(row, crawler_rows)),
        ("checks", F.check_pages()["rows"], checks.check_page),
    ):
        row = next(row for row in rows if f'/{group}/{row["slug"]}/' in listed)
        with TemporaryDirectory() as scratch, patch.object(render, "SITE", Path(scratch)):
            marked = generator(row).read_text(encoding="utf-8")
            with patch.object(noindex_list, "paths", return_value=frozenset()):
                restored = generator(row).read_text(encoding="utf-8")
        assert Page(marked).robots == [(True, "noindex")], group
        assert Page(restored).robots == [], group
        assert restored == marked.replace('<meta name="robots" content="noindex">\n', "", 1), group


if __name__ == "__main__":
    test_built_site()
    test_empty_list()
    print("NOINDEX 2026-12 ok: exclusion list, sitemap, both hubs and rollback verified")
