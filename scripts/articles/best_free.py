#!/usr/bin/env python3
"""The comparison directory and the free audit allowances guide."""
from __future__ import annotations

import json
import re
import sys
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from best_compared_layout import disclosure, method
from comparisons import source_link
from real_questions_sources import READINGS
from ahrefs_first_screen import FREE, FREE_CREDITS  # noqa: E402
from render import CHROME_ADDON, DATA, FREE_LINE, PRICE_COMPACT, _human_date, buy_block, render, with_next_step  # noqa: E402

_RUN = json.loads((DATA / "free-run.json").read_text())
_LARGE = json.loads((DATA / "real-questions-2026-12-22-one-time" / "audit.json").read_text(encoding="utf-8"))

#: Ahrefs, Semrush, Google and PageSpeed Insights read live again on 21 December: every free limit and price below unchanged.
#: Screaming Frog's site answered our reader with a bot check that day, so its rows keep the last day a person read them.
READ = '21 December 2026'
READ_SPIDER = '22 November 2026'
_READ_BOTH = f'{READ} (Screaming Frog on {READ_SPIDER})'


def checked(company: str, *sources: tuple[str, str], read: str = READ) -> str:
    links = ', '.join(source_link(label, url) for label, url in sources)
    owner = company + ("'" if company.endswith("s") else "'s")
    return f'<p class="verified-note">Checked on {owner} own pages on {read}. Sources: {links}.</p>'


_SF_YEAR = re.search(r"\$\d+", READINGS["rq-screaming-frog"][1][0]).group()


#: 22 Nov 2026 (AI visibility, CEO go, fix 3): ChatGPT's E6 and E10 ("free website SEO audit tool", "how to check my website for
#: technical SEO issues for free") named Seobility, SEOptimer and PageSpeed Insights beside Screaming Frog, Ahrefs and Search Console,
#: and this page covered only the last three. Every figure is single-quoted data with its own reading date (verify_numbers reads
#: triple-quoted prose). Readings: docket-competitors.md, 22 Nov 2026 entry on the free-tool checks; Seobility's own pages again on 21 December.
#: SEOptimer left on 22 December: its price was 43 days old and its site refuses our reader.
_MORE_FREE = (
    ('Seobility SEO Checker', 'Analyzes any single web page for free, with no account named on the page read.',
     'A full-site audit is a Premium feature: a free 14-day trial, then $69.90 a month, or 59.90 euros plus VAT, depending on the currency you choose.',
     (('SEO Checker', 'https://www.seobility.net/en/seocheck/'), ('Seobility pricing', 'https://www.seobility.net/en/pricing/')), '21 December 2026'),
    ('PageSpeed Insights', 'Free: one URL goes in a single field and a speed report comes back.',
     'It is a performance check for one page at a time, not an audit of every page on a site.',
     (('PageSpeed Insights', 'https://pagespeed.web.dev/'),), '21 December 2026'),
)


def _more_free_tools() -> str:
    rows = ''.join(
        f'<tr data-tool="{name}"><th scope="row">{name}</th><td>{free}</td><td>{beyond}</td>'
        f'<td>{", ".join(source_link(label, url) for label, url in sources)}. Read {read}.</td></tr>'
        for name, free, beyond, sources, read in _MORE_FREE)
    return (
        '<h2>Two more free checks, and what each leaves out</h2>\n'
        '<p>Seobility and PageSpeed Insights each check a single page.</p>\n'
        '<div class="wrap-tbl"><table class="cmp"><caption>Seobility and PageSpeed Insights: free use and its limit</caption>\n'
        '<thead><tr><th scope="col">Tool</th><th scope="col">Free use</th><th scope="col">Beyond free</th><th scope="col">Dated source</th></tr></thead>\n'
        f'<tbody>{rows}</tbody></table></div>\n'
        '<p class="verified-note">Checked on Seobility\'s and Google\'s own pages on 21 December 2026. '
        'Each row links the page used.</p>\n'
        '<p>Check Engine\'s free app is a different kind of free: a full audit of your site with no key, showing the score, every problem by name '
        'and the main problem with its fix. The full plan and the report exports need a license.</p>')


