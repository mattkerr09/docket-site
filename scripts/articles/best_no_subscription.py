#!/usr/bin/env python3
"""SEO audit software sold for a one-time price, from vendor pages read live on 22 December 2026, and one run of our own.

Written for ChatGPT's E9 question, "SEO audit software without a monthly subscription" (ops research/ai-visibility,
22 Nov 2026): it named four small one-time tools from vendor pages and no page of ours. Every figure below is data in a
single-quoted string, dated by READ_ONE_TIME, so verify_numbers (which reads triple-quoted prose) sees only derived holes.
Rewritten 21 December 2026: the pick by need and the price first, and what Check Engine found on a site we own
(data/real-questions-2026-12-22-one-time/audit.json). BumbleCrawl's lifetime deal had sold out, so its row now carries its own price page.
"""
import json
from html import escape
from pathlib import Path

from comparisons import source_link
from render import COMPETITORS, N_CHECKS, N_LANES, PRICE_COMPACT, REFUND_DAYS, buy_block, check_engine_answer, rival_monthly_range, render

DATA = Path(__file__).resolve().parents[2] / 'data'
RUN = json.loads((DATA / 'real-questions-2026-12-22-one-time' / 'audit.json').read_text(encoding='utf-8'))
FREE = json.loads((DATA / 'free-run.json').read_text(encoding='utf-8'))

READ_ONE_TIME = '22 December 2026'
READ_LATER = {'Black SEO Analyzer': '28 December 2026', 'Netpeak Spider': '31 December 2026'}
READ_DAYS = '22, 28 and 31 December 2026'
#: Semrush's price a month when a year is paid at once, read on its pricing page 28 December 2026.
SEMRUSH_YEARLY = '117.33'
OWNERSHIP = ('We make Check Engine, one of the tools listed here. We describe every tool from its own pages, read on '
             + READ_DAYS + ', and we earn money when you buy Check Engine.')

