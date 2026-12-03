"""Check the December operator pages against their offline sources and a base build."""
from __future__ import annotations

import json
import os
import re
import statistics
import subprocess
import tarfile
from datetime import date
from pathlib import Path
from tempfile import TemporaryDirectory

from bs4 import BeautifulSoup

import facts
import lint
from articles.test_ai_crawler_pages import numbers
import ai_crawler_pages
from crawler_masked_share import measure

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
BASE = "4b218e1dfde302a96c1a85e66bc5b44a169ff0a6"
SLUGS = """exasearchbot keenablebot shapbot shap-user channel3bot aiwebindex
qodercli azureai-searchbot chatglm-spider echobot-bot kangaroo-bot yak""".split()
FALLBACK = {"azureai-searchbot", "chatglm-spider", "echobot-bot", "kangaroo-bot", "yak"}
METHOD = "learn/ai-crawler-directives/index.html"
BUILD_ID = re.compile(rb'^<meta name="build-id" content="[^"]+">\n', re.M)
URL = re.compile(r'https?://[^\s<>"\';)]+')
USER_AGENT = re.compile(r"\bMozilla/\d|compatible;|\(\+https?://")
EXAMPLE = re.compile(
    r'192\.0\.2\.\d{1,3} - - \[\d{2}/[A-Z][a-z]{2}/\d{4}:\d{2}:\d{2}:\d{2} \+0000\]'
    r' "GET /example HTTP/1\.1" 200 - "-" "'
)


def rebuild_base(root):
    # The committed HTML predates some changes already in BASE.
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


def check_unchanged(base_site):
    def crawler_files(site):
        return {p.relative_to(site) for p in (site / "ai-crawlers").rglob("*") if p.is_file()}

    paths = crawler_files(SITE)
    assert paths == crawler_files(base_site), "crawler build paths changed"
    changed = {Path("ai-crawlers", slug, "index.html") for slug in SLUGS}
    assert changed <= paths, changed - paths
    for path in sorted((paths - changed) | {Path(METHOD)}):
        assert normalized(SITE / path) == normalized(base_site / path), path


def document(path):
    return BeautifulSoup(path.read_bytes(), "lxml")


def schema(page, kind):
    return next(block for tag in page.select('script[type="application/ld+json"]')
                for block in [json.loads(tag.string)] if block.get("@type") == kind)


def check_identity(page, base, slug):
    for selector in ("title", "h1", 'link[rel="canonical"]', 'meta[name="description"]',
                     'meta[name="robots"]', '.byline time[datetime="2026-11-11"]',
                     'footer[aria-label="Next step"]', '.buy-block'):
        assert page.select(selector) == base.select(selector), (slug, selector)
    article = schema(page, "Article")
    assert article["datePublished"] == schema(base, "Article")["datePublished"], slug
    assert article["dateModified"] == "2026-12-03", slug


def urls(text):
    return {url.rstrip(".,") for url in URL.findall(text)}


def check_source_literals(section, row, source, read, is_reference=False):
    if section is None:
        return
    reference = ["October 2026", facts.ai_crawler_pages()["reference_url"]] if is_reference else []
    allowed = [source, row, read, *reference]
    source_urls = urls(json.dumps(allowed))
    text = section.get_text(" ", strip=True)
    hrefs = {link["href"] for link in section.select("a[href]")}
    assert (urls(text) | hrefs) <= source_urls, (row["slug"], (urls(text) | hrefs) - source_urls)
    # The example alone may carry the fixed demonstration IP, date and HTTP fields.
    stripped = EXAMPLE.sub('"', text)
    assert numbers(stripped) <= numbers(allowed), (row["slug"], numbers(stripped) - numbers(allowed))
    for agent in source["user_agent_strings"]:
        stripped = stripped.replace(agent, "")
    assert not USER_AGENT.search(stripped), row["slug"]


