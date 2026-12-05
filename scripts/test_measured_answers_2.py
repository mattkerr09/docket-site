#!/usr/bin/env python3
"""Offline Round 2 regression gate. All builds stay in a disposable copy."""
from __future__ import annotations

from pathlib import Path

import test_measured_answers as round_one


ROOT = Path(__file__).resolve().parent.parent
PAGES = {
    # E6: free website SEO audit tool.
    'best/free-seo-audit-tools/index.html': (
        'scripts/articles/best_free.py', 'recorded free audit',
        ('4 pages', '9 problems'),
    ),
    # E7: how do I find broken links and SEO problems on my website.
    'how-to/fix-broken-outbound-links/index.html': (
        'scripts/articles/howto_broken_links.py', 'recorded free audit',
        ('4 pages', '9 problems'),
    ),
    # E9: SEO audit software without a monthly subscription.
    'download/index.html': (
        'scripts/articles/pages.py', 'recorded free audit',
        ('4 pages', '12 seconds'),
    ),
}


def check_pages(site):
    assert PAGES.keys().isdisjoint(round_one.PAGES)
    round_one.check_pages(site, PAGES)


def main():
    site = ROOT / 'site'
    round_one.main()
    check_pages(site)
    print('MEASURED ANSWERS 2 ok: current source, figures, dates and negative controls')


if __name__ == '__main__':
    main()
