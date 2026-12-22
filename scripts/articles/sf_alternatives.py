#!/usr/bin/env python3
"""What to use instead of Screaming Frog: five tools a small business would pick, and who should stay.

Every rival fact is a row of best_compared_sources.ALTERNATIVES with its own read date. The test numbers come from
data/windows-crawl-test-2026-12-22.json. We ran Check Engine and SiteOne Crawler; the page says we ran no other tool.
"""
from datetime import date
from html import escape
import json
from pathlib import Path

from best_compared_layout import checked
from best_compared_sources import ALTERNATIVES, READ_ALT
from render import (COMPETITORS, DATA, N_CHECKS, N_LANES, PRICE_COMPACT, REFUND_DAYS, buy_block, check_engine_answer, render)
from windows_test import CE, CE_SECONDS, DAY, SITE_TESTED, SO, SO_SECONDS, count, machine_words

_SHOWN = json.loads((DATA / 'home-result.json').read_text(encoding='utf-8'))
_SF = next(t for t in ALTERNATIVES if t.name == 'Screaming Frog SEO Spider')
_SF_PRICE = COMPETITORS['screaming-frog']
_SF_DAY = date.fromisoformat(_SF_PRICE['price_checked'])
# The row's price and day are the ones competitors.csv keeps for every other page.
assert f"${_SF_PRICE['annual_low']} a year" in _SF.price and _SF.read == f'{_SF_DAY.day} {_SF_DAY:%B %Y}', 'Screaming Frog row differs'
_FREE_CAP = '500'
assert f'{_FREE_CAP} URLs a crawl' in _SF.free
OWNERSHIP = ('We make Check Engine, one of the tools listed here. We describe every tool from its own pages, read on '
             f'{READ_ALT} (Screaming Frog on {_SF.read}), and we earn money when you buy Check Engine.')


def _table():
    """Our own row sits in alphabetical order with the rest."""
    ours = ('Check Engine SEO', f'Paid once. {PRICE_COMPACT}.', 'Mac (Apple silicon or Intel) and Windows',
            'Your score, every problem by name, and the main one with its fix.', 'A list of repairs in the order to do them.',
            '<a href="/pricing/">Check Engine pricing</a>.')
    rows = [ours] + [(t.name, t.price, t.kind, t.free, t.feature,
                      ', '.join(f'<a href="{escape(url)}" rel="nofollow noopener">{escape(label)}</a>' for label, url in t.sources)
                      + f'. Read {t.read}.') for t in ALTERNATIVES]
    cells = ''.join(f'<tr data-tool="{escape(name)}"><th scope="row">{escape(name)}</th><td>{escape(price)}</td><td>{escape(runs)}</td>'
                    f'<td>{escape(free)}</td><td>{escape(suits)}</td><td>{source}</td></tr>'
                    for name, price, runs, free, suits, source in sorted(rows, key=lambda r: r[0].casefold()))
    return ('<div class="wrap-tbl"><table class="cmp"><caption>Screaming Frog and five alternatives</caption>'
            '<thead><tr><th scope="col">Tool</th><th scope="col">Price</th><th scope="col">Where it runs</th>'
            '<th scope="col">Free version</th><th scope="col">Good for</th><th scope="col">Dated sources</th></tr></thead>'
            f'<tbody>{cells}</tbody></table></div>\n<p class="verified-note">In alphabetical order, not ranked.</p>')


def _sections():
    return '\n'.join(f'<section data-rival="{escape(t.name)}"><h3>{escape(t.name)}</h3>\n<p>{escape(t.detail)}</p>\n'
                     f'{checked(t.name, *t.sources, read=t.read)}</section>' for t in ALTERNATIVES if t is not _SF)


def _found():
    """What one tool named and the other did not, and what both named. Counts come from the two reports."""
    only_siteone = (
        f"Security headers missing on all {SO['pages_without_hsts_and_csp']} pages it read, two of them marked critical.",
        f"A server that still accepts two old versions of the secure connection, TLS {' and '.join(SO['old_tls'])}.",
        f"{count(SO['pages_without_form_labels'], 'page', 'pages').capitalize()} with a form field that has no label, which matters to people using a screen reader.",
        f"{count(SO['pages_with_skipped_heading_levels'], 'page', 'pages').capitalize()} that skips a heading level.")
    ours = {t['title'] for t in CE['titles']}
    wanted = ('1 page that sells has only one internal link pointing to it', '8 pages across 4 groups target the same search as each other',
              '38 large images have no screen size hints', '2 pages have Q&A content with no FAQ markup')
    assert set(wanted) <= ours, 'the Check Engine findings quoted here are not in the test file'
    items = lambda values: '<ul>' + ''.join(f'<li>{escape(v)}</li>' for v in values) + '</ul>'
    return (f'<h3>Only SiteOne reported</h3>\n{items(only_siteone)}\n<h3>Only Check Engine reported</h3>\n'
            f'{items(w + "." for w in wanted)}')