def check_log(log, token, agents):
    assert log.select_one("pre.log-search").get_text() == f"grep -Fi -- '{token}' access.log", token
    other_agents = [c.get_text() for c in log.select("ul.source-user-agents code")]
    example = log.select_one("pre.log-example")
    if agents:
        value = example.get_text()
        prefix = EXAMPLE.match(value)
        assert prefix and 0 <= int(value.split()[0].split(".")[-1]) <= 255, token
        assert value[prefix.end():] == agents[0] + '"', token
        assert other_agents == agents[1:], token
        assert "Example access-log line" in log.get_text(), token
    else:
        assert not example and not other_agents, token
        assert "We found no operator-published user-agent string." in log.get_text(), token


def check_unknown_operator(page, row, sources):
    slug = row["slug"]
    operator_cell = page.select_one("#reference td:nth-of-type(2)")
    assert f'“{row["operator"]}”' in operator_cell.get_text(), slug
    assert "No operator page we found confirms this list entry." in operator_cell.get_text(), slug
    article = page.select_one("main article")
    for allowed in article.select("#reference td:nth-of-type(2), .where-we-looked"):
        allowed.decompose()
    text = article.get_text(" ", strip=True)
    prose = URL.sub("", text)
    names = {
        "azureai-searchbot": ("Microsoft",),
        "chatglm-spider": ("Zhipu",),
        "echobot-bot": ("Echobox",),
        "kangaroo-bot": ("Kangaroo LLM",),
        "yak": ("Meltwater", "Linkfluence"),
        "qodercli": ("Qoder",),
    }
    for name in names[slug]:
        assert not re.search(r'(?<!\w)' + re.escape(name) + r'(?!\w)', prose, re.I), (slug, name)
    assert not USER_AGENT.search(text), slug
    for entry in sources.values():
        for agent in entry["user_agent_strings"]:
            assert agent not in text, (slug, agent)


