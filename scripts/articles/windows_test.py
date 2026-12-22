"""One timed crawl of a site we own, by Check Engine SEO and by SiteOne Crawler, on the same Windows machine (22 December 2026).

The numbers come from data/windows-crawl-test-2026-12-22.json and are used by /best/screaming-frog-alternatives/ (what each
found) and /best/seo-crawler-for-windows/ (time and memory). First run of each only: SiteOne's second run read its own cache.
"""
import json
from html import escape

from render import DATA

TEST = json.loads((DATA / 'windows-crawl-test-2026-12-22.json').read_text(encoding='utf-8'))
DAY, SITE_TESTED, MACHINE = TEST['day'], TEST['site'], TEST['machine']
CE, SO = TEST['check_engine'], TEST['siteone']
CE_SECONDS, SO_SECONDS = round(CE['seconds']), round(SO['seconds'])
_NUMBER = {1: 'one', 2: 'two'}


def machine_words() -> str:
    m = MACHINE
    return (f"a {m['host']} {m['system']} machine with an {m['cpu']} processor, {m['cores']} cores and {m['memory_gb']} GB of memory")


def count(n: int, one: str, many: str) -> str:
    return f"{_NUMBER.get(n, n)} {one if n == 1 else many}"


def cost_table() -> str:
    """Time and memory, one row for each tool. The versions are in the dated paragraph above the table, which keeps naming
    the build that ran after the next release."""
    rows = ''.join(
        f'<tr data-run="{escape(name)}"><th scope="row">{escape(name)}</th><td>{seconds} seconds</td>'
        f'<td>{t["peak_memory_mb"]:,} MB</td><td>{escape(read)}</td></tr>'
        for name, t, seconds, read in (
            ('Check Engine', CE, CE_SECONDS, f"{CE['addresses']} addresses, {CE['translated_pages']} of them translated pages"),
            ('SiteOne Crawler', SO, SO_SECONDS, f"{SO['pages']} pages, plus files and {SO['redirects']:,} redirects")))
    return ('<div class="wrap-tbl"><table class="cmp"><caption>The same site, crawled once by each on the same machine</caption>'
            '<thead><tr><th scope="col">Tool</th><th scope="col">Time</th><th scope="col">Most memory used</th>'
            f'<th scope="col">What it read</th></tr></thead><tbody>{rows}</tbody></table></div>')