def sf_alternatives() -> Path:
    body = f'''
<p id="one-time-price">{check_engine_answer()}</p>
<p class="ownership">{OWNERSHIP}</p>
<p id="measured-answer">Instead of Screaming Frog, use Check Engine for a list of repairs in order, SiteOne Crawler for a free technical report,
or BumbleCrawl for a full crawler bought once. If your site has fewer than {_FREE_CAP} URLs and you like reading crawl data,
stay with Screaming Frog, because its free version may be all you need.</p>
<p id="rival-price">Screaming Frog SEO Spider lists {_SF.price.rstrip('.')} (read {_SF.read}).</p>
<h2>Which one fits you</h2>
<ul>
<li><strong>You want to know what to fix first, on a Mac or a PC:</strong> Check Engine.</li>
<li><strong>You want to pay nothing, and technical reports do not put you off:</strong> SiteOne Crawler.</li>
<li><strong>You want what a crawler gives you, without a yearly bill:</strong> BumbleCrawl.</li>
<li><strong>You want nothing to install, and your backlinks as well:</strong> Ahrefs Free.</li>
<li><strong>You write audits for clients:</strong> Sitebulb.</li>
</ul>
{_table()}
<h2>Who should stay with Screaming Frog</h2>
<p>Stay if crawling is your job. Screaming Frog is the better choice for raw crawl data, custom extraction and very large sites, and Check Engine has no custom extraction.
Stay, too, if the free version covers your whole site. Switch if you open the crawl, see thousands of rows and still do not know what to do next.</p>
{checked('Screaming Frog', *_SF.sources, read=_SF.read)}
<h2>We ran two of them on the same site</h2>
<p data-run-summary="true">On {DAY} we ran Check Engine {CE['version']}, the free version, and SiteOne Crawler {SO['version']} on <strong>{SITE_TESTED}</strong>, a site we own.
Both ran on {machine_words()}. We did not run the other tools on this page.</p>
<p>Check Engine read {CE['addresses']} addresses in {CE_SECONDS} seconds, scored the site {CE['score']} out of 100 and named {CE['problems']} problems.
SiteOne read {SO['pages']} pages in {SO_SECONDS} seconds and scored it {SO['score']} out of 10. Its report did not include the site's {CE['translated_pages']} translated pages.</p>
{_found()}
<p>Both flagged older image formats and the length of some page descriptions. Neither found a broken page.
So SiteOne is the better free pick for a security and accessibility list. Check Engine is the better pick for pages that compete with each other or are hard to reach.
See <a href="/best/seo-crawler-for-windows/">the time and memory each one used on Windows</a>.</p>
<figure class="shot"><img src="{_SHOWN['fix']['file']}" width="{_SHOWN['fix']['width']}" height="{_SHOWN['fix']['height']}" loading="lazy" decoding="async"
     alt="Check Engine showing the most important problem in full: {_SHOWN['shown']}, with why it matters, the fix and the code to paste">
<figcaption>What a fix looks like in the free version, here on our own company site, {_SHOWN['target']}.</figcaption></figure>
<h2>What you get with each alternative</h2>
{_sections()}
<div class="callout" id="check-engine"><h2>Check Engine: what to fix, in order</h2>
<p>Check Engine runs {N_CHECKS} checks across {N_LANES} areas on Mac and Windows, then puts the repairs in order by impact and effort.
You pay once, with no subscription and a {REFUND_DAYS}-day refund with no conditions.
The free version gives you the score, every problem by name and the main one with its fix. The license adds the fix for every problem, the order to do them in and reports to share.</p>
{buy_block('sf-alternatives-page', try_app='sf-alternatives-page-try-free', anchor=False)}</div>
<p>Next, read <a href="/vs/screaming-frog-alternative/">Check Engine and Screaming Frog side by side</a>,
<a href="/best/seo-audit-software-no-subscription/">the audit tools you pay for once</a> or
<a href="/best/free-seo-audit-tools/">the free audit tools and their limits</a>. For client work, see <a href="/best/white-label-seo-audit-tools/">reports with your own logo</a>.</p>
'''
    return render(cat='best', slug='screaming-frog-alternatives',
                  # The words "for Mac and Windows" stay: AI answers cited the page under this title (22 Nov 2026).
                  title='Screaming Frog alternatives for Mac and Windows (2026)',
                  h1='Screaming Frog alternatives for Mac and Windows',
                  desc='Five Screaming Frog alternatives for Mac and Windows: prices, free limits, who should stay, and what two of them found on the same site.',
                  crumb='<a href="/best/">SEO tools compared</a> / Screaming Frog alternatives',
                  body=body, modified="2026-12-22",
                  faq=[
                      ('Is there a free alternative to Screaming Frog?',
                       'Yes. SiteOne Crawler is free and open source on Windows, macOS and Linux. BumbleCrawl has every feature free up to 500 URLs a crawl, and Ahrefs Free audits sites you can verify as yours. Check Engine\'s free version gives a score, every problem by name and the main one with its fix.'),
                      ('Which Screaming Frog alternative can I buy once?',
                       'Check Engine and BumbleCrawl are both sold for one payment and run on Mac and Windows. Screaming Frog is sold by the year, and Sitebulb by the month or year.'),
                      ('Is Screaming Frog free for a small site?',
                       'Its free version crawls up to 500 URLs with no sign up (read ' + _SF.read + '). If your whole site fits under that, you may not need to pay for a crawler at all.'),
                  ])


if __name__ == '__main__':
    print(sf_alternatives())
