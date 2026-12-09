#!/usr/bin/env python3
"""Check the December moves against the built site and saved check facts."""
from __future__ import annotations

import json
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree

from test_noindex_list_2026_12 import BASE, SITE, Page

import brand
import check_merges
import check_pages
import noindex_list
import render
from test_check_pages import six_word_sequences

ROBOTS = '<meta name="robots" content="noindex">\n'
SECTION = re.compile(r'<section id="check">.*?</section>', re.S)

# The visible wording for thresholds, scope and the report is checked against
# the whole guide. A guide can already have some of this in a crawl example.
FACTS = {
    "content-thin": (
        "fewer than 60 words", "fewer than 150 words", "at least 3 child targets",
        "anchor share of at least 0.6", "at least 4 words",
        "Indexable page prose supplies word counts.", "text arrives by JavaScript is skipped",
        "has almost no content", "are thin", "search or utility page is indexable",
        "almost nothing", "little beyond the headlines", "Utility and sparse archive findings are low",
    ),
    "index-canonical-conflict": (
        "intended for search and have a canonical in both its HTTP Link header and its HTML",
        "Its header address is resolved against the page URL",
        "Both targets have trailing slashes removed before comparison",
        "A page with only an HTML canonical produces no conflict here",
        "two different canonical URLs", "Conflicts are high severity",
        "The report gives a source page and both targets",
    ),
    "index-noindex": (
        "Successful pages with a noindex directive enter the initial set",
        "Utility URLs and tag or author archives are excluded",
        "Pages found only in the sitemap without observed links are also separated",
        "above a 0.2 share of successful pages and medium otherwise",
        "The homepage is set to noindex", "Your address redirects to a page set to noindex",
        "blocked from indexing",
    ),
    "intl-hreflang-codes": (
        "The sample uses successful pages with hreflang", "Empty values, x-default and repeated values are skipped",
        "2 language letters or 3 language letters", "4-letter script", "region of 2 letters or 3 digits",
        "invalid hreflang code", "a superseded language subtag",
        "Google does not support", "this audit does not recognise", "does not judge translation quality",
    ),
    "intl-hreflang-return": (
        "At least 2 successful pages with hreflang are needed",
        "Source and target addresses are compared without trailing slashes",
        "Self-links and targets not in the successful crawl set are skipped",
        "hreflang links are not reciprocated", "high severity",
    ),
    "intl-hreflang-targets": (
        "Successful pages supply the alternate-language links",
        "The wider crawl supplies responses for their destinations",
        "exact address and trailing-slash alternatives", "Unmeasured targets are skipped",
        "skips refused responses and reports zero-status failures as unchecked",
        "HTTP status 400 or above", "at unusable URLs", "could not be reached",
    ),
    "links-broken-external": (
        "Share buttons", "Share images", "Per-host caps and time limits can leave links unchecked",
        "HTTP status 400 or above", "a zero status", "HTTP statuses at or above 600 and recorded hangups",
        "Source links are collected", "the address written twice", "to your own subdomain",
        "could not be checked", "Checked … of the site's outbound links",
    ),
    "schema-invalid": (
        "groups recorded JSON-LD errors from successful pages", "most common error and a matching repair",
        "300-character limit", "Longer strings with braces are left out of that short-field test",
        "that fails to parse", "JSON-LD in a CDATA comment",
        "structured data holding an unfilled template tag", "Parsing failures are high severity",
        "CDATA wrappers and unfilled template tags are medium",
    ),
    "schema-mismatch": (
        "aggregate-rating markup on pages intended for search",
        "leaves out recognized off-page rating arrangements for supported software types",
        "Page text is searched for stored rating words", "saved browser output is checked when available",
        "Without that output, the result stays unknown", "ratings that are not shown on the page",
        "could not be checked for visible ratings",
    ),
}


class RedirectPage(Page):
    def __init__(self, raw):
        self.ids = []
        self.refresh = []
        super().__init__(raw)

    def handle_starttag(self, tag, attrs):
        super().handle_starttag(tag, attrs)
        attrs = dict(attrs)
        if "id" in attrs:
            self.ids.append(attrs["id"])
        if tag == "meta" and attrs.get("http-equiv", "").lower() == "refresh":
            self.refresh.append((self.in_head, attrs.get("content")))


def location(path):
    return SITE / path.strip("/") / "index.html"


