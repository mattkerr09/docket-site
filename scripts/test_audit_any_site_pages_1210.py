#!/usr/bin/env python3
"""Check the built website audit guides, buying paths and inbound links."""
from html import unescape
import re
from urllib.parse import parse_qs, urlsplit
from xml.etree import ElementTree

from render import BASE, DMG, SITE, WIN_SETUP, PRICE_COMPACT, PRICE_STR, OFFER
from test_buy_links_stay_on_our_domain import Anchors
from test_real_questions_1120 import article_html, prose
from test_sale_bar_tag import TAG as SALE_BAR_TAG


PAGES = {
    '/audit-any-website/': 'audit-any-website',
    '/for/local-businesses/': 'for-local-businesses',
    '/for/freelancers/': 'for-freelancers',
}
AGENCIES = '/for/agencies/'
COMPARISON = '/best/white-label-seo-audit-tools/'
PRICING = '/pricing/'
MAP_PACK = '/for/local-business/'
LOCAL_GUIDE = '/for/local-businesses/'


def read(route):
    return (SITE / route.strip('/') / 'index.html').read_text(encoding='utf-8')


def anchors(raw):
    return [attrs for attrs, _ in Anchors(raw).anchors if 'href' in attrs]


def check_buy(links, source):
    buy = [link for link in links if link['href'] == '/buy/?src=' + source]
    assert len(buy) == 1, (source, buy)
    assert buy[0]['data-ev'] == 'Buy' and buy[0]['data-ev-button'] == source, buy
    assert 'btn' in buy[0]['class'].split(), buy


def main():
    urls = [entry.text for entry in ElementTree.parse(SITE / 'sitemap.xml').findall('.//{*}loc')]
    titles = set()
    descriptions = set()
    for route, source in PAGES.items():
        raw = read(route)
        body = article_html(raw)
        copy = prose(raw)
        links = anchors(body)
        assert 800 <= len(re.findall(r"[A-Za-z][A-Za-z'-]*", copy)) <= 1400, route
        assert len(re.findall(r'<h1\b', raw, re.I)) == 1, route
        title = unescape(re.search(r'<title>([^<]+)</title>', raw)[1])
        desc = unescape(re.search(r'<meta name="description" content="([^"]+)"', raw)[1])
        assert 0 < len(title) < 60 and title not in titles, (route, title)
        assert 0 < len(desc) < 160 and desc not in descriptions, (route, desc)
        titles.add(title)
        descriptions.add(desc)
        assert f'<link rel="canonical" href="{BASE}{route}">' in raw, route
        assert urls.count(BASE + route) == 1, route
        assert SALE_BAR_TAG in raw.partition('</head>')[0], route
        assert not re.search(r'HOLIDAY|NEWYEAR(?:27)?|\d+% off', copy.replace(PRICE_COMPACT, '')), route
        check_buy(links, source)
        assert sum(link['href'].startswith('/buy/?') for link in links) == 1, route
        downloads = set()
        for link in links:
            url = urlsplit(link['href'])
            if url.path != '/dl/':
                continue
            query = parse_qs(url.query)
            tag, = query['src']
            target, = query['to']
            assert link['data-ev'] == 'Download' and link['data-ev-button'] == tag, link
            downloads.add((tag, target))
        assert downloads == {(source + '-mac', DMG), (source + '-win', WIN_SETUP)}, route
        # The price after the sale is allowed only as the exact line in its own element.
        after = r'<(span|strong) data-sale-then>(.*?)</\1>'
        assert all(later == ' ' + OFFER['then'] for _, later in re.findall(after, raw)), route
        today = prose(re.sub(after, '', raw))
        assert PRICE_COMPACT in today and set(re.findall(r'\$\s?\d+(?:[,.]\d+)*', today)) == {PRICE_STR}, route
        assert all(char not in title + desc + copy for char in '\u2014\u2013!'), route
        assert any(all(phrase in paragraph for phrase in (
            'this is an audit of', 'website, not of', 'google listing',
        )) for fragment in re.findall(r'<p\b[^>]*>(.*?)</p>', body, re.S)
            if (paragraph := prose(fragment).lower())), route

    for route, source, peer in ((AGENCIES, 'for-agencies', COMPARISON),
                                (COMPARISON, 'best-white-label', AGENCIES)):
        links = anchors(article_html(read(route)))
        check_buy(links, source)
        assert {peer, PRICING, *PAGES} <= {link['href'] for link in links}, route
        assert PRICE_COMPACT in prose(read(route)), route

    for route, destinations in ((PRICING, {AGENCIES, COMPARISON}),
                                ('/for/', {LOCAL_GUIDE, '/for/freelancers/'}),
                                (MAP_PACK, {LOCAL_GUIDE}), (LOCAL_GUIDE, {MAP_PACK})):
        lead = article_html(read(route))
        if route in (MAP_PACK, LOCAL_GUIDE):
            lead = lead.partition('<h2')[0]
        assert destinations <= {link['href'] for link in anchors(lead)}, route

    inbound = {}
    for route in (COMPARISON, AGENCIES):
        link = re.compile(r'href="' + re.escape(route) + r'["#?]')
        inbound[route] = sum(bool(link.search(page.read_text(encoding='utf-8')))
                             for page in SITE.rglob('index.html'))
    # A floor, set at the number of pages linking here on 28 December 2026.
    assert inbound[COMPARISON] >= 14 and inbound[AGENCIES] >= 13, inbound

    # Count links in article paragraphs separately from shared footer links.
    ahrefs = '/vs/ahrefs-site-audit-alternative/'
    seoptimer = '/vs/seoptimer-alternative/'
    crawler_guides = ('/learn/ai-crawlers-and-sitemaps/', '/tools/ai-crawler-checker/')
    referrals = {
        COMPARISON: (ahrefs, seoptimer),
        # The 22 December rewrite of the Screaming Frog alternatives page dropped its link here.
        ahrefs: ('/vs/screaming-frog-alternative/', seoptimer),
        '/how-to/backlink-audit/': (ahrefs, '/learn/internal-link-equity/'),
        '/how-to/redirect-http-to-https/': ('/how-to/fix-meta-refresh-redirects/', '/how-to/fix-missing-security-headers/'),
        '/ai-crawlers/exasearchbot/': crawler_guides,
        '/ai-crawlers/keenablebot/': crawler_guides,
    }
    for target, sources in referrals.items():
        assert len(set(sources)) == 2
        for source in sources:
            body = article_html(read(source)).partition('<footer')[0]
            paragraphs = re.findall(r'<p\b[^>]*>(.*?)</p>', body, re.S)
            assert any(link['href'] == target for p in paragraphs for link in anchors(p)), (source, target)
    print('Website audit pages passed. Inbound links:', inbound)


if __name__ == '__main__':
    main()
