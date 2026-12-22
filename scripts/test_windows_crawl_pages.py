#!/usr/bin/env python3
"""The two pages built on the 22 December crawl test say what the test and the vendor rows say, and nothing about tools not run."""
from html import escape, unescape
from pathlib import Path
import re
import sys
import unittest

HERE = Path(__file__).resolve().parent
sys.path[:0] = [str(HERE), str(HERE / 'articles')]

import comparisons
from best_compared_sources import ALTERNATIVES, CRAWLERS, READ_ALT, READ_ALT_ISO
from render import SITE
from windows_test import CE, CE_SECONDS, DAY, SITE_TESTED, SO, SO_SECONDS

ALT = 'best/screaming-frog-alternatives/index.html'
WIN = 'best/seo-crawler-for-windows/index.html'
SITEONE_ONLY = ('ecurity headers', 'TLS', 'form field', 'heading level')


def words(html):
    return ' '.join(unescape(re.sub(r'<[^>]+>', ' ', html)).split())


def rows(raw):
    return {unescape(name): body for name, body in re.findall(r'<tr data-tool="([^"]+)">(.*?)</tr>', raw, re.S)}


def check_rows(raw, tools):
    """Every vendor row shows its price, its links and its own read date."""
    found = rows(raw)
    for tool in tools:
        row = found[tool.name]
        assert tool.price in words(row), f'{tool.name}: price'
        assert set(re.findall(r'Read (\d+ \w+ \d{4})', words(row))) == {tool.read}, f'{tool.name}: read date'
        for _, url in tool.sources:
            assert f'href="{escape(url)}"' in row, f'{tool.name}: source'


def check_run(raw):
    """The run paragraph names the site, whose it is, the machine and both versions."""
    run = words(re.search(r'<p data-run-summary="true">(.*?)</p>', raw, re.S)[1])
    for fact in (DAY, SITE_TESTED, 'a site we own', 'GitHub-hosted Windows Server 2025', CE['version'], SO['version']):
        assert fact in run, f'run summary: {fact}'
    text = words(raw)
    for fact in (f'{CE_SECONDS} seconds', str(SO_SECONDS), 'did not run the other', *SITEONE_ONLY):
        assert fact in text, f'test result: {fact}'


def check_alternatives(raw):
    assert '<title>Screaming Frog alternatives for Mac and Windows (2026)</title>' in raw, 'title'
    assert set(rows(raw)) == {t.name for t in ALTERNATIVES} | {'Check Engine SEO'}, 'tool list'
    order = [raw.index(mark) for mark in ('id="one-time-price"', 'class="ownership"', 'id="measured-answer"', '<h2')]
    assert order == sorted(order), 'answer placement'
    assert 'Who should stay with Screaming Frog' in raw, 'who should stay'
    check_rows(raw, ALTERNATIVES)
    check_run(raw)


def check_windows(raw):
    shown = rows(raw)
    assert len(shown) == 9 and next(iter(shown)) == 'Check Engine SEO', 'tool list'
    assert 'Check Engine is first because we make it' in raw, 'order reason'
    check_rows(raw, [t for t in ALTERNATIVES if t.name in ('BumbleCrawl', 'SiteOne Crawler')] + list(CRAWLERS))
    check_run(raw)
    runs = dict(re.findall(r'<tr data-run="([^"]+)">(.*?)</tr>', raw, re.S))
    assert set(runs) == {'Check Engine', 'SiteOne Crawler'}, 'only the two tools we ran have a time'
    for name, test, seconds in (('Check Engine', CE, CE_SECONDS), ('SiteOne Crawler', SO, SO_SECONDS)):
        assert f'{seconds} seconds' in runs[name] and f"{test['peak_memory_mb']:,} MB" in runs[name], f'{name}: time and memory'
    assert f"{SO['total_mb']} MB" in words(raw), 'download size, which makes the times fair to read'


class Pages(unittest.TestCase):
    def setUp(self):
        self.alt, self.win = ((SITE / name).read_text(encoding='utf-8') for name in (ALT, WIN))

    def test_pages_match_their_facts(self):
        check_alternatives(self.alt)
        check_windows(self.win)

    def test_registry_uses_the_new_reading(self):
        self.assertEqual((comparisons.CHECKED_ISO['sf-alternatives'], comparisons.CHECKED_HUMAN['sf-alternatives']), (READ_ALT_ISO, READ_ALT))
        self.assertEqual({t.name for t in ALTERNATIVES}, {c.split(':', 1)[0] for c, _ in comparisons.VERIFIED['sf-alternatives']})

    def test_broken_copies_are_refused(self):
        bumble = rows(self.alt)['BumbleCrawl']
        controls = (
            (check_alternatives, self.alt, bumble, bumble.replace('$99', '$89'), 'BumbleCrawl: price'),
            (check_alternatives, self.alt, bumble, bumble.replace(READ_ALT, '1 December 2026'), 'BumbleCrawl: read date'),
            (check_alternatives, self.alt, 'a site we own', 'a site', 'run summary'),
            (check_alternatives, self.alt, 'form field', 'field', 'test result'),
            (check_windows, self.win, f"{SO['peak_memory_mb']:,} MB", '2,000 MB', 'time and memory'),
            (check_windows, self.win, '<tr data-run="SiteOne Crawler">', '<tr data-run="Sitebulb">', 'only the two tools'),
        )
        for check, raw, old, new, reason in controls:
            with self.subTest(reason):
                self.assertIn(old, raw)
                with self.assertRaisesRegex(AssertionError, reason):
                    check(raw.replace(old, new))


if __name__ == '__main__':
    unittest.main()
