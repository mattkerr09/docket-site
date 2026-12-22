#!/usr/bin/env python3
"""Which SEO crawler to use on Windows: a pick by need, one timed crawl, and nine tools with dated prices.

Every rival fact is data in a single-quoted string with its own read date (verify_numbers reads triple-quoted prose). The time
and memory come from data/windows-crawl-test-2026-12-22.json, a run of Check Engine and SiteOne Crawler only.
"""
from html import escape
from pathlib import Path

from best_compared_sources import ALTERNATIVES, CRAWLERS, READ_ALT
from comparisons import source_link
from render import COMPETITORS, N_CHECKS, N_LANES, PRICE_COMPACT, REFUND_DAYS, buy_block, check_engine_answer, render
from windows_test import CE, CE_SECONDS, DAY, SITE_TESTED, SO, SO_SECONDS, cost_table, count, machine_words

READ_NEW = '22 November 2026'
READ_AGAIN = '21 December 2026'
OWNERSHIP = ('We make Check Engine, one of the tools listed here. We describe every tool from its own pages, on the dates in the table '
             'below, and we earn money when you buy Check Engine.')

_ROW = {t.name: t for t in ALTERNATIVES + CRAWLERS}


def _shared(name, runs, free=None):
    """A row whose price, sources and read date are kept in best_compared_sources."""
    t = _ROW[name]
    return (name, runs, t.price, free or t.free, t.sources, t.read)


def _rows():
    sf = COMPETITORS['screaming-frog']
    rows = [
        ('Check Engine SEO', 'Windows (64-bit) and Mac', None,
         'A full audit with no key: your score, every problem by name, and the main one with its fix.',
         (('Check Engine pricing', '/pricing/'),), DAY),
        ('Screaming Frog SEO Spider', 'Windows, macOS and Linux', f'${sf["annual_low"]} a year per user.',
         'Up to 500 URLs in one crawl, no sign up. A license removes that limit.',
         (('SEO Spider', 'https://www.screamingfrog.co.uk/seo-spider/'),), READ_NEW),
        ('Sitebulb', 'Windows 10 or 11, and Mac', 'Lite $18 a month with 10,000 URLs per audit; Pro $42 a month with 500,000.',
         'A 14-day free trial, no lasting free version.',
         (('Sitebulb pricing', 'https://sitebulb.com/subscriptions/pricing/index/'), ('System requirements', 'https://sitebulb.com/download/')), READ_NEW),
        _shared('SiteOne Crawler', 'Windows, macOS and Linux', 'All of it, as a desktop app or a command-line tool.'),
        _shared('BumbleCrawl', 'Windows, macOS and Linux'),
        _shared('Netpeak Spider', 'Windows and macOS', 'Up to 500 URLs a crawl.'),
        _shared('SEO PowerSuite WebSite Auditor', 'Windows, Apple and Linux'),
        ('SiteAuditLint', 'Windows', '$99 once for Pro with unlimited URLs; $159 once for Agency.',
         '100 URLs per crawl, basic checks and CSV export.',
         (('SiteAuditLint', 'https://www.siteauditlint.com/'),), READ_AGAIN),
        ('SEO Site Auditor (AppKatz)', 'Windows 10 and 11', '$9.99 once, with unlimited scans and reports.',
         'A 14-day free trial, no card.',
         (('SEO Site Auditor', 'https://appkatz.com/seo-site-auditor-website-audit-tool'),), READ_AGAIN),
    ]
    # Our own app first, and the page says why; the others in alphabetical order.
    return sorted(rows, key=lambda r: (r[0] != 'Check Engine SEO', r[0].casefold()))


def _table(rows):
    body = []
    for name, runs, sold, free, sources, read in rows:
        price = sold if sold is not None else f'Paid once. {PRICE_COMPACT}.'
        links = ', '.join(source_link(label, url) for label, url in sources)
        body.append(f'<tr data-tool="{escape(name)}"><th scope="row">{escape(name)}</th><td>{escape(price)}</td><td>{escape(runs)}</td>'
                    f'<td>{escape(free)}</td><td>{links}. Read {read}.</td></tr>')
    names = ', '.join(r[0] for r in rows[1:-1]) + ' and ' + rows[-1][0]
    return ('<div class="wrap-tbl"><table class="cmp"><caption>SEO crawlers and audit apps for Windows</caption>\n'
            '<thead><tr><th scope="col">Tool</th><th scope="col">Price</th><th scope="col">Where it runs</th>'
            '<th scope="col">Free version or trial</th><th scope="col">Dated sources</th></tr></thead>\n'
            f'<tbody>{"".join(body)}</tbody></table></div>\n'
            f'<p class="verified-note">Prices and limits for {escape(names)} come from their own pages, read on the dates in the last column. '
            'Check Engine is first because we make it; the rest are in alphabetical order, not ranked.</p>')


def _areas():
    """The area list Check Engine printed on the Windows machine, word for word."""
    rows = ''.join(f'<tr><th scope="row">{escape(area)}</th><td>{escape(result[:1].upper() + result[1:])}</td></tr>' for area, result in CE['areas'])
    return ('<div class="wrap-tbl"><table class="cmp"><caption>What Check Engine reported on the Windows machine, area by area</caption>'
            f'<thead><tr><th scope="col">Area</th><th scope="col">Result</th></tr></thead><tbody>{rows}</tbody></table></div>')