def check_page(path, base_path, row, sources):
    slug, token = row["slug"], row["token"]
    source = sources[token]
    read = date.fromisoformat(source["read"]).strftime("%-d %B %Y")
    page, base = document(path), document(base_path)
    check_identity(page, base, slug)
    article = page.select_one("main article")
    assert len(lint.visible_text(path.read_text()).split()) >= lint.MIN_WORDS, slug
    assert not article.find(string="How we counted") and article.select_one('a[href="/learn/ai-crawler-directives/"]'), slug
    lede = article.select_one("p.lede").get_text()
    overall = row["overall"]
    by_name = overall["named_blocked"]
    assert f'{overall["named"]:,} named it and {by_name:,} blocked it by name' in lede, slug
    assert (f"We found no operator page for {token} on {read}." in lede) == (source["status"] != "operator_page"), slug

    operator = article.select_one("#operator")
    log = article.select_one("#server-logs")
    reference = article.select_one("#reference")
    for section in (operator, log, reference):
        check_source_literals(section, row, source, read, is_reference=section is reference)
    assert read == "2 December 2026" and read in operator.get_text(), slug
    if source.get("source_url"):
        citation = operator.select_one(".operator-citation")
        assert citation.select_one(f'a[href="{source["source_url"]}"]').get_text() == source["source_url"], slug
        if source["served_at"] != source["source_url"]:
            assert citation.select_one(f'a[href="{source["served_at"]}"]').get_text() == source["served_at"], slug
        if source.get("page_dated"):
            assert source["page_dated"] in citation.get_text(), slug
    if source["status"] == "operator_page":
        assert len(operator.select(".operator-statement")) == len(source["the_page_states"]), slug
        for index, field in enumerate(("operator", "function", "respect")):
            cell = reference.select("tbody tr")[index].select("td")[1].get_text()
            assert cell == " / ".join(dict.fromkeys(f'“{entry[field]}”' for entry in row["reference_entries"])), slug
        assert "October 2026" in reference.get_text(), slug

    assert bool(log) == (slug not in FALLBACK), slug
    if log:
        check_log(log, token, source["user_agent_strings"])
        verification = next((entry["says"] for entry in source["the_page_states"]
                             if entry["topic"] == "verification"), "")
        assert urls(verification) <= urls(log.get_text()), slug
        if token == "Channel3Bot":
            assert "bot.trychannel3.com" in log.get_text(), slug
    rules = article.select_one("#rules")
    expected_token = source.get("robots_token") or token
    assert [tag.get_text() for tag in rules.select("pre")] == [
        f'User-agent: {expected_token}\nDisallow: /', f'User-agent: {expected_token}\nAllow: /',
    ], slug
    if token in {"Shap-User", "qodercli"}:
        assert rules.h2.get_text() == "Example robots.txt groups", slug
        assert re.search(r'gives no promise|found no source', rules.p.get_text()), slug
        assert not re.search(r'\b(?:honors|respects|obeys|follows)\b', rules.p.get_text()), slug

    faq = schema(page, "FAQPage")["mainEntity"]
    questions = {q["name"] for q in faq}
    if slug in FALLBACK:
        assert len(faq) == 3 and questions == {q for q, _ in ai_crawler_pages._faq(row)}, slug
        assert article.select_one(".cmp") and article.find(string="How many sites block it?"), slug
    else:
        old_questions = {q for crawler in facts.ai_crawler_pages()["rows"] for q, _ in ai_crawler_pages._faq(crawler)}
        assert 1 <= len(faq) <= 3 and questions.isdisjoint(old_questions), slug
        sections = [tag.get("id") for tag in article.select("section[id]")]
        assert sections[:6] == ["operator", "server-logs", "reference", "survey-counts", "rules", "faq"], (slug, sections)
        counts = article.select_one("#survey-counts")
        assert not counts.table and counts.select_one('a[href="/learn/ai-crawler-directives/"]'), slug
        for group in ("overall", "top", "rest"):
            expected = {f'{row[group][field]:,}' for field in ("readable", "named", "blocked")}
            expected |= {f'{row[group][field]:.1f}' for field in ("named_pct", "blocked_pct")}
            assert {value.replace(",", "") for value in expected} <= numbers(counts.get_text()), slug

    related = source.get("related_names_on_the_page", [])
    if related:
        assert article.select_one("#faq").find_next_sibling("section")["id"] == "related", slug
        items = article.select("#related li")
        assert len(items) == len(related), slug
        for item, entry in zip(items, related):
            assert item.strong.get_text() == entry["name"] and entry["says"] in item.get_text(), slug
        sibling = {"ShapBot": "shap-user", "Shap-User": "shapbot"}.get(token)
        if sibling:
            assert article.select_one(f'#related a[href="/ai-crawlers/{sibling}/"]'), slug

    if slug in FALLBACK or token == "qodercli":
        check_unknown_operator(page, row, sources)


if __name__ == "__main__":
    sources = facts.ai_crawler_operator_sources()
    rows = {row["slug"]: row for row in facts.ai_crawler_pages()["rows"] if row["token"] in sources}
    assert set(rows) == set(SLUGS), set(rows)
    with TemporaryDirectory(prefix="crawler-operator-base-") as scratch:
        baseline = rebuild_base(Path(scratch))
        check_unchanged(baseline)
        for slug in SLUGS:
            path = Path("ai-crawlers", slug, "index.html")
            check_page(SITE / path, baseline / path, rows[slug], sources)
    shares = measure(SITE)
    median = statistics.median(shares[slug][0] for slug in SLUGS
                               if sources[rows[slug]["token"]]["status"] == "operator_page")
    assert median < 0.50, median
    scores = ", ".join(f"{slug} {shares[slug][0]:.3f}" for slug in SLUGS)
    print(f"AI CRAWLER OPERATOR PAGES 2026-12 ok. Masked shared share: {scores}. Operator median {median:.3f}.")