#: A searcher who lands here from "search engine checker" (Search Console, 28 days to 21 Nov 2026: 71 impressions at 41.1; Bing's top
#: three are all paste-a-URL tools) wants a tool, not a list of tools. One line right after the lede sends them to ours. Internal
#: link, no nofollow; everything it says (a score out of 100, the first fix, no sign-up) is already on this page.
CHECKER_POINTER = ('<p>Want to check one page right now? Paste it into the <a href="/tools/seo-checker/">free SEO checker</a>: '
                   'a score out of 100 and the first fix, with no sign-up.</p>')


def _free_summary() -> str:
    spider, spider_url = READINGS["rq-screaming-frog"][0]
    semrush, semrush_url = READINGS["rq-semrush"][1]
    google, google_url = READINGS["rq-google-live"][0]
    seobility, pagespeed = _MORE_FREE
    unstated = "Not stated"
    own = "Our tool. No separate dated reading"
    free = FREE_LINE.partition(". Pro:")[0].removeprefix("Free: ")
    tools = (
        (source_link("Screaming Frog", spider_url), "Desktop crawl",
         spider.split("allows ")[1].rstrip("."), unstated, READ_SPIDER),
        (source_link("Ahrefs Free", FREE), "Site Audit",
         f"{FREE_CREDITS:,} crawl credits per verified project per month", "Verify the site", READ),
        (source_link("Semrush free account", semrush_url), "Demo project and reports",
         semrush.split("states ")[1].split(";")[0] + ". No per-audit page limit stated.",
         "Free account", READ),
        (source_link("Google URL Inspection live test", google_url),
         "See whether " + google.split("whether ")[1].split(";")[0].replace("access it", "access the URL"),
         "One URL per test", unstated, READ),
        ('<a href="/download/">Check Engine desktop app</a>', "Full site audit",
         f"{free[:1].upper() + free[1:]}. The full plan needs a license.",
         "No key or account", f"Our free run on {_human_date(_RUN['date'])}"),
        ('<a href="/tools/seo-checker/">Check Engine SEO checker</a>', "Page score, problems and the first fix",
         "One page at a time", "No sign-up or site verification", own),
        (f'<a href="{CHROME_ADDON}">Docket SEO Chrome add-on</a>', "Checks the page in your tab",
         "The open page", "No account", own),
        (source_link(seobility[0], seobility[3][0][1]), "Checks any single web page",
         "One page. A full site audit is a Premium feature.", "The page read names no account", seobility[4]),
        (source_link(pagespeed[0], pagespeed[3][0][1]), "Speed report",
         "One page at a time", unstated, pagespeed[4]),
    )
    rows = "".join(f'<tr><th scope="row">{tool}</th>'
                   + "".join(f"<td>{escape(cell)}</td>" for cell in cells) + "</tr>"
                   for tool, *cells in tools)
    return f"""
<div class="wrap-tbl"><table class="cmp" id="free-audit-summary">
<caption>What you can do for free with each tool</caption>
<thead><tr><th scope="col">Tool</th><th scope="col">What is free</th><th scope="col">Limit</th>
<th scope="col">Sign-up or proof of ownership</th><th scope="col">Reading date</th></tr></thead>
<tbody>{rows}</tbody></table></div>
"""