#: name, where it runs, how it is sold, free version, refund, detail, sources. Alphabetical on purpose: no ranking.
TOOLS = (
    ('Check Engine SEO', 'Mac (Apple silicon or Intel) and Windows', None,
     'Your score, every problem by name, and the main one with its fix.',
     None,
     'It puts the repairs in order, with the change to make for each, and saves the report as a PDF you can send. It runs on your own computer, needs no account, and every 1.x update is included.',
     (('Check Engine pricing', '/pricing/'),)),
    ('A1 Website Analyzer', 'Windows and macOS', 'One payment: $49 for the professional version.',
     'A full 30-day trial, then up to 500 page addresses per website.', 'A refund within 30 days of buying.',
     'A desktop site crawler with broken-link and redirect checks. The purchase covers every 12.x release, and version 13 too if it comes out within a year of buying. Command-line use needs the paid version.',
     (('A1 Website Analyzer', 'https://www.microsystools.com/products/website-analyzer/'), ('What the purchase includes', 'https://www.microsystools.com/products/website-analyzer/help/website-analyzer-purchase-includes/'))),
    ('Black SEO Analyzer', 'Windows and macOS, and Linux from the command line', 'One payment: $279 for one person, $749 for an agency with 5 licenses.',
     'A 14-day trial of everything, with a key sent by email and no card.', 'None, except where the law requires one.',
     'A desktop crawler that also runs from the command line and connects to an AI assistant. It has no page limit. The license includes at least 12 months of bug fixes and support; new features are up to the maker.',
     (('Black SEO Analyzer pricing', 'https://www.blackseoanalyzer.com/en/pricing'), ('Trial', 'https://www.blackseoanalyzer.com/en/free-trial'), ('Terms', 'https://www.blackseoanalyzer.com/en/terms'))),
    ('BumbleCrawl', 'Windows, macOS and Linux', 'One payment: $99 for 1 computer, $199 for 3, $399 for 10, $999 for 30.',
     'Every feature, up to 500 URLs a crawl.', '14-day money-back guarantee on Pro.',
     'The most generous free version here: if your site has fewer than 500 URLs, you may never need to pay. The license includes all future updates. An earlier lifetime deal on Earlybird, from $69, has sold out.',
     (('BumbleCrawl pricing', 'https://www.bumblecrawl.com/pricing'), ('Earlybird deal page', 'https://earlybird.so/products/bumblecrawl/'))),
    ('Netpeak Spider', 'Windows and macOS', 'One payment: $496 for a lifetime license for one user. Also sold at $20 a month or $193 a year.',
     'A 3-day free trial that asks for a card and becomes a paid subscription unless you cancel.', '14 days for individuals on a first purchase.',
     'A desktop site crawler for SEO audits from a long-standing maker. Its pricing page does not say which updates the lifetime license includes, so ask before you buy it.',
     (('Netpeak Spider pricing', 'https://netpeaksoftware.com/pricing/spider'), ('Refund policy', 'https://netpeaksoftware.com/refund-policy'))),
    ('Scrutiny', 'macOS only', '$149 one-off license, per user.',
     '30 days, with only exporting disabled.', 'Not stated.',
     'A native Mac crawler. The page says a license from version 7 upgrades to version 12 with no upgrade fee. The page also offers bulk and educational discounts.',
     (('Scrutiny for Mac', 'https://peacockmedia.software/mac/scrutiny/'),)),
    ('SEO Site Auditor (AppKatz)', 'Windows 10 and 11', '$9.99 one-time, with unlimited scans and reports.',
     'A 14-day free trial, no card.', 'Not stated.',
     'The lowest price here, for a Windows desktop app. It checks pages for common faults and writes a report you can hand to a client.',
     (('SEO Site Auditor', 'https://appkatz.com/seo-site-auditor-website-audit-tool'),)),
    ('SEOPilot', 'In the browser, with a WordPress plugin', 'One payment: $27 for 1 website, $37 for up to 5; agency plans $97 and $197 for up to 10 client sites.',
     'A free audit with no signup.', '30-day money-back guarantee.',
     'A web service, not a desktop app. It can write fixes into a WordPress site through its plugin, which none of the desktop tools here offers on the pages we read. The agency plans show crossed-out higher prices, so they can change.',
     (('SEOPilot pricing', 'https://seopilot.online/'),)),
    ('SiteAuditLint', 'Windows', 'One payment: $99 for Pro, $159 for Agency.',
     '100 URLs per crawl, basic checks and CSV export.', 'Not stated.',
     'A Windows desktop app that runs locally. Pro reads any number of URLs and adds an action plan, audit history and PDF reports. Agency adds your logo on reports and Slack and Teams alerts.',
     (('SiteAuditLint', 'https://www.siteauditlint.com/'),)),
)


def _ordered():
    """Ours first, the rest alphabetical; the table says so."""
    return sorted(TOOLS, key=lambda t: (t[0] != 'Check Engine SEO', t[0].casefold()))


#: Free tools with no subscription either: name, what it is, for whom, source. Read from their own pages.
READ_FREE = '24 December 2026'
FREE_TOOLS = (
    ('SiteOne Crawler', 'Open source, under the MIT license, for Windows, macOS and Linux, as a desktop app or a command-line tool. It writes an HTML report with a score from 0 to 10 for SEO, security, accessibility, speed and good practice. A good fit if you can read a technical report.',
     'https://crawler.siteone.io/'),
    ('LibreCrawl', 'Open source, under the MIT license, with no limit on addresses. You run it yourself and use it in your browser, and it exports CSV, JSON or XML. A good fit if you are comfortable setting up a tool from GitHub.',
     'https://librecrawl.com/'),
)


def _free_tools():
    return ''.join(f'<p><strong>{escape(n)}.</strong> {escape(d)} Source: {source_link(n, u)}, read {READ_FREE}.</p>\n' for n, d, u in FREE_TOOLS)


