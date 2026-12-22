#!/usr/bin/env python3
"""Crawler comparison from the vendor readings dated by best_compared_sources.READ."""
import json
from pathlib import Path

from best_compared_layout import checked, disclosure, method, sections, table
from best_compared_sources import CRAWLERS, READ
from comparisons import source_link
from render import DATA, N_CHECKS, N_LANES, PRICE_COMPACT, REFUND_DAYS, _human_date, buy_block, check_engine_answer, price_sentence, render, speed_words

_RUN = json.loads((DATA / 'free-run.json').read_text())
_LIMITS = json.loads((DATA / 'limits.json').read_text())
#: Sold once, not by the month. Read on each maker's own page on 21 December 2026 (this Mac's date): Netpeak's Spider plans
#: page (Lifetime, 1 user, $496 "forever"), Audra's home page, Scrutiny's page ("One-off purchase: 149 USD"; the $86.25 in
#: its HTML is a commented-out Black Friday block no visitor sees), and the MIT licence on both GitHub projects.
_ONCE_READ = '21 December 2026'
_ONCE = (
    ('Netpeak Spider', 'https://netpeaksoftware.com/pricing/spider', 'Windows and Mac, $496 for a lifetime license for one user.'),
    ('Audra', 'https://audra.richexplorer.com/', 'Mac and Windows, $19 for the first 100 users, then $49. Free updates cover version 1.'),
    ('Scrutiny', 'https://peacockmedia.software/mac/scrutiny/', 'Mac only, $149 for a one-off license.'),
    ('SiteOne Crawler', 'https://github.com/janreges/siteone-crawler', 'Windows, Mac and Linux, free and open source.'),
    ('LibreCrawl', 'https://github.com/PhialsBasement/LibreCrawl', 'free and open source.'),
)
_SF = next(t for t in CRAWLERS if t.name == 'Screaming Frog SEO Spider')