def free_seo_audit_tools() -> Path:
    body = f"""
{disclosure(read=_READ_BOTH)}
<p id="measured-answer" data-run-summary="true">A free SEO audit can find problems, but its crawl limit or locked report can leave work unseen.
Check Engine's <a href="/vs/screaming-frog-alternative/">recorded free audit</a> read {_RUN["pages"]} pages and found {_RUN["problems"]} problems; the free download shows the score, every problem by name and the main fix, while the full plan is paid.
Our own free run read {_RUN["pages"]} pages in {_RUN["seconds"]} seconds and put the most important of {_RUN["problems"]} problems first. On a larger site, {_LARGE["addresses"]} page addresses took Check Engine {_LARGE["version"]} {_LARGE["seconds"]} seconds on a {_LARGE["computer"]} ({_LARGE["read_day"]}).
{source_link("Screaming Frog", "https://www.screamingfrog.co.uk/seo-spider/")} allows up to 500 URLs per free crawl, and {source_link("Ahrefs Free", FREE)} gives {FREE_CREDITS:,} crawl credits per verified project per month.
{source_link("Semrush's free account", "https://www.semrush.com/prices/")} lists 1 demo project and 10 reports per day; the pages read do not state a per-audit page limit.</p>
<p>A free SEO audit can flag problems and show you what to fix first. A Chrome add-on or SEO checker can check one page.
Desktop software can crawl a site. If someone reviews your site, ask which pages they checked.</p>
{checked("Ahrefs and Semrush", ("Ahrefs Free", FREE), ("Semrush free account", "https://www.semrush.com/prices/"))}
{checked("Screaming Frog", ("SEO Spider", "https://www.screamingfrog.co.uk/seo-spider/"), read=READ_SPIDER)}
{CHECKER_POINTER}

{method('the check each tool describes', 'For a paid upgrade we use Screaming Frog at $279 a year, then Ahrefs Lite at $1,290 a year, then Semrush SEO at $117.33 a month billed annually. The monthly figure multiplied by twelve gives $1,407.96. Google states no price in the pages read, so it follows the priced entries.', read=_READ_BOTH)}
{checked("Ahrefs and Semrush", ("Ahrefs plans", "https://ahrefs.com/pricing"), ("Semrush plans", "https://www.semrush.com/prices/"))}
<h2>Which free SEO audit tool fits the job?</h2>
{_free_summary()}
<p>New to audits? <a href="/learn/seo-audit/">What an SEO audit includes</a> gives you a checklist.
For a single access question, the <a href="/tools/robots-txt-tester/">robots.txt tester</a> shows
which rule allows or blocks a page.</p>

<h2>What can a free SEO audit mean?</h2>
<ul>
<li><strong>Software you install.</strong> Screaming Frog and Check Engine crawl a site from
your computer. The Chrome add-on checks the page you have open.</li>
<li><strong>A web tool.</strong> Start with the Check Engine SEO checker for a page you can
open in your browser. Use the Google access and speed checks when you have a question about
one address, or look at the Ahrefs and Semrush rows for what their accounts include.
The table gives the reading for each tool.</li>
<li><strong>A service a person performs.</strong> Someone reviews your site and explains what
they would fix. If you want a person to check the work, bring them the report you got from one
of the tools above. Ask them to point to the pages they reviewed and walk you through the first fix.</li>
</ul>

<h2>Google URL Inspection: a live access check</h2>
<p>Search Console's URL Inspection live test fetches and examines the URL in real time.
Google names its fetcher Google-InspectionTool. The test confirms whether that fetcher can
access the page for indexing. It does not confirm that the page will be indexed.</p>
<p>A rendered screenshot is available only in a live test. Use it when you need to inspect
what the test rendered. Keep the entered address and the result together so someone else
can repeat the check on the same page.</p>
{checked("Google", ("URL Inspection live-test guidance", "https://support.google.com/webmasters/answer/9012289"))}

<h2>Screaming Frog: a free desktop crawl up to 500 URLs</h2>
<p>SEO Spider is downloaded desktop software. Its free version allows up to 500 URLs in a
single crawl. If the pages you need fit that limit, try it before paying for a crawler.
If the crawl reaches the limit, do not treat the unread part of the site as checked.</p>
<p>A license is {_SF_YEAR} a year in the USD view. That is a yearly charge. For more options, see
<a href="/best/screaming-frog-alternatives/">Screaming Frog alternatives for Mac and Windows</a>.</p>
{checked("Screaming Frog", ("Free crawl and USD licence", "https://www.screamingfrog.co.uk/seo-spider/"), read=READ_SPIDER)}

<h2>Ahrefs Free: a monthly allowance for verified sites</h2>
<p>Ahrefs Free, formerly Webmaster Tools, includes Site Audit for verified websites.
It gives {FREE_CREDITS:,} crawl credits per verified project per month. The page says a credit
is used when an HTML page returns status code 200. Use this option if that allowance fits your
site and the repeat crawls you plan to run.</p>
{checked("Ahrefs", ("Ahrefs Free allowance", FREE))}

<h2>Semrush: read the free-account wording</h2>
<p>The free account lists 1 demo project and 10 reports per day across its vital tools.
The pricing and Site Audit pages read do not state a per-audit page limit. A report count
does not tell you how many URLs a crawl can cover. Confirm that allowance before relying on
it for a site review.</p>
{checked("Semrush", ("Free account", "https://www.semrush.com/prices/"), ("Site Audit", "https://www.semrush.com/features/site-audit/"))}

<div class="callout" id="check-engine"><h2>Check Engine's free SEO checker: one page, no sign-up</h2>

<p>We make this one, so read it with that in mind. Paste the address of any page into the
<a href="/tools/seo-checker/" data-ev="Free check" data-ev-button="best-free-checker-entry">free SEO checker</a>
and it returns a score out of 100, the problems on that page by area, and the worst one in full
with the change that fixes it. It runs in your browser with nothing to install, and it works on any
site, yours or a competitor's, so there is nothing to verify first.</p>

<p><strong>What it checks:</strong> whether Googlebot, Bingbot and the AI search crawlers may read
the page, noindex and canonical tags, redirects and HTTPS, the width of the title and description,
headings, structured data and sharing tags. <strong>What it does not:</strong> speed and anything between pages, because it reads one page at a time.</p>

{_more_free_tools()}
<h2>Is there a free SEO audit plugin?</h2>
<p>For Chrome, our free <a href="{CHROME_ADDON}" rel="noopener" data-ev="Install"
data-ev-button="best-free-addon">Docket SEO add-on</a> checks the page in the tab you are on,
in your browser, with nothing uploaded and no account. It is a page check, not a whole-site crawl.</p>

<h2>What does a free SEO audit report show?</h2>
<p>In the free run on {_human_date(_RUN['date'])}, Check Engine crawled our company site,
{escape(_RUN['target'])}. The report showed a score of {_RUN['score']}. The first finding was
&ldquo;{escape(_RUN['shown'])}.&rdquo; That gave us a specific item to check on the site.</p>
<p>The online checker shows a page score, problems by area and the main problem with its fix.
For a site audit, the Check Engine download runs on your computer.
{FREE_LINE} The free result is a starting point, not the full paid report.</p>

<p>Docket's paid version adds the full ranked plan. It is {PRICE_COMPACT}.
If the free tools already tell you what to fix, keep using them. For a paid crawler or platform,
<a href="/vs/se-ranking-vs-screaming-frog/">SE Ranking vs Screaming Frog</a> sets out the
different ways their audits are paid for.</p>

{buy_block('best-free-compared', anchor=False)}
</div>
<h2>When does a free limit leave work undone?</h2>
<p>If you need to send the results under your name, <a href="/best/white-label-seo-audit-tools/">check which plans include branded reports</a>
and <a href="/for/agencies/">see what a client receives in the agency PDF</a>.</p>

<p>When the free version you use has stopped answering your question:</p>

<ul>
<li><strong>A larger crawl.</strong> Compare the number of URLs you need with the free allowance.</li>
<li><strong>Checks between pages.</strong> A check of one page cannot settle a question about the whole site.</li>
<li><strong>A full fix plan.</strong> Check whether your free result includes the repair details you need.</li>
</ul>
<p>For titles that repeat across pages, see <a href="/how-to/fix-duplicate-title-tags/">how to fix duplicate title tags</a>.</p>

<p>If the paid tool you already have is Ahrefs, its crawler is <a href="/vs/ahrefs-site-audit-alternative/">Ahrefs Site Audit</a>; our comparison
sets out what it checks and how a crawl is paid for.</p>

"""
    page = render(
        cat="best", slug="free-seo-audit-tools",
        modified="2026-12-21",
        title="Free SEO audit: tools and limits",
        desc=(f"Free SEO audit limits for Screaming Frog (500 URLs per crawl), Ahrefs Free ({FREE_CREDITS:,} "
              "crawl credits per verified project per month) and Semrush (10 reports a day)."),
        h1="Free SEO audit tools and their limits",
        crumb='<a href="/best/">SEO tools compared</a> / free SEO audit tools',
        body=body,
        faq=[
            ("Is there a free SEO audit plugin?",
             "Yes. Our free Docket SEO add-on for Chrome checks the page in the tab you are on, "
             "in your browser, with nothing uploaded and no account. It checks one page, not the whole site."),
            ("What does a free SEO audit report include?",
             "Docket's free online checker shows a page score, problems by area and the main "
             "problem with its fix. The free desktop download gives a site score, every problem by "
             "name and the main problem in full. The rest of the problems and ranked plan are paid."),
            ("Which free crawler fits a small site?",
             "Screaming Frog allows up to 500 URLs per crawl. Ahrefs Free offers 5,000 crawl credits "
             f"per verified project per month. {source_link('SEO Spider', 'https://www.screamingfrog.co.uk/seo-spider/')} "
             f"and {source_link('Ahrefs Free', FREE)}. Checked {READ_SPIDER} and {READ}."),
            ("Does Semrush state a free per-audit page limit here?",
             "The pages read state 1 demo project and 10 reports per day, with no per-audit page limit. "
             f"{source_link('Semrush free account', 'https://www.semrush.com/prices/')}. Checked {READ}."),
            ("When is a paid SEO audit tool worth it?",
             "When a site is bigger than the free crawl tier, when the problems are "
             "relationships between pages rather than faults on one page, or when you need "
             "the findings ordered rather than listed. Below that, the free tools are enough."),
        ],
    )
    # Keep render's existing Free Offer detection, then change only this visible
    # sentence. The shared helper and all schema bytes keep their prior form.
    raw = page.read_text(encoding="utf-8")
    raw = raw.replace(FREE_LINE + ' The free result',
                      FREE_LINE.replace('top problem', 'main problem') + ' The free result', 1)
    page.write_text(raw, encoding="utf-8")
    return page