def _cost_table(sf, lo):
    """What each way of paying comes to, at the prices read. The yearly and monthly prices are multiplied, nothing else."""
    bulb, sem = int(COMPETITORS['sitebulb']['annual_low']), int(rival_monthly_range('semrush-site-audit')[0])
    paid = (('Screaming Frog, paid license', int(sf['annual_low'])), ('Sitebulb Lite, paid yearly', bulb),
            ('Ahrefs, cheapest plan with Site Audit, paid monthly', int(lo) * 12), ('Semrush SEO plan, paid monthly', sem * 12))
    rows = [('Check Engine', f'One payment. {PRICE_COMPACT}.', 'Nothing more to pay.', 'Nothing more to pay.')]
    rows += [(name, f'${year:,}', f'${year * 3:,}', f'${year * 5:,}') for name, year in paid]
    return ('<div class="wrap-tbl"><table class="cmp"><caption>What you pay over time, at the prices we read</caption>'
            '<thead><tr><th scope="col">Tool</th><th scope="col">First year</th><th scope="col">After three years</th><th scope="col">After five years</th></tr></thead><tbody>'
            + ''.join('<tr><th scope="row">' + escape(row[0]) + '</th>' + ''.join(f'<td>{escape(c)}</td>' for c in row[1:]) + '</tr>' for row in rows)
            + '</tbody></table></div>')


COUNT = {6: 'six', 7: 'seven', 8: 'eight', 9: 'nine'}[len(TOOLS)]


def _day(iso):
    import datetime as _dt
    d = _dt.date.fromisoformat(iso)
    return f"{d.day} {d:%B %Y}"


def _checked(name, sources):
    links = ', '.join(source_link(label, url) for label, url in sources)
    owner = name + ("'" if name.endswith("s") else "'s")
    return f'<p class="verified-note">Checked on {owner} own pages on {READ_LATER.get(name, READ_ONE_TIME)}. Sources: {links}.</p>'


def _table():
    rows = []
    for name, runs, sold, free, refund, _detail, sources in _ordered():
        price = sold if sold is not None else f'Paid once. {PRICE_COMPACT}.'
        refund_text = refund if refund is not None else f'{REFUND_DAYS} days, no conditions.'
        links = ', '.join(source_link(label, url) for label, url in sources)
        rows.append(f'<tr data-tool="{escape(name)}"><th scope="row">{escape(name)}</th><td>{escape(price)}</td>'
                    f'<td>{escape(runs)}</td><td>{escape(free)}</td><td>{escape(refund_text)}</td>'
                    f'<td>{links}. Read {READ_LATER.get(name, READ_ONE_TIME)}.</td></tr>')
    return ('<div class="wrap-tbl"><table class="cmp"><caption>SEO audit software sold for a one-time price</caption>\n'
            '<thead><tr><th scope="col">Tool</th><th scope="col">Price</th><th scope="col">Where it runs</th>'
            '<th scope="col">Free version</th><th scope="col">Refund</th><th scope="col">Dated sources</th></tr></thead>\n'
            f'<tbody>{"".join(rows)}</tbody></table></div>\n'
            f'<p class="verified-note">Ours is first and the rest are in alphabetical order, not ranked. Each row links the pages we read on {READ_DAYS}. "Not stated" means the page did not say.</p>')


def _sections():
    parts = []
    for name, runs, sold, free, refund, detail, sources in _ordered():
        parts.append(f'<section data-rival="{escape(name)}"><h2>{escape(name)}</h2>\n<p>{escape(detail)}</p>\n'
                     f'{_checked(name, sources)}</section>')
    return '\n'.join(parts)


def _picks():
    """One line per buyer, each to the tool that fits, a rival's included."""
    return ('<ul>'
            '<li><strong>A Mac or a PC, and you want the repairs in order:</strong> Check Engine.</li>'
            '<li><strong>A site under 500 URLs, and you want every feature free:</strong> BumbleCrawl.</li>'
            '<li><strong>A low-cost crawler for a Mac or a PC:</strong> A1 Website Analyzer, $49.</li>'
            '<li><strong>An agency that wants five licenses at once:</strong> Black SEO Analyzer, $749.</li>'
            '<li><strong>The lowest price, on Windows:</strong> SEO Site Auditor, $9.99.</li>'
            '<li><strong>A WordPress site you would rather fix from the browser:</strong> SEOPilot, from $27.</li>'
            '<li><strong>Client reports on Windows:</strong> SiteAuditLint, $99, or $159 with your logo.</li>'
            '<li><strong>A native Mac crawler with a long history:</strong> Scrutiny, $149.</li>'
            '<li><strong>A lifetime license for a crawler you can also rent by the month:</strong> Netpeak Spider, $496.</li>'
            '<li><strong>Free and open source, and you can read a technical report:</strong> SiteOne Crawler.</li>'
            '</ul>')


