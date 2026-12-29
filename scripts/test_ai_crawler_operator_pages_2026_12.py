"""Check the December operator pages against their offline sources and current site."""
from __future__ import annotations

import json
import re
import statistics
from datetime import date
from pathlib import Path

from bs4 import BeautifulSoup

import facts
import brand
import render
import lint
from articles.test_ai_crawler_pages import numbers
import ai_crawler_pages
from crawler_masked_share import measure

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
FIRST_SLUGS = """exasearchbot keenablebot shapbot shap-user channel3bot aiwebindex
qodercli azureai-searchbot chatglm-spider echobot-bot kangaroo-bot yak""".split()
NEW_SLUGS = """perplexitybot perplexity-user gptbot oai-adsbot semrushbot-swa semrushbot-ocob panscient
applebot applebot-extended google-extended google-cloudvertexbot google-notebooklm ccbot meta-externalfetcher
facebookbot notebooklm ai2bot-dolma ai2bot-deepresearcheval""".split()
METHOD = "learn/ai-crawler-directives/index.html"
URL = re.compile(r'https?://[^\s<>"\';)]+')
USER_AGENT = re.compile(r"\b[\w.-]+/\d+(?:\.\d+)*\b|compatible;|\(\+https?://")
EXAMPLE = re.compile(
    r'192\.0\.2\.\d{1,3} - - \[\d{2}/[A-Z][a-z]{2}/\d{4}:\d{2}:\d{2}:\d{2} \+0000\]'
    r' "GET /example HTTP/1\.1" 200 - "-" "'
)


def check_inventory(registry):
    expected = {row['slug'] for row in registry if row['publish']}
    actual = {path.parent.name for path in (SITE / 'ai-crawlers').glob('*/index.html')}
    assert expected <= actual, expected - actual
    assert 'hosts' in actual
    method = document(SITE / METHOD)
    assert method.select_one('main article')
    assert method.select_one(f'link[rel="canonical"][href="{brand.BASE}/learn/ai-crawler-directives/"]')
    assert method.select_one('main a[href="/tools/ai-crawler-checker/"]')


def document(path):
    return BeautifulSoup(path.read_bytes(), "lxml")


def schema(page, kind):
    return next(block for tag in page.select('script[type="application/ld+json"]')
                for block in [json.loads(tag.string)] if block.get("@type") == kind)


def check_identity(page, row):
    slug = row['slug']
    path = f'/ai-crawlers/{slug}/'
    assert page.title.get_text() and len(page.select('main h1')) == 1, slug
    assert page.select_one('meta[name="description"]')['content'], slug
    assert page.select_one('link[rel="canonical"]')['href'] == brand.BASE + path, slug
    robots = {value.strip().lower()
              for tag in page.select('head meta[name="robots" i], head meta[name="googlebot" i]')
              for value in tag.get("content", "").split(",")}
    assert robots.isdisjoint({'noindex', 'none'}), slug
    article = schema(page, 'Article')
    published = article['datePublished']
    assert published == '2026-11-11', slug
    assert page.select_one(f'.byline time[datetime="{published}"]'), slug
    modified = article['dateModified']
    assert modified >= '2026-12-03', slug
    assert page.select_one(f'.byline time[datetime="{modified}"]'), slug
    next_step = page.select_one('nav[aria-label="Next step"]')
    assert next_step and next_step.select_one('a[href^="/buy/?src="]'), slug
    assert next_step.select_one('a[href^="/dl/?src="]'), slug
    assert render.price_sentence() in next_step.get_text(' ', strip=True), slug


def urls(text):
    return {url.rstrip(".,") for url in URL.findall(text)}


def formatted_read(entry):
    return date.fromisoformat(entry["read"]).strftime("%-d %B %Y")


def all_agents(entry):
    return entry["user_agent_strings"] + [agent for related in entry.get("related_names_on_the_page", [])
                                          for agent in related.get("user_agent_strings", [])]


