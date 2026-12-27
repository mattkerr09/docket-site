#!/usr/bin/env python3
"""Check the built BumbleCrawl comparison and its links."""
from html import unescape
import re
from xml.etree import ElementTree

from render import BASE, DMG, N_CHECKS, OFFER, PRICE_COMPACT, PRICE_TODAY, SITE, WIN_SETUP
from test_buy_links_stay_on_our_domain import Anchors, SALE_BAR_TAG
from test_real_questions_1120 import article_html, prose, shingles, similarity


ROUTE = "/vs/bumblecrawl-alternative/"
PAGE = SITE / ROUTE.strip("/") / "index.html"
FACTS_LINE = "Facts about BumbleCrawl read 17 December 2026 from its home, pricing, docs and roadmap pages."
BUMBLECRAWL_WINS = {
    "Free tier", "JavaScript rendering", "Crawling behind a login", "Linux",
    "Google data for each URL", "Customer reviews",
}
CHECK_ENGINE_WINS = {
    "Price", "Ranked fix plan", "AI crawler checks", "Client-ready PDF", "Competitor command", "Free web tools",
}
EVEN = {"Check count", "Link graph", "Works with AI assistants"}


def main():
    raw = PAGE.read_text(encoding="utf-8")
    article = article_html(raw)
    copy = prose(raw)
    # The buy block carries the sale line from the shared offer data; the checks below cover our own copy.
    own_copy = prose(re.sub(r'<aside class="[^"]*\banswer-box".*?</aside>', "", raw, flags=re.S))
    title = unescape(re.search(r"<title>([^<]+)</title>", raw)[1])
    desc = unescape(re.search(r'<meta name="description" content="([^"]+)"', raw)[1])
    assert "BumbleCrawl alternative" in title and 10 <= len(title) <= 65
    assert 70 <= len(desc) <= 165
    assert len(re.findall(r"<h1\b", raw)) == 1
    assert f'<link rel="canonical" href="{BASE}{ROUTE}">' in raw
    assert "noindex" not in raw.partition("</head>")[0].lower()
    assert 900 <= len(re.findall(r"[A-Za-z][A-Za-z'-]*", copy)) <= 1700
    assert copy.count(FACTS_LINE) == 1
    assert re.findall(r'<time datetime="[^"]+">([^<]+)</time>', raw) == ["17 December 2026"]
    assert "Checked and updated" in copy
    money = r"\$\s?\d+(?:[,.]\d+)*"
    assert own_copy.count(PRICE_COMPACT) == 2, own_copy.count(PRICE_COMPACT)
    if OFFER["then"]:
        assert own_copy.count(PRICE_COMPACT + ". " + OFFER["then"]) == 2
    assert set(re.findall(money, own_copy)) == {*re.findall(money, PRICE_COMPACT + OFFER["then"]), "$99", "$199"}
    assert not re.search(r"HOLIDAY|NEWYEAR(?:27)?|\d+%|\bwas \$|[\u2013\u2014!]", own_copy.replace(PRICE_COMPACT, ""))

    table = re.search(r'<table class="cmp">(.*?)</table>', article, re.S)[1]
    rows = {}
    for row in re.findall(r"<tr>(<th scope=\"row\".*?</tr>)", table, re.S):
        topic, rival, own, winner = [prose(cell) for cell in re.findall(r"<t[hd]\b[^>]*>(.*?)</t[hd]>", row, re.S)]
        assert topic not in rows and rival and own, topic
        rows[topic] = (rival, own, winner.split(" for ", 1)[0])
    assert {topic for topic, (_, _, winner) in rows.items() if winner == "BumbleCrawl"} == BUMBLECRAWL_WINS
    assert {topic for topic, (_, _, winner) in rows.items() if winner == "Check Engine"} == CHECK_ENGINE_WINS
    assert {topic for topic, (_, _, winner) in rows.items() if winner == "Even"} == EVEN
    assert len(rows) == 15, len(rows)
    assert "Every feature, up to 500 URLs per crawl" in rows["Free tier"][0]
    assert rows["Check count"][:2] == ("200+ checks", f"{N_CHECKS} checks")
    assert "$99 once" in rows["Price"][0] and "$199 for three" in rows["Price"][0]
    assert PRICE_COMPACT in rows["Price"][1] and "Paid once" in rows["Price"][1]
    assert "free 1.x" in rows["Price"][1] and "three computers" in rows["Price"][1]
    assert "PerplexityBot" in rows["AI crawler checks"][0] and "in progress" in rows["Client-ready PDF"][0]
    assert "Command line only" in rows["Linux"][1]

    box = re.search(r'<aside class="[^"]*\banswer-box"[^>]*>.*?</aside>', article, re.S)[0]
    anchors = [attrs for attrs, _ in Anchors(box).anchors]
    expected = [
        (f"/dl/?src=vs-bumblecrawl-mac&to={DMG}", "Download", "vs-bumblecrawl-mac", "btn-ghost dl-mac", None),
        (f"/dl/?src=vs-bumblecrawl-win&to={WIN_SETUP}", "Download", "vs-bumblecrawl-win", "btn dl-win", None),
        ("/buy/?src=vs-bumblecrawl", "Buy", "vs-bumblecrawl", "btn buy-btn", f"{PRICE_TODAY}"),
    ]
    assert [tuple(a.get(key) for key in ("href", "data-ev", "data-ev-button", "class", "data-ev-price"))
            for a in anchors] == expected
    assert all("nofollow" in a.get("rel", "").split() for a in anchors)
    assert raw.count(SALE_BAR_TAG) == 1

    urls = [entry.text for entry in ElementTree.parse(SITE / "sitemap.xml").findall(".//{*}loc")]
    assert urls.count(BASE + ROUTE) == 1
    assert (SITE / "llms.txt").read_text(encoding="utf-8").count(BASE + ROUTE) == 1
    inbound = set()
    ours = shingles(copy)
    best = (0.0, "")
    for page in SITE.rglob("index.html"):
        if page == PAGE:
            continue
        other = page.read_text(encoding="utf-8")
        name = page.relative_to(SITE).as_posix()
        if "<title>Moved: " in other:
            continue
        count = other.count(f'href="{ROUTE}"')
        if count:
            assert count == 1, name
            inbound.add(name)
        best = max(best, (similarity(ours, shingles(prose(other))), name))
    # Keep the full set of referring pages from the live 27 Dec site.
    assert inbound == {
        "vs/index.html", "pricing/index.html", "best/screaming-frog-alternatives/index.html",
        "best/seo-crawler-for-windows/index.html", "vs/sitebulb-alternative/index.html",
        "vs/screaming-frog-alternative/index.html", "vs/crawlraven-alternative/index.html",
        "vs/jetoctopus-alternative/index.html", "vs/scrutiny-alternative/index.html",
        "vs/crawler-sh-alternative/index.html",
    }, inbound
    assert best[0] < 0.5, best
    print(f"BumbleCrawl comparison passed. Max Jaccard {best[0]:.4f} with {best[1]}")


if __name__ == "__main__":
    main()