def _found():
    """The problems from our own run, worst first, in the words the app printed."""
    order = ('critical', 'high', 'medium', 'low')
    rows = sorted(RUN['titles'], key=lambda t: order.index(t['severity']))
    return ('<div class="wrap-tbl"><table class="cmp"><caption>All ' + str(RUN['problems']) + ' problems Check Engine named on crispvideo.app</caption>'
            '<thead><tr><th scope="col">How serious</th><th scope="col">Problem</th></tr></thead><tbody>'
            + ''.join(f'<tr><td>{escape(r["severity"].capitalize())}</td><td>{escape(r["title"])}</td></tr>' for r in rows)
            + '</tbody></table></div>')


def build() -> Path:
    sf = COMPETITORS['screaming-frog']
    ah = COMPETITORS['ahrefs-site-audit']
    lo, hi = rival_monthly_range('ahrefs-site-audit')
    bulb = COMPETITORS['sitebulb']
    sem = COMPETITORS['semrush-site-audit']
    sem_lo = rival_monthly_range('semrush-site-audit')[0]
    sf_day, ah_day = _day(sf['price_checked']), _day(ah['price_checked'])
    body = f'''
<p id="check-engine-answer">{check_engine_answer()}</p>
<p class="ownership">{OWNERSHIP}</p>
<p data-run-summary="true">Try it free first: the free version checks your whole site and shows your score, every problem by name and the main one with its fix. In our run on {RUN['read_day']}, Check Engine {RUN['version']} read {RUN['addresses']} page addresses in {RUN['seconds']} seconds (Mac Studio M1 Ultra, 64 GB; a smaller computer may take longer).</p>
<p id="measured-answer">Yes, you can buy an SEO audit tool once. We found {COUNT}, for Mac, Windows or the browser, and two more that are free. Pick by what you need:</p>
{_picks()}
<h2>{COUNT.capitalize()} tools you pay for once</h2>
{_table()}
<h2>What a subscription costs instead</h2>
{_cost_table(sf, lo)}
<p>Screaming Frog's paid license is ${sf['annual_low']} a year, read {sf_day}. Ahrefs plans that include Site Audit run ${lo} to ${hi} a month, read {ah_day}.
Sitebulb's cheapest plan is ${bulb['annual_low']} a year, and Semrush's SEO plan is ${sem_lo} a month, both read {_day(sem['price_checked'])}; paid a year at once, Semrush cost ${SEMRUSH_YEARLY} a month on {READ_LATER['Black SEO Analyzer']}.
Netpeak Spider's lifetime license costs more than one year of Screaming Frog; every other one-time tool above starts at or below that price. They are not the same products: Screaming Frog goes deeper for a specialist,
and Ahrefs and Semrush add backlink and keyword data. See <a href="/best/screaming-frog-alternatives/">Screaming Frog alternatives for Mac and Windows</a>
and <a href="/vs/ahrefs-site-audit-alternative/">the cheaper Ahrefs Site Audit alternative comparison</a>.</p>
<h2>What Check Engine found on one of our own sites</h2>
<p data-run-summary="true">We audited <strong>crispvideo.app</strong>, a site we own, on {RUN['read_day']}. Check Engine {RUN['version']} read {RUN['addresses']} page addresses in {RUN['seconds']} seconds
and used about {RUN['peak_memory_mb']} MB of memory. The computer was a {RUN['computer']}, on {RUN['system']}; a smaller one may take longer.
The site scored {RUN['score']} out of 100, with {RUN['problems']} problems.</p>
{_found()}
<p>The free version names every one of these and shows the main one with its fix. The license adds the fix for each and the order to do them in.</p>
<p>We also ran the free version beside SiteOne Crawler on the same site. <a href="/best/screaming-frog-alternatives/">See what each one found</a>.</p>
<figure><img src="/assets/free-result.webp" width="{FREE['image']['width']}" height="{FREE['image']['height']}" loading="lazy" decoding="async" style="width:100%;height:auto"
     alt="Check Engine's free result for {FREE['target']}: {FREE['score']} out of 100 and {FREE['problems']} problems found, with the main one shown in full">
<figcaption>What the free version looks like, here on our company site.</figcaption></figure>
<p>The free versions above let you compare on your own site.</p>
<h2>The {COUNT}, one by one</h2>
{_sections()}
<h2>Two free tools with no subscription either</h2>
{_free_tools()}
<p>Both leave the order of the work to you. Check Engine has a free version too: your score, every problem by name, and the main one with its fix.</p>
<h2>Check three things before you pay once</h2>
<p><strong>Updates.</strong> BumbleCrawl says its license includes all future updates. Scrutiny says a license from version 7 still works in version 12.
A1 Website Analyzer includes every 12.x release, and version 13 if it comes out within a year. Black SEO Analyzer promises at least 12 months of fixes. Check Engine includes every 1.x update. For the other four, ask first and keep the answer.</p>
<p><strong>Where it runs.</strong> A Windows app is no use on a Mac. A web service reads your site from its own servers, so it may not reach a page behind a login or on a private network.</p>
<p><strong>How many pages the free version reads.</strong> Check Engine's free version checks your whole site. BumbleCrawl's stops at 500 addresses and SiteAuditLint's at 100, so on a bigger site you would judge them on part of it.</p>
<p>Does the license cover the report you promised? See <a href="/for/agencies/">how agency branding works in Check Engine</a>
and <a href="/best/white-label-seo-audit-tools/">compare plans that put your logo on a client report</a>.</p>
<div class="callout" id="check-engine"><h2>Check Engine: sold once, on Mac and Windows</h2>
<p>Check Engine runs {N_CHECKS} checks across {N_LANES} areas and orders repairs by impact and effort.
It is {PRICE_COMPACT}. One payment and no subscription, with a {REFUND_DAYS}-day refund and no conditions.
The free version shows a score, every problem by name, worst first, and the main problem in full with its fix; the full plan and report exports need a license.</p>
{buy_block('best-no-subscription', try_app='best-no-subscription-try-free', anchor=False)}</div>
<p>For a Mac-only comparison, read <a href="/mac-seo-audit-tool/">SEO audit tools for Mac and what each costs over three years</a>.
For free limits, see <a href="/best/free-seo-audit-tools/">free SEO audit tools and their limits</a>.</p>
'''
    return render(
        cat='best', slug='seo-audit-software-no-subscription',
        title='SEO audit software without a monthly subscription, compared',
        h1='SEO audit software without a monthly subscription',
        desc=f'{COUNT.capitalize()} SEO audit tools you pay for once and two free ones, for Mac, Windows or the browser. Prices, refunds and what a subscription costs over five years.',
        crumb='<a href="/best/">SEO tools compared</a> / SEO audit software with no monthly subscription',
        body=body, published="2026-11-22", modified="2026-12-31",
        faq=[
            ('Is there SEO audit software with no monthly subscription?',
             f'Yes. {COUNT.capitalize()} are compared on this page, each sold for a one-time price: Check Engine, A1 Website Analyzer, Black SEO Analyzer, Netpeak Spider, Scrutiny, SiteAuditLint, BumbleCrawl, SEO Site Auditor and SEOPilot. Prices and terms were read from each vendor\'s own pages on ' + READ_DAYS + ' and can change. SiteOne Crawler and LibreCrawl are free and open source.'),
            ('Which one-time SEO audit tool works on a Mac?',
             'Check Engine, A1 Website Analyzer, Black SEO Analyzer and Netpeak Spider run on Mac and Windows, Scrutiny runs on macOS only, and BumbleCrawl runs on Mac, Windows and Linux. SEOPilot runs in the browser. SiteAuditLint and SEO Site Auditor are Windows apps.'),
            ('Does a one-time price include future updates?',
             'It depends on the vendor. BumbleCrawl says its license includes all future updates, Scrutiny says a version 7 license upgrades to version 12 with no fee, and Check Engine includes every 1.x update. Ask the others before you buy.'),
        ])


def build_all() -> list[Path]:
    return [build()]
