"""Check related-guide links against the October rows and an offline base build."""
from __future__ import annotations

import json
import os
import re
import subprocess
import tarfile
from collections import Counter, defaultdict
from pathlib import Path
from tempfile import TemporaryDirectory
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree

from bs4 import BeautifulSoup

import facts
import noindex_list
from articles import guide_crawler_links
from articles.ai_crawler_pages import _role

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
BASE = "8e11becb84493851cb298955815fe0f6da4ad99b"
MODIFIED = "2026-12-03"
SECTION = "#related-crawler-names"
BUILD_ID = re.compile(rb'^<meta name="build-id" content="[^"]+">\n', re.M)
PROTECTED = {
    "/learn/ai-crawler-directives/",
    "/best/free-seo-audit-tools/",
    "/learn/seo-audit/",
    "/vs/ahrefs-site-audit-alternative/",
    "/tools/robots-txt-tester/",
}
DIRECTORIES = ("ai-crawlers", "checks")
LABELS = {
    "search": "Search",
    "assistant": "Assistant",
    "user": "User",
    "training": "Training",
    "ignores": "Listed as not following robots.txt",
    "other": "Other",
}
BLOCK_COUNT = ("Name it and block every path", lambda r: f'{r["overall"]["named_blocked"]:,}')
RESPECT = ("Follows robots.txt, per the list", lambda r: f'“{r["respect"]}”')
GUIDES = {
    "/how-to/fix-ai-crawler-access/": (["search", "assistant", "user"], BLOCK_COUNT),
    "/learn/ai-search-visibility/": (["search", "assistant", "user"], BLOCK_COUNT),
    "/how-to/see-ai-assistant-traffic-in-analytics/": (
        ["assistant", "user"], ("Named in the top 1,000", lambda r: f'{r["top"]["named"]:,}')),
    "/learn/does-noindex-stop-ai-crawlers/": (["training", "ignores", "other"], RESPECT),
    "/learn/crawler-directives/": (["training", "ignores", "other"], RESPECT),
    "/learn/what-is-robots-txt/": (["training", "ignores", "other"], RESPECT),
    "/how-to/fix-ai-crawlers-blocked-by-your-cdn/": (
        ["ignores", "other"], ("Share with a whole-site block", lambda r: f'{r["overall"]["blocked_pct"]:.1f}%')),
}


def rebuild_base(root):
    with subprocess.Popen(["git", "archive", BASE], cwd=ROOT, stdout=subprocess.PIPE) as archive:
        with tarfile.open(fileobj=archive.stdout, mode="r|") as files:
            files.extractall(root)
        assert archive.wait() == 0, "could not extract the base revision"
    build = subprocess.run(
        ["python3", "scripts/build.py"], cwd=root, capture_output=True, text=True,
        env={**os.environ, "DOCKET_SKIP_BRAND_ASSETS": "1", "PYTHONDONTWRITEBYTECODE": "1"},
    )
    assert build.returncode == 0, build.stderr or build.stdout
    return root / "site"


def normalized(path):
    return BUILD_ID.sub(b"", path.read_bytes())


def sitemap_urls(site):
    sitemap = ElementTree.parse(site / "sitemap.xml")
    return [loc.text for loc in sitemap.findall("{*}url/{*}loc")]


def sourced_since_base(base_site):
    """Crawler pages given the sourced shape after BASE. test_ai_crawler_operator_pages_2026_12.py compares those."""
    name = "data/ai-crawler-operator-sources-2026-12.json"
    now = json.loads((ROOT / name).read_text())["tokens"]
    then = json.loads((base_site.parent / name).read_text())["tokens"]
    slugs = {row["token"]: row["slug"] for row in facts.ai_crawler_pages()["rows"]}
    return {Path("ai-crawlers", slugs[token], "index.html") for token in set(now) - set(then)}


def check_unchanged(base_site):
    def files(site, directory):
        return {p.relative_to(site) for p in (site / directory).rglob("*") if p.is_file()}

    paths = {Path(path.strip("/"), "index.html") for path in PROTECTED}
    for directory in DIRECTORIES:
        current = files(SITE, directory)
        assert current == files(base_site, directory), directory
        paths.update(current)
    later = sourced_since_base(base_site)
    assert later <= paths, later - paths
    for path in sorted(paths - later):
        assert normalized(SITE / path) == normalized(base_site / path), path
    urls, base_urls = sitemap_urls(SITE), sitemap_urls(base_site)
    assert len(urls) == len(set(urls)), "duplicate sitemap URLs"
    assert set(urls) == set(base_urls), "sitemap URLs changed from the base"
    return len(urls)


def crawler_path(row):
    return f'/ai-crawlers/{row["slug"]}/'