def check_source_literals(section, row, source, read, is_reference=False):
    if section is None:
        return
    reference = ["October 2026", facts.ai_crawler_pages()["reference_url"]] if is_reference else []
    allowed = [source, row, read, *reference, *(formatted_read(s) for s in source.get("other_sources", []))]
    source_urls = urls(json.dumps(allowed))
    text = section.get_text(" ", strip=True)
    hrefs = {link["href"] for link in section.select("a[href]")}
    assert (urls(text) | hrefs) <= source_urls, (row["slug"], (urls(text) | hrefs) - source_urls)
    # The example alone may carry the fixed demonstration IP, date and HTTP fields.
    stripped = EXAMPLE.sub('"', text)
    assert numbers(stripped) <= numbers(allowed), (row["slug"], numbers(stripped) - numbers(allowed))
    for agent in all_agents(source):
        stripped = stripped.replace(agent, "")
    assert not USER_AGENT.search(URL.sub("", stripped)), row["slug"]


def check_log(log, token, source):
    agents = source["user_agent_strings"]
    related = [item for item in source.get("related_names_on_the_page", []) if item.get("user_agent_strings")]
    searches = [source.get("robots_token") or token, *(item["name"] for item in related)]
    assert [tag.get_text() for tag in log.select("pre.log-search")] == [
        f"grep -Fi -- '{name}' access.log" for name in searches
    ], token
    other_agents = [c.get_text() for c in log.select("ul.source-user-agents code")]
    example = log.select_one("pre.log-example")
    if agents:
        value = example.get_text()
        prefix = EXAMPLE.match(value)
        assert prefix and 0 <= int(value.split()[0].split(".")[-1]) <= 255, token
        assert date.fromisoformat(source["read"]).strftime("%d/%b/%Y") in prefix[0], token
        assert value[prefix.end():] == agents[0] + '"', token
        assert other_agents == agents[1:], token
        assert "Example access-log line" in log.get_text(), token
    else:
        assert not example and not other_agents, token
    assert [[tag.get_text() for tag in listing.select("code")] for listing in
            log.select("ul.related-user-agents")] == [item["user_agent_strings"] for item in related], token
    for item in related:
        assert f'current fetcher, {item["name"]}' in log.get_text(), token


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
        "facebookbot": ("Meta", "Facebook"),
        "notebooklm": ("Google",),
        "ai2bot-dolma": ("Ai2", "Allen Institute"),
        "ai2bot-deepresearcheval": ("Ai2", "Allen Institute"),
    }
    # The lookup describes the other name printed in that notice.
    if "AI2 Bot" in sources[row["token"]].get("what_we_saw", ""):
        prose = prose.replace("AI2 Bot", "")
    for name in names[slug]:
        assert not re.search(r'(?<![\w-])' + re.escape(name) + r'(?![\w-])', prose, re.I), (slug, name)
    assert not USER_AGENT.search(URL.sub("", text)), slug
    for entry in sources.values():
        for agent in all_agents(entry):
            assert agent not in text, (slug, agent)


