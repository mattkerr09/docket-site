"""Regression checks for the thirteen December audit destinations."""
import csv
import gzip
import json
from pathlib import Path

from bs4 import BeautifulSoup
from pypdf import PdfReader

from search_quality_cut import body_word_count

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
# Main-region counts on 4abb0dd1f4, using the existing search quality counter.
BASE = {
    "for/agencies": 1552,
    "best/white-label-seo-audit-tools": 2246,
    "contact": 874,
    "learn/ai-search-visibility": 1589,
    "learn/ai-crawler-directives": 1862,
    "how-to/fix-hreflang-return-tags": 1509,
    "how-to/where-an-audit-looks-for-your-address": 1847,
    "how-to/fix-structured-data-errors": 1266,
    "ai-crawlers/google-notebooklm": 848,
    "ai-crawlers/yandexadditionalbot": 647,
    "ai-crawlers": 4052,
    "checks/security-mixed-content": 480,
    "checks/brand-positioning": 513,
}
CHECKS = {
    "learn/ai-search-visibility": ("ai.unmeasurable_optout", "unmeasurable_optout", 14),
    "learn/ai-crawler-directives": ("ai.dead_crawler_directive", "dead_crawler_directive", 14),
    "how-to/fix-hreflang-return-tags": ("intl.hreflang_self", "hreflang_self_reference", 12),
    "how-to/where-an-audit-looks-for-your-address": ("local.applicable", "local_gate", 12),
    "how-to/fix-structured-data-errors": ("schema.opportunity", "opportunities", 11),
}
CRAWLERS = {
    "ai-crawlers": [
        ("AI2Bot", "AI2 prints this name in its request string", 278, 245, 251),
        ("AI2Bot-DeepResearchEval", "AI2 notice gives no match", 70, 67, 258),
        ("Ai2Bot-Dolma", "AI2 notice gives no match", 177, 160, 271),
    ],
    "ai-crawlers/google-notebooklm": [
        ("Google-NotebookLM", "Google lists it as a former name", 79, 59, 278),
        ("NotebookLM", "The Google page gives no bare name", 11, 8, 8),
    ],
    "ai-crawlers/yandexadditionalbot": [
        ("YandexAdditionalBot", "No confirmation in our saved sources", 71, 67, 174),
        ("YandexAdditional", "No confirmation in our saved sources", 63, 58, 164),
    ],
}


def read(path):
    return (SITE / path / "index.html").read_text(encoding="utf-8")


def main_text(path):
    main = BeautifulSoup(read(path), "html.parser").main
    for tag in main.select("script, style, [hidden], template, noscript"):
        tag.decompose()
    return main


def test_answers():
    with (ROOT / "data/checks.csv").open() as source:
        catalogue = {row["id"]: row["title"] for row in csv.DictReader(source)}
    for path, count in BASE.items():
        gain = body_word_count(read(path)) - count
        # for/agencies lost its batch-edition waitlist section on 16 December 2026 (the form came off the page on purpose),
        # and its list of limits went on 22 December, so it keeps a smaller floor; every other answer page keeps the 150-word one.
        assert gain >= {"for/agencies": -150, "learn/ai-search-visibility": 100}.get(path, 150), (path, gain)
        prose = " ".join(main_text(path).stripped_strings)
        prose = " ".join(prose.split())
        if path in CHECKS:
            key, function, found = CHECKS[path]
            for phrase in (key, function, catalogue[key], "0bb8e8d3", f"{found} of the 14 sites"):
                assert phrase in prose, (path, phrase)
        if path.startswith("checks/"):
            key = path.split("/")[1].replace("-", ".", 1).replace("-", "_")
            assert catalogue[key] in prose and "local test site" in prose, path
    contact = main_text("contact")
    assert contact.select_one('a[href="mailto:support@checkengineseo.com"]')
    for link in ("/security/advisories/new", "/issues/new", "/legal/terms/", "/legal/refunds/", "/help/", "/faq/"):
        assert contact.select_one(f'a[href$="{link}"]'), link