def sf_alternatives() -> Path:
    from pages import free_result_figure

    # 21 Dec 2026: the app, what it runs on and its live price come first, then who we are. AI answers and search results
    # quote the opening lines, and the price used to start about sixty words down.
    body = f'''
<p id="one-time-price">{check_engine_answer()}</p>
{disclosure(read=READ)}
<h2 id="pay-once">Screaming Frog alternatives you pay for once</h2>
<ul>
<li><strong>Check Engine SEO</strong> (ours): Mac and Windows, one payment. {price_sentence()}</li>
{''.join(f'<li><strong>{source_link(name, url)}:</strong> {text}</li>' for name, url, text in _ONCE)}
</ul>
<p>Prices read on each maker's own page on {_ONCE_READ}. This is a list, not a ranking.</p>
<p id="measured-answer">Screaming Frog alternatives differ in where they run, their crawl limits and the way you pay.
{source_link('Screaming Frog SEO Spider', 'https://www.screamingfrog.co.uk/seo-spider/')} allows 500 URLs per free crawl.
Compare that allowance with your URL list, then decide whether a desktop crawl, cloud audit or continuous monitor fits your work.</p>
<p id="rival-price">Screaming Frog SEO Spider lists {_SF.price.rstrip('.')} (read {READ}).</p>
{checked('Screaming Frog', ('SEO Spider', 'https://www.screamingfrog.co.uk/seo-spider/'))}
{method('crawl coverage and the stated audit features', 'The reference crawler stays in the table. A continuous monitor and a one-off crawl answer different questions.', read=READ)}
<h2>Crawlers and monitors side by side</h2>
<p>The year comparison uses the entry paid plan. Netpeak and SE Ranking use regular prices, so a checkout offer does not decide the order.
Semrush's year amount is twelve times its annual-billing monthly figure. A missing price is left unknown.</p>
{table(CRAWLERS, 'Screaming Frog and alternative crawl setups')}
{sections(CRAWLERS)}
<h2>Choose the work before the software</h2>
<p>For a crawl from your own computer, compare the desktop rows. For repeat checks that do not depend on your computer being awake, look at the cloud tools and ask about scheduling.
If server logs are part of the question, the rows that name log analysis give you a different starting point from a page-only audit.</p>
<p>A crawl total and a monthly allowance are different limits. Write down the size of each site, how often you will repeat the audit and how many users need access.
If a free result stops at its cap, record the unchecked pages before drawing a conclusion about the whole site.</p>
<div class="callout" id="check-engine"><h2>Check Engine: our local fix plan</h2>
<p><strong>At a glance:</strong> {PRICE_COMPACT}, one payment and no subscription. Mac (Apple silicon or Intel) and Windows.
A technical SEO audit that finds broken links and other problems, then ranks what to fix first. {REFUND_DAYS}-day refund, no conditions.</p>
<p>Check Engine runs {N_CHECKS} checks across {N_LANES} areas on Mac and Windows and orders repairs by impact and effort.
Its default crawl is {_LIMITS['ui_default_pages']} pages with a {_LIMITS['wall_clock_minutes']}-minute limit; both can be raised.
It has no custom extraction. It renders a sample of pages in WebKit rather than rendering every page.</p>
{free_result_figure()}
<p>Our <a href="/vs/screaming-frog-alternative/">published free audit</a>, recorded on {_human_date(_RUN['date'])} on our own company site, read {_RUN['pages']} pages in {speed_words(_RUN['seconds'])} and found {_RUN['problems']} problems.
The score was {_RUN['score']} out of 100. This small run does not show large-site coverage, and we did not run the rivals for this comparison.</p>
<p>The free app shows a score, counts and the main problem with its fix. The full repair plan and reports need a license.
Scheduled re-audits run only while the app is open and the computer is awake.</p>
{buy_block('sf-alternatives-page', try_app='sf-alternatives-page-try-free', anchor=False)}</div>
<h2>Check a result you can verify</h2>
<p>Crawl the same known pages with the same start address. Keep settings with each result.
Check whether the report explains a real fault you can reproduce, then repeat the crawl after fixing it.
This page compares stated facts, so it does not award points for speed, accuracy or the number of findings.</p>
<p>For repeat audits across several sites, <a href="/vs/ahrefs-site-audit-alternative/">estimate monthly credits with the Ahrefs crawl worksheet</a>.</p>
<p>For a smaller task, see <a href="/best/free-seo-audit-tools/">free audit tools and limits</a>.
For report branding, read <a href="/best/white-label-seo-audit-tools/">white-label tools compared</a>.
For crawlers that run on Windows, read <a href="/best/seo-crawler-for-windows/">best desktop SEO crawler for Windows, compared</a>.
For audit software sold once instead of monthly, read <a href="/best/seo-audit-software-no-subscription/">SEO audit software with no monthly subscription</a>.</p>
'''
    return render(cat='best', slug='screaming-frog-alternatives',
                  # 22 Nov 2026 (AI visibility, CEO go): ChatGPT's E3 named us from the 5 Nov version of this page, titled "for
                  # Mac and Windows (2026)"; the 20 Nov retitle had dropped those words, and E2 (for Mac) cited no page of ours.
                  title='Screaming Frog alternatives for Mac and Windows (2026)',
                  h1='Screaming Frog alternatives for Mac and Windows',
                  desc=f'Screaming Frog alternatives for Mac and Windows: prices, one-time or subscription, free limits, desktop or cloud. Vendor pages read {READ}.',
                  crumb='<a href="/best/">SEO tools compared</a> / Screaming Frog alternatives',
                  body=body, modified="2026-12-21",
                  faq=[
                      ('What should I record before trying another crawler?',
                       'Save the start address, settings, pages you expect to reach and any known faults. Use the same small set of pages when checking each result.'),
                      ('Does a monthly crawl allowance describe one audit?',
                       'It may be shared across several runs. Read the plan\'s project cap as well as the monthly total, then leave room for a repeat audit after repairs.'),
                      ('How should I compare a monitor with a desktop crawl?',
                       'Write down whether you need a single snapshot or repeated checks. Ask what happens when your computer is off and how long the service keeps earlier results.'),
                  ])


if __name__ == '__main__':
    print(sf_alternatives())
