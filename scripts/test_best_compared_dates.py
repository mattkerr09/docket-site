#!/usr/bin/env python3
"""Check the built comparison pages and reject stale copies of their dates."""
from datetime import date, timedelta
from html import escape, unescape
import re
import sys
from pathlib import Path
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE / 'articles'))

import best_free_seo_audit_plugins
import best_windows_crawlers
import comparisons
import sf_alternatives
import white_label
from best_compared_sources import CRAWLERS, OWNERSHIP, PLUGINS, READ, READ_ISO, READ_WL, READ_WL_ISO, WHITE_LABEL
from render import SITE

# Roll back to the first reading, ten days before the reread.
OLD_DAY = date.fromisoformat(READ_ISO) - timedelta(days=10)
OLD_READ = f'{OLD_DAY.day} {OLD_DAY:%B %Y}'
OLD_ISO = OLD_DAY.isoformat()
READ_DATE = re.compile(r'\b(?:own pages on |read (?:on )?)(\d{1,2} [a-z]+ \d{4})\b', re.I)
OWNERSHIP_BLOCK = re.compile(r'<(p|aside) class="ownership">(.*?)</\1>', re.S)


def read_page(module, build):
    # Look up the renderer's destination without overwriting the built page.
    with patch.object(module, 'render', side_effect=lambda *, cat, slug, **_: SITE / cat / slug / 'index.html'):
        path = build()
    return path.read_text(encoding='utf-8')


def check_control(condition, actual, control, label):
    assert condition(actual), label
    assert not condition(control), f'{label}: accepted the control'


def check_dates(raw, stale, tag, attr, dates):
    for name, expected in dates.items():
        pattern = rf'<{tag} {attr}="{re.escape(escape(name))}">(.*?)</{tag}>'
        annotation = f'own pages on {expected}.' if tag == 'section' else f'Read {expected}.'

        def has_expected_date(page):
            blocks = re.findall(pattern, page, re.S)
            return (len(blocks) == 1 and annotation in blocks[0]
                    and set(READ_DATE.findall(unescape(blocks[0]))) == {expected})

        check_control(has_expected_date, raw, stale, f'{name}: {tag} read date')


def check_modified(raw, label):
    # A new worksheet or answer changes the article date, not the vendor reading.
    modified = '2026-12-16' if label == 'wl-tools' else READ_ISO
    day = date.fromisoformat(modified)
    byline = f'Updated <time datetime="{modified}">{day.day} {day:%B %Y}</time>'
    schema = re.compile(rf'"dateModified":\s*"{modified}"')
    stale = raw.replace(modified, OLD_ISO)
    check_control(lambda page: byline in page, raw, stale, f'{label}: updated byline')
    check_control(schema.search, raw, stale, f'{label}: dateModified')


def main():
    pages = (
        ('sf-alternatives', sf_alternatives, sf_alternatives.sf_alternatives, CRAWLERS,
         'WebSite Auditor Professional $149.00 a year; the Professional suite is $349.00 a year. Year comparison: $149.00.'),
        ('wl-tools', white_label, white_label.white_label_tools, WHITE_LABEL,
         '$20.00 a month per client, billed annually.'),
        ('wordpress-compared', best_free_seo_audit_plugins, best_free_seo_audit_plugins.build, PLUGINS,
         'Pro regular $84.00 a year for two sites.'),
    )
    for key, module, build, tools, price in pages:
        raw = read_page(module, build)
        # The white-label rows were read again on 16 December; the other two lists keep the 30 November reading.
        read, read_iso = (READ_WL, READ_WL_ISO) if key == 'wl-tools' else (READ, READ_ISO)
        old_day = date.fromisoformat(read_iso) - timedelta(days=10)
        old_read, old_iso = f'{old_day.day} {old_day:%B %Y}', old_day.isoformat()
        stale = raw.replace(read, old_read).replace(read_iso, old_iso)
        dates = dict.fromkeys((tool.name for tool in tools), read)
        check_dates(raw, stale, 'section', 'data-rival', dates)
        check_dates(raw, stale, 'tr', 'data-tool', dates)
        tag = 'aside' if key == 'wl-tools' else 'p'
        check_control(lambda page: OWNERSHIP_BLOCK.findall(unescape(page)) == [(tag, OWNERSHIP.replace(READ, read))],
                      raw, stale, f'{key}: ownership sentence')
        check_modified(raw, key)

        for registry, expected, previous in ((comparisons.CHECKED_ISO, read_iso, old_iso),
                                             (comparisons.CHECKED_HUMAN, read, old_read)):
            check_control(lambda value: value == expected, registry[key], previous, f'{key}: registry date')
        check_control(lambda page: price in page, raw, raw.replace(price, ''), f'{key}: price missing')
        for outdated in ('$7.00 a month', 'Black Friday price shown'):
            check_control(lambda page: outdated not in page, raw, raw + outdated, f'{key}: outdated price')

    raw = read_page(best_windows_crawlers, best_windows_crawlers.build)
    stale = raw.replace(READ, OLD_READ).replace(READ_ISO, OLD_ISO)
    dates = dict.fromkeys(('Netpeak Spider', 'SEO PowerSuite WebSite Auditor'), READ)
    check_dates(raw, stale, 'section', 'data-rival', dates)
    check_dates(raw, stale, 'tr', 'data-tool', dates)
    check_modified(raw, 'Windows crawlers')
    print('BEST COMPARED DATES ok: four pages, vendor dates, ownership, registry dates, prices and negative controls')


if __name__ == '__main__':
    main()