def build() -> Path:
    body = f'''
<p id="check-engine-answer">{check_engine_answer("Windows and Mac")}</p>
<p class="ownership">{OWNERSHIP}</p>
<p id="measured-answer">On Windows, use Check Engine if you want to be told what to fix first, and SiteOne Crawler if you want a free tool and can read a technical report.
Use Screaming Frog if crawling sites is your job. On the same Windows machine, Check Engine finished one of our sites in {CE_SECONDS} seconds and SiteOne in {SO_SECONDS}.</p>
<h2>Which crawler to pick on Windows</h2>
<ul>
<li><strong>A list of repairs in order, for one payment:</strong> Check Engine.</li>
<li><strong>Free, with security headers and accessibility checked too:</strong> SiteOne Crawler.</li>
<li><strong>Raw crawl data, custom extraction or a very large site:</strong> Screaming Frog.</li>
<li><strong>A crawler you buy once, on Windows, Mac or Linux:</strong> BumbleCrawl.</li>
<li><strong>The lowest one-time price, on Windows only:</strong> SEO Site Auditor.</li>
<li><strong>Visual audits for clients:</strong> Sitebulb.</li>
</ul>
<h2>Crawl time and memory on one Windows machine</h2>
<p data-run-summary="true">On {DAY} we crawled <strong>{SITE_TESTED}</strong>, a site we own, with Check Engine {CE['version']} and then SiteOne Crawler {SO['version']}.
The computer was {machine_words()}.</p>
{cost_table()}
<p>The two did different work, so this is not a straight race. SiteOne followed the site's download links and fetched the app installers too, {SO['total_mb']} MB in all.
Check Engine read {CE['translated_pages']} translated pages that SiteOne's report did not include. It is one run of each, on a cloud server. Your computer, your connection and the size of your site will change the time.</p>
<p>We did not run the other seven tools, so we give no speed or memory for them.</p>
<h2>What Check Engine shows you on Windows</h2>
<p>The free version gave the site {CE['score']} out of 100, grade {CE['grade']}, and named {CE['problems']} problems across these areas.</p>
{_areas()}
<p>SiteOne caught things Check Engine did not name: missing security headers, old TLS versions still switched on, {count(SO['pages_without_form_labels'], 'page', 'pages')} with an unlabeled form field and
{count(SO['pages_with_skipped_heading_levels'], 'page', 'pages')} that skipped a heading level. Check Engine caught pages competing for the same search and a sales page with only one link to it, which SiteOne did not.
Read <a href="/best/screaming-frog-alternatives/">what each tool found on that site</a>.</p>
<figure class="shot"><img src="/assets/app-plan.webp" width="1768" height="1104" loading="lazy" decoding="async"
     alt="Check Engine's repair plan: numbered items, each with how serious it is, how long it takes, how many pages it affects and the fix">
<figcaption>The full version puts every repair in order, with the time it takes and the fix written out.</figcaption></figure>
<h2>Nine SEO crawlers and audit apps for Windows</h2>
{_table(_rows())}
<h2>Two things to check before you install one</h2>
<p><strong>The page limit.</strong> A free version that stops partway leaves pages unread. Count your pages first, and remember that some tools count images and script files as well.</p>
<p><strong>Memory.</strong> A crawl shares your computer with everything else you have open. Sitebulb asks for 4GB of free memory and recommends 8GB (read {READ_NEW} on {source_link('its download page', 'https://sitebulb.com/download/')}).
In our run Check Engine never used more than {CE['peak_memory_mb']} MB.</p>
<div class="callout" id="check-engine"><h2>Try Check Engine on your own PC</h2>
<p>Check Engine runs {N_CHECKS} checks across {N_LANES} areas on Windows and Mac. You pay once, with no subscription and a {REFUND_DAYS}-day refund with no conditions.
Start with the free version. The license adds the fix for every problem, the order to do them in and the reports.</p>
{buy_block('best-windows-crawlers', try_app='best-windows-crawlers-try-free', anchor=False)}</div>
<p>To pay once and never renew, compare <a href="/best/seo-audit-software-no-subscription/">SEO audit software with no monthly subscription</a>.
For client work, see <a href="/best/white-label-seo-audit-tools/">tools that put your logo on the report</a> and
<a href="/for/agencies/">a sample agency report from Check Engine</a>.</p>
'''
    return render(
        cat='best', slug='seo-crawler-for-windows',
        title='Desktop SEO crawlers for Windows: prices and a timed test',
        h1='Which desktop SEO crawler should you use on Windows?',
        desc='Nine SEO crawlers for Windows with prices and free limits, plus the time and memory two of them used on the same site and the same machine.',
        crumb='<a href="/best/">SEO tools compared</a> / Desktop SEO crawlers for Windows',
        body=body, published="2026-11-22", modified="2026-12-22",
        faq=[
            ('What is a free desktop SEO crawler for Windows?',
             'SiteOne Crawler is free and open source. Screaming Frog, Netpeak Spider, SEO PowerSuite WebSite Auditor and BumbleCrawl each have a free version that stops at 500 URLs, and SiteAuditLint stops at 100. Check Engine\'s free audit needs no key and shows your score, every problem by name and the main one with its fix.'),
            ('Which of these Windows crawlers are sold for a one-time price?',
             'Check Engine, BumbleCrawl, SiteAuditLint and SEO Site Auditor are sold once. Netpeak Spider sells a lifetime license for $496 (read ' + READ_ALT + ') beside its monthly and yearly plans. Screaming Frog, Sitebulb and SEO PowerSuite are sold by the month or the year.'),
            ('Which of these also run on a Mac?',
             'Check Engine, Screaming Frog, Sitebulb, SiteOne Crawler, Netpeak Spider, SEO PowerSuite WebSite Auditor and BumbleCrawl all have a Mac version. SiteAuditLint and SEO Site Auditor are Windows apps.'),
        ])


def build_all() -> list[Path]:
    return [build()]