def check_guide(path, slug, row, sitemap):
    raw = location(path).read_text(encoding="utf-8")
    page = RedirectPage(raw)
    assert page.ids.count("check") == 1, path
    assert not any(re.search(r"\bnoindex\b", value, re.I) for _, value in page.robots), path
    assert page.canonicals == [BASE + path], path
    assert BASE + path in sitemap, path
    updated = re.search(r'Updated <time datetime="(\d{4}-\d{2}-\d{2})">', raw)
    assert updated and updated[1] >= "2026-12-03", path
    section = SECTION.search(raw)
    assert section, path
    prose = check_pages.visible(raw)
    body = raw[:section.start()] + raw[section.end():]
    section_text = check_pages.visible(section[0])
    repeated = six_word_sequences(section_text) & six_word_sequences(check_pages.visible(body))
    assert not repeated, (path, sorted(repeated))
    assert not re.search(r"[\u2013\u2014]", section_text), path
    required = FACTS[slug]
    for field in ("condition", "pages", "reports"):
        # Every row threshold must still appear with the unit pinned above.
        numbers = set(check_pages.NUMBER.findall(row[field]["text"]))
        covered = set(check_pages.NUMBER.findall(" ".join(required)))
        assert numbers <= covered, (slug, field, numbers - covered)
    for phrase in required:
        assert phrase.casefold() in prose.casefold(), (path, phrase)
    field = row["field_audits"]
    assert f'{field["found"]} of {field["sites"]} sites' in section_text, path


def check_noindex(path, raw):
    page = Page(raw)
    assert page.robots == [(True, "noindex")], path
    assert page.canonicals == [BASE + path], path
    assert page.json_ld and page.buy_block, path


def test_noindex_render():
    row = next(row for row in check_pages.F.check_pages()["rows"] if row["slug"] == "index-noindex")
    # Exercise this branch even when every candidate can move into its guide.
    path = f'/checks/{row["slug"]}/'
    assert path not in noindex_list.paths(), path
    with TemporaryDirectory() as scratch, patch.object(render, "SITE", Path(scratch)):
        base = check_pages.check_page(row).read_text(encoding="utf-8")
        with patch.object(check_pages.F, "check_pages", return_value={"rows": [row]}):
            _, retained = check_pages.build_all(noindex_paths=frozenset({path}))
        raw = retained.read_text(encoding="utf-8")
    assert Page(raw).robots == [(True, "noindex")], path
    assert raw.replace(ROBOTS, "", 1) == base, path


def test_no_stub_links():
    redirects = {row["check_path"] for row in check_merges.load() if row["outcome"] == "redirect"}
    assert redirects
    hosts = {item["HOST"] for item in brand.BRANDS.values()}
    for file in sorted(SITE.rglob("*.html")):
        raw = file.read_text(encoding="utf-8")
        source = BASE + "/" + file.relative_to(SITE).as_posix().removesuffix("index.html")
        for target in Page(raw).links:
            url = urlsplit(urljoin(source, target))
            path = url.path.removesuffix("/index.html").rstrip("/") + "/"
            assert url.hostname not in hosts or path not in redirects, (source, target)


def test_guide():
    merges = check_merges.load()
    assert check_merges.PATH.read_text() == json.dumps(merges, indent=2, sort_keys=True) + "\n"
    assert [r["check_path"] for r in merges] == [f"/checks/{slug}/" for slug in sorted(FACTS)]
    rows = {r["slug"]: r for r in check_pages.F.check_pages()["rows"]}
    built = {file.parent.name for file in (SITE / "checks").glob("*/index.html")}
    assert len(built) == len(rows) == 99 and built == rows.keys(), built ^ rows.keys()
    sitemap = {entry.findtext("{*}loc") for entry in ElementTree.parse(SITE / "sitemap.xml").findall("{*}url")}
    hub = Page(location("/checks/").read_text(encoding="utf-8"))
    for record in merges:
        check, guide, outcome = (record[key] for key in ("check_path", "guide_path", "outcome"))
        assert outcome in {"redirect", "noindex", "left"}, record
        assert record["reason"].strip().endswith("."), record
        if outcome == "left":
            assert check in hub.links, check
            continue
        slug = check.strip("/").split("/")[-1]
        raw = location(check).read_text(encoding="utf-8")
        assert BASE + check not in sitemap, check
        check_guide(guide, slug, rows[slug], sitemap)
        if outcome == "noindex":
            check_noindex(check, raw)
            assert check in hub.links, check
            assert check in Page(location(guide).read_text(encoding="utf-8")).links, guide
            continue
        target = guide + "#check"
        page = RedirectPage(raw)
        assert page.robots == [(True, "noindex,follow")], check
        assert page.canonicals == [BASE + guide], check
        assert page.refresh == [(True, f"0; url={target}")], check
        assert target in page.links and target in check_pages.visible(raw), check
        assert target in hub.links, check


def test_noindex():
    for row in check_merges.load():
        if row["outcome"] == "noindex":
            path = row["check_path"]
            check_noindex(path, location(path).read_text(encoding="utf-8"))
    # The current data can move every candidate. Still check a rendered retained page.
    test_noindex_render()


def main():
    test_guide()
    test_noindex()
    test_no_stub_links()
    print("CHECK MERGES 2026-12 ok: guide facts, redirects, retained check pages and internal links")


if __name__ == "__main__":
    main()