def test_exact_names():
    for path, entries in CRAWLERS.items():
        main = main_text(path)
        assert len(main.select("#ai2" if path == "ai-crawlers" else "#names")) == 1
        table = main.select_one("#ai2 table" if path == "ai-crawlers" else "#names + .wrap-tbl table")
        rows = [[td.get_text(strip=True) for td in tr.select("td")] for tr in table.select("tbody tr")]
        assert rows == [list(map(str, entry)) for entry in entries], path
        assert "6,171" in main.get_text()
    index = main_text("ai-crawlers")
    assert len(index.select('a[href="/ai-crawlers/#ai2"]')) == 2
    assert "160 blocks by name" in index.get_text() and "271 total blocks" in index.get_text()


def test_survey_rule():
    # Unlike the Google probe, the additional names required a matching
    # non-wildcard token. Check that on the recorded files, without hostnames.
    with gzip.open(ROOT / "data/ai-directives-survey-2026-10.json.gz", "rt") as source:
        files = [r for r in json.load(source)["records"] if r["state"] == "ok"]
    assert len(files) == 6171
    for entries in CRAWLERS.values():
        for name, _, named, overlap, total in entries:
            names = {i for i, row in enumerate(files) if name.lower() in row["ua_tokens"]}
            if name == "Google-NotebookLM":
                blocks = {i for i, row in enumerate(files) if row["access"][name] is False}
            else:
                blocks = {i for i, row in enumerate(files) if name in row["ext_blocked_by_name"]}
                assert all(any(t and t != "*" and t in name.lower() for t in files[i]["ua_tokens"])
                           for i in blocks), name
            assert (len(names), len(names & blocks), len(blocks)) == (named, overlap, total), name
            if name == "YandexAdditional":
                assert all("yandex" in files[i]["ua_tokens"] for i in blocks - names)


def test_client_paths():
    sources = {"audit-any-website", "best/free-seo-audit-tools", "best/seo-crawler-for-windows",
               "best/seo-audit-software-no-subscription"}
    assert sources.isdisjoint(BASE)
    for target in ("for/agencies", "best/white-label-seo-audit-tools"):
        href = f'/{target}/'
        links = set()
        for page in SITE.rglob("index.html"):
            path = page.parent.relative_to(SITE).as_posix()
            if path != target and href in page.read_text() and main_text(path).find("a", href=href):
                links.add(path)
        assert len(links) >= 7 and sources <= links, (target, links)
        for source in sources:
            assert main_text(source).select_one(f'p a[href="{href}"]').get_text(strip=True)
    agency = main_text("for/agencies")
    preview = agency.select_one('figure a:has(img[src$="sample-report-branded-cover.webp"])')
    assert preview and agency.select_one('figcaption a[href="#report-branding"]')
    assert agency.find(id="report-branding")
    report = PdfReader(SITE / preview["href"].lstrip("/"), strict=True)
    sample = json.loads((ROOT / "data/sample-run.json").read_text())["branded_pdf"]
    assert preview["href"] == sample["src"]
    assert len(report.pages) == sample["pages"]
    assert "Prepared by Your agency name" in report.pages[0].extract_text()
    assert "4 pages are blocked from indexing" in report.pages[3].extract_text()
    guide = main_text("learn/ai-search-visibility")
    link = guide.find("a", href=lambda url: url and url.startswith(sample["src"] + "#page="))
    assert link
    page = int(link["href"].split("#page=")[1])
    assert 1 <= page <= len(report.pages)
    assert "One AI visibility control" in report.pages[page - 1].extract_text()
    assert "What was measured" in report.pages[-1].extract_text()


if __name__ == "__main__":
    test_answers()
    test_exact_names()
    test_survey_rule()
    test_client_paths()
    print("Checked all thirteen answers, survey counts, incoming links and branded sample.")