def best_hub() -> Path:
    body = f"""
{disclosure(read=_READ_BOTH)}
<p id="measured-answer">Compare SEO tools by the work in front of you: a free crawl, a WordPress check or a report for a client.
{source_link('Screaming Frog', 'https://www.screamingfrog.co.uk/seo-spider/')} allows 500 URLs per free crawl.
Use the guides below to compare stated limits and costs before choosing what to try on your site.</p>
{checked('Screaming Frog', ('Free crawl allowance', 'https://www.screamingfrog.co.uk/seo-spider/'), read=READ_SPIDER)}
{method('the task each guide covers', 'The order applies to tool tables in each guide. This directory groups the guides by the work they answer; it gives no product a rank.', read=_READ_BOTH)}
<h2>Start with the free allowance</h2>
<p>A small crawl may fit an ongoing free version. A trial ends, while a free tier can still have a cap.
The free-tools guide separates those limits from a single-page access check.
<a href="/best/free-seo-audit-tools/">Free SEO audit: tools and limits</a>.</p>
<h2>Check a WordPress site</h2>
<p>A post's content analysis and a site-wide audit are different tasks. Read the paid-feature boundary before adding a plugin.
The guide also labels outside checks for sites where you cannot install one.
<a href="/best/free-seo-audit-plugins-wordpress/">WordPress SEO audit plugins compared</a>.</p>
<h2>Choose where a crawl runs</h2>
<p>A desktop crawl uses your computer. A cloud service changes where you work and how you pay.
A monitor checks for changes over time. Keep those tasks separate when you compare allowances.
<a href="/best/screaming-frog-alternatives/">Screaming Frog alternatives compared</a>.</p>
<h2>Pay once, not monthly</h2>
<p>Some audit software is sold for a one-time price instead of a subscription. The guide compares seven, for Mac, Windows and the browser,
and says what each page states about the free version and the refund.
<a href="/best/seo-audit-software-no-subscription/">SEO audit software with no monthly subscription</a>.</p>
<h2>Run a desktop crawl on Windows</h2>
<p>Several crawlers run as Windows apps, and they differ in how they are sold and what their free version lets you finish.
<a href="/best/seo-crawler-for-windows/">Desktop SEO crawlers for Windows, with a timed test</a>.</p>
<h2>Audit a site from a Mac</h2>
<p>Eight audit tools run on a Mac. The guide gives each one's price, free version and refund terms, what it costs over three years and who it suits.
<a href="/mac-seo-audit-tool/">The best SEO audit tools for Mac, compared</a>.</p>
<h2>Prepare a report for a client</h2>
<p>Write down whether you need a PDF, a web report or a client login. A branding add-on may be charged separately from the audit plan.
The guide marks reporting platforms and planned features so you can ask for the right sample.
<a href="/best/white-label-seo-audit-tools/">White-label SEO audit tools compared</a>.</p>
<h2>What the source can establish</h2>
<p>A vendor's page can establish its stated price, limit and feature wording on the read date.
It cannot establish that its audit finds more real faults on your site than another tool.
A missing feature claim is left unknown rather than treated as proof that the tool cannot do it.</p>
<p>For a trial, use pages you know, keep the settings and check the findings against the page.
If the audit stops at a cap, keep that limit with the result. A partial crawl should not be presented as a whole-site review.</p>
<div class="callout" id="check-engine"><h2>Check Engine is the tool we sell</h2>
<p>Check Engine is our desktop audit app. The free result shows your score, every problem by name and the main problem with its fix.
The full plan and report exports are paid. It has no backlink index, rank tracking or shared team workspace.</p>
<p>Its scheduled re-audits run only while the app is open and the computer is awake.
Read the product box in a guide for the current price and the limits relevant to that task.
<a href="/pricing/">Check Engine pricing</a>.</p></div>
"""
    return render(
        cat="best", slug="",
        title="SEO tools compared, by the job you are doing",
        desc="Compare SEO tools by task, free limits, yearly costs and stated features. Read the published method and dated vendor sources.",
        h1="SEO tools compared, by the job you are doing",
        crumb='<a href="/">Check Engine</a> / SEO tools compared',
        body=with_next_step(body, "hub-best"), modified="2026-12-23", schema_type="CollectionPage",
        faq=[
            ("How do I choose which SEO comparison guide to read?",
             "Start with the result you need: a crawl, a WordPress check or a client report. Write down the number of pages and the output you must hand over."),
            ("Why do these guides leave some prices unknown?",
             "A quote-only plan or an unclear billing period cannot support a checked yearly total. Ask the maker for a dated quote with its limits."),
            ("Can a feature list show how well an audit will work on my site?",
             "It describes what the maker says the tool does. Try a known set of pages and verify the findings before relying on a full report."),
        ],
    )


if __name__ == "__main__":
    print(free_seo_audit_tools())