def check_tables(docs, rows, assignments):
    headings, tables = set(), set()
    method = facts.ai_crawler_pages()["method"]
    assert set(assignments) == set(GUIDES)
    assert {path for path, page in docs.items() if page.select(SECTION)} == set(GUIDES)
    for path, (roles, (last_heading, format_value)) in GUIDES.items():
        guide = assignments[path]
        assert guide["roles"] == roles, path
        tokens = guide["tokens"]
        assert tokens == sorted(set(tokens), key=str.casefold) and 0 < len(tokens) <= 32, path
        (section,) = docs[path].select(f"main article {SECTION}")
        assert section.find_next_sibling("section").get("id") == "faq", path
        question = section.h2.get_text()
        assert question.endswith("?") and question not in headings, path
        headings.add(question)
        assert str(len(tokens)) in section.p.get_text() and f'{method["readable"]:,}' in section.p.get_text(), path
        assert method["month"] in section.p.get_text(), path

        (table,) = section.select("table")
        assert table.get_text() not in tables, path
        tables.add(table.get_text())
        assert [th.get_text() for th in table.select("thead th")] == [
            "Name", "Purpose, per the list", "Files naming it", last_heading,
        ], path
        groups = [[rows[token] for token in tokens if _role(rows[token]) == role] for role in roles]
        groups = [(role, members) for role, members in zip(roles, groups) if members]
        assert len(table.select("tbody tr td:nth-of-type(1)")) == len(tokens), path
        assert len(table.select("tbody")) == len(groups), path
        for group, (role, members) in zip(table.select("tbody"), groups):
            heading, *entries = group.select("tr")
            assert heading.th.get_text() == LABELS[role], (path, role)
            assert len(entries) == len(members), (path, role)
            for entry, row in zip(entries, members):
                name, purpose, named, last = entry.select("td")
                (anchor,) = name.select("a[href]")
                assert anchor.get_text() == row["token"], (path, row["token"])
                assert anchor["href"] == crawler_path(row), (path, row["token"])
                assert anchor["href"] not in noindex_list.paths(), (path, row["token"])
                assert purpose.get_text() == f'“{row["function"]}”', (path, row["token"])
                assert named.get_text() == f'{row["overall"]["named"]:,}', (path, row["token"])
                assert last.get_text() == format_value(row), (path, row["token"])
        assert len(section.select("a[href]")) == len(tokens), path


def guide_docs(site):
    return {
        "/" + p.parent.relative_to(site).as_posix() + "/": BeautifulSoup(p.read_bytes(), "lxml")
        for category in ("how-to", "learn") for p in (site / category).glob("*/index.html")
    }


def body_links(page):
    canonical = page.select_one('link[rel="canonical"]')
    if not canonical:
        return Counter()
    domain = urlsplit(canonical["href"])
    links = Counter()
    for a in page.select("main article a[href]"):
        if any(p.name in {"nav", "footer"} or {"buy-block", "buy-strip", "crumb"}.intersection(p.get("class", []))
               for p in (a, *a.parents)):
            continue
        url = urlsplit(urljoin(domain.geturl(), a["href"]))
        if url.netloc == domain.netloc:
            links[url.path] += 1
    return links


def check_body_links(docs, base_docs, rows, assignments):
    expected = defaultdict(set)
    for path, guide in assignments.items():
        for token in guide["tokens"]:
            expected[crawler_path(rows[token])].add(path)
    assert len(expected) == len(rows) == 92 and all(len(src) == 2 for src in expected.values())
    actual = defaultdict(set)
    merged = {row["guide_path"] for row in json.loads((ROOT / "data" / "check-merges-2026-12.json").read_text())}
    current_merged, new_merged = Counter(), Counter()
    edited = set(assignments)
    assert len(merged) == 9
    for path, page in docs.items():
        links = body_links(page)
        for target in links.keys() & expected.keys():
            actual[target].add(path)
        if path in PROTECTED:
            continue
        for target in (links.keys() & merged) - {path}:
            current_merged[target] += 1
        added = links - body_links(base_docs[path])
        additions = {target: count for target, count in added.items() if target in merged}
        if additions:
            assert sum(additions.values()) == 1 and path not in additions, (path, additions)
            new_merged.update(additions)
            edited.add(path)
    # A guide may also link a crawler page in its own prose; the two assigned guides are the floor.
    assert all(actual[path] >= src for path, src in expected.items()), {
        path: (actual[path], src) for path, src in expected.items() if not actual[path] >= src}
    assert all(current_merged[target] >= 2 for target in merged), current_merged
    assert new_merged == dict.fromkeys(merged, 2), new_merged
    return edited


if __name__ == "__main__":
    assignments = facts.guide_crawler_links()
    assert assignments == guide_crawler_links.derive()
    rows = {row["token"]: row for row in facts.ai_crawler_pages()["rows"]
            if row["publish"] and crawler_path(row) not in noindex_list.paths()}
    docs = guide_docs(SITE)
    check_tables(docs, rows, assignments)
    with TemporaryDirectory(prefix="guide-links-base-") as scratch:
        base = rebuild_base(Path(scratch))
        sitemap_count = check_unchanged(base)
        edited = check_body_links(docs, guide_docs(base), rows, assignments)
        changed = {path for path in docs
                   if normalized(SITE / path.strip("/") / "index.html") !=
                   normalized(base / path.strip("/") / "index.html")}
        assert changed == edited, (changed - edited, edited - changed)
    for path in sorted(edited):
        article = next(block for tag in docs[path].select('script[type="application/ld+json"]')
                       for block in [json.loads(tag.string)] if block.get("@type") == "Article")
        assert article["dateModified"] == MODIFIED, (path, article.get("dateModified"))
    print(f"92 crawlers, 18 new links to merged guides, {len(edited)} dated guides, "
          f"protected pages and {sitemap_count} sitemap URLs unchanged from the rebuilt base.", flush=True)
    assert sitemap_count == 318, f"expected 318 sitemap URLs, rebuilt base and current build have {sitemap_count}"
    print("GUIDE LINKS 2026-12 ok.")