def check_page(path, row, sources, built):
    slug, token = row["slug"], row["token"]
    source = sources[token]
    read = formatted_read(source)
    first_batch = slug in FIRST_SLUGS
    fallback = source["status"] == "no_operator_page_found"
    page = document(path)
    raw = path.read_text(encoding="utf-8")
    check_identity(page, row)
    article = page.select_one("main article")
    assert len(lint.visible_text(raw).split()) >= lint.MIN_WORDS, slug
    # The buy line is left out of the shared-text measure, so hold it to one, under the answer.
    frames = article.select(".top-buy")
    assert len(frames) == 1 and frames[0].find_previous_sibling("p", class_="lede"), slug
    assert frames[0].select_one('a[href^="/buy/?src="]'), slug
    assert len(frames[0].find_all("p")) == 1, slug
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
    assert read in operator.get_text(), slug
    if not first_batch:
        assert not re.search(r"\b2 December 2026\b", article.get_text()), slug
    if fallback and not first_batch:
        looked = operator.select_one(".where-we-looked")
        assert read in looked.get_text() and urls(source["where_we_looked"]) <= {
            link["href"] for link in looked.select("a[href]")
        }, slug
    if source.get("source_url"):
        citation = operator.select_one(".operator-citation")
        assert f"read {read}." in citation.get_text(), slug
        assert citation.select_one(f'a[href="{source["source_url"]}"]').get_text() == source["source_url"], slug
        if source["served_at"] != source["source_url"]:
            assert citation.select_one(f'a[href="{source["served_at"]}"]').get_text() == source["served_at"], slug
        if source.get("page_dated"):
            assert source["page_dated"] in citation.get_text(), slug
        other_citations = operator.select(".operator-citation")[1:]
        others = source.get("other_sources", [])
        assert len(other_citations) == len(others), slug
        for line, other in zip(other_citations, others):
            assert other["title"] in line.get_text() and other["page_dated"] in line.get_text(), slug
            assert f"read {formatted_read(other)}." in line.get_text(), slug
            assert line.select_one(f'a[href="{other["url"]}"]').get_text() == other["url"], slug
            assert other["title"] in log.get_text(), slug
    if source["status"] == "operator_page":
        statements = operator.select(".operator-statement")
        if first_batch:
            assert len(statements) == len(source["the_page_states"]), slug
        else:
            assert statements, slug
        assert bool(operator.select_one("p.operator-limits")) == bool(source.get("the_page_does_not_state")), slug
        for index, field in enumerate(("operator", "function", "respect")):
            cell = reference.select("tbody tr")[index].select("td")[1].get_text()
            assert cell == " / ".join(dict.fromkeys(f'“{entry[field]}”' for entry in row["reference_entries"])), slug
        assert "October 2026" in reference.get_text(), slug

    assert bool(log) == (not fallback), slug
    if log:
        check_log(log, token, source)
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
    if not source.get("robots_token"):
        assert rules.h2.get_text() == "Example robots.txt groups", slug
        if source["status"] != "operator_page" or first_batch:
            assert re.search(r'gives no promise|found no source', rules.p.get_text()), slug
        else:
            assert re.search(r'generally ignore|may bypass|gives no promise', rules.p.get_text()), slug
        assert not re.search(r'\b(?:honors|respects|obeys|follows)\b', rules.p.get_text()), slug
    elif expected_token != token:
        assert expected_token in reference.get_text() and token in reference.get_text(), slug

    if not all_agents(source):
        text = article.get_text(" ", strip=True)
        assert not USER_AGENT.search(URL.sub("", text)), slug
        assert not any(agent in text for entry in sources.values() for agent in all_agents(entry)), slug

    faq = schema(page, "FAQPage")["mainEntity"]
    questions = {q["name"] for q in faq}
    if fallback:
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
            url = built.get(ai_crawler_pages.token_key(entry["name"]))
            links = item.strong.select("a[href]")
            assert [link["href"] for link in links] == ([url] if url else []), (slug, entry["name"])

    if source["status"] != "operator_page":
        check_unknown_operator(page, row, sources)


def test_operator_pages():
    sources = facts.ai_crawler_operator_sources()
    registry = facts.ai_crawler_pages()["rows"]
    rows = {row["slug"]: row for row in registry if row["publish"] and row["token"] in sources}
    slugs = FIRST_SLUGS + NEW_SLUGS
    assert set(rows) == set(slugs) and {row["token"] for row in rows.values()} == set(sources), set(rows)
    # 03dd5a5fc2:site/sitemap.xml includes the original names (1123 item 4).
    from search_quality_cut import related_pages
    related = related_pages()
    built = {ai_crawler_pages.token_key(row["token"]): related.get(ai_crawler_pages._url(row), ai_crawler_pages._url(row))
             for row in registry if row["publish"] or row["existing_page"]}
    check_inventory(registry)
    for slug in slugs:
        path = Path('ai-crawlers', slug, 'index.html')
        check_page(SITE / path, rows[slug], sources, built)
    shares = measure(SITE)
    for slug in slugs:
        print(f"{shares[slug][0]:.3f} masked shared share  {slug}")
    for batch, expected in ((FIRST_SLUGS, 6), (NEW_SLUGS, 14)):
        values = [shares[slug][0] for slug in batch if sources[rows[slug]["token"]]["status"] == "operator_page"]
        assert len(values) == expected, (batch, len(values))
        median = statistics.median(values)
        assert median < 0.50, (batch, median)
        print(f"Operator median {median:.3f} over {expected} pages.")
    print("AI CRAWLER OPERATOR PAGES 2026-12 ok.")


if __name__ == "__main__":
    test_operator_pages()
