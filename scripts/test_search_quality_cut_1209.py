"""Check the December search cut against the files built for publication."""

import csv
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urljoin, urlsplit
from xml.etree import ElementTree

SITE = Path(__file__).resolve().parents[1] / "site"
BASE = "https://checkengineseo.com"
MERGES = {
    "/support/": "/contact/",
    "/checks/ai-unmeasurable-optout/": "/learn/ai-search-visibility/",
    "/checks/ai-dead-crawler-directive/": "/learn/ai-crawler-directives/",
    "/checks/intl-hreflang-self/": "/how-to/fix-hreflang-return-tags/",
    "/checks/local-applicable/": "/how-to/where-an-audit-looks-for-your-address/",
    "/checks/schema-opportunity/": "/how-to/fix-structured-data-errors/",
    "/ai-crawlers/notebooklm/": "/ai-crawlers/google-notebooklm/",
    "/ai-crawlers/yandexadditional/": "/ai-crawlers/yandexadditionalbot/",
    "/ai-crawlers/ai2bot-deepresearcheval/": "/ai-crawlers/#ai2",
    "/ai-crawlers/ai2bot-dolma/": "/ai-crawlers/#ai2",
}
NOINDEX = ("/ai-crawlers/qodercli/", "/ai-crawlers/azureai-searchbot/")


class Page(HTMLParser):
    def __init__(self, file):
        super().__init__()
        self.robots = set()
        self.canonicals = set()
        self.refresh = set()
        self.links = set()
        self.ids = set()
        self.feed(file.read_text(encoding="utf-8"))

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "meta":
            content = attrs.get("content", "")
            if attrs.get("name", "").lower() in {"robots", "googlebot"}:
                self.robots.update(item.strip().lower() for item in content.split(","))
            if attrs.get("http-equiv", "").lower() == "refresh":
                self.refresh.add(content)
        if tag == "link" and attrs.get("rel") == "canonical":
            self.canonicals.add(attrs["href"])
        if tag in {"a", "area"} and "href" in attrs:
            self.links.add(attrs["href"])
        if "id" in attrs:
            self.ids.add(attrs["id"])


def sitemap_urls():
    return [entry.text for entry in ElementTree.parse(SITE / "sitemap.xml").iterfind(".//{*}loc")]


def page_file(path):
    path = SITE / path.lstrip("/")
    return path / "index.html" if path.is_dir() else path


def test_sitemap_size():
    urls = sitemap_urls()
    assert 0 < len(urls) <= 150
    assert len(urls) == len(set(urls))


def test_sitemap_files_exist():
    for url in sitemap_urls():
        parsed = urlsplit(url)
        assert (parsed.scheme, parsed.netloc) == ("https", "checkengineseo.com")
        assert page_file(parsed.path).is_file(), url


def test_sitemap_excludes_noindex():
    for url in sitemap_urls():
        assert "noindex" not in Page(page_file(urlsplit(url).path)).robots, url


def test_merged_urls_redirect():
    rules_file = SITE.parent / "data" / "search-quality-redirects-2026-12-09.csv"
    assert rules_file.is_file()
    with rules_file.open(encoding="utf-8", newline="") as f:
        rules = [tuple(row) for row in csv.reader(f)]
    assert sorted(rules) == sorted((BASE + old, BASE + target, "301")
                                   for old, target in MERGES.items())

    sitemap = set(sitemap_urls())
    for old, target in MERGES.items():
        dest = urlsplit(target)
        assert BASE + old not in sitemap
        stub = Page(page_file(old))
        assert stub.refresh == {f"0; url={target}"}, old
        assert stub.canonicals == {BASE + dest.path}, old
        assert "noindex" in stub.robots, old
        assert not Page(page_file(dest.path)).refresh, target
        if dest.fragment:
            assert dest.fragment in Page(page_file(dest.path)).ids, target


def test_named_noindex_pages():
    for path in NOINDEX:
        page = Page(page_file(path))
        assert page.robots == {"noindex", "follow"}, path
        assert page.canonicals == {BASE + path}, path


def test_no_links_to_merged_urls():
    bad = []
    for file in SITE.rglob("*.html"):
        location = BASE + "/" + file.relative_to(SITE).as_posix().removesuffix("index.html")
        for href in Page(file).links:
            url = urlsplit(urljoin(location, href))
            path = url.path.removesuffix("/index.html").rstrip("/") + "/"
            if url.hostname in {"checkengineseo.com", "www.checkengineseo.com",
                                "docketseo.app", "www.docketseo.app"} and path in MERGES:
                bad.append((file.relative_to(SITE).as_posix(), href))
    assert not bad, bad[:15]


def test_thin_pages_keep_follow_directive():
    from search_quality_cut import MIN_BODY_WORDS, SCOPED, body_word_count

    sitemap = set(sitemap_urls())
    for prefix in SCOPED:
        for file in (SITE / prefix.strip("/")).rglob("index.html"):
            page = Page(file)
            if page.refresh or body_word_count(file.read_text(encoding="utf-8")) >= MIN_BODY_WORDS:
                continue
            path = "/" + file.relative_to(SITE).as_posix().removesuffix("index.html")
            assert page.robots == {"noindex", "follow"}, path
            assert BASE + path not in sitemap, path
