#!/usr/bin/env python3
"""Ahrefs facts from the supplied readings and a worked crawl count."""
import json
import re
from pathlib import Path

import facts as F
from best_no_subscription import _cost_table
from comparisons import CTA_LINK_EXPERIMENT, _measured, source_link
from render import COMPETITORS, DATA, N_CHECKS, N_LANES, PRICE_COMPACT, _human_date, check_engine_answer, founding_price_sentence, price_sentence, render

READ = "20 November 2026"
AUDIT = "https://ahrefs.com/site-audit"
FREE = "https://ahrefs.com/webmaster-tools"
PLANS = "https://ahrefs.com/pricing"
CONTENT = "https://ahrefs.com/blog/content-audit/"
# Supplied pricing-table and Webmaster Tools readings, including the addendum.
FREE_CREDITS = 5_000
PLANS_READ = (("Lite", 129, 100_000, 25_000),
              ("Standard", 249, 500_000, 50_000),
              ("Advanced", 449, 1_500_000, 250_000))
ISSUES = 180
EXTRA_SEATS = ((2, 40), (5, 60), (10, 80))


def checked(company: str, *sources: tuple[str, str]) -> str:
    links = ', '.join(source_link(label, url) for label, url in sources)
    owner = company + ("'" if company.endswith("s") else "'s")
    return (f'<p class="verified-note">Checked on {owner} own pages on {READ}. '
            f'Sources: {links}.</p>')


def build() -> Path:
    credit_reading = F.ahrefs_credits()
    rules = credit_reading["credit_rules"]
    help_article = credit_reading["help_centre"][0]
    read = _human_date(credit_reading["read"])
    capture = DATA / "real-questions-2026-11-11"
    audit = json.loads((capture / "audit.json").read_text(encoding="utf-8"))
    pages = audit["stats"]["pages_crawled"]
    free_allowance = rules["free_credits_per_verified_project_per_month"]
    fit = "fits within" if pages <= free_allowance else "exceeds"
    audit_date = _human_date(audit["started_at"].split("T")[0])
    free_items = "".join(f"<li>{item[0].upper() + item[1:]}</li>"
                         for item in rules["free_to_crawl"])
    cli_help = (capture / "cli-audit-help.txt").read_text(encoding="utf-8")
    read_times = json.loads((capture / "read-times.json").read_text(encoding="utf-8"))
    cli_read = _human_date(read_times["files"]["cli-audit-help.txt"]["read_at"].split("T")[0])
    formats = re.search(r"--format \{([^}]+)\}", cli_help).group(1).split(",")
    format_list = ", ".join(f"<code>{name}</code>" for name in formats)
    offer = founding_price_sentence() or f"{PRICE_COMPACT}."
    rows = ''.join(f'<tr><th scope="row">{name}</th><td>${monthly:.2f} a month</td>'
                   f'<td>{credits:,}</td><td>{pages:,}</td></tr>'
                   for name, monthly, credits, pages in PLANS_READ)
    lite_price, lite_credits, lite_pages = PLANS_READ[0][1:]
    small_site_runs = 4
    scenarios = (
        ("One small site", pages, 1, small_site_runs),
        ("Two small sites", pages, 2, small_site_runs),
        ("Two sites at the Lite page cap", lite_pages, 2, 2),
        ("One extra crawl per site", lite_pages, 2, 3),
    )
    worksheet = "".join(
        f'<tr><th scope="row">{label}</th><td>{size:,}</td><td>{sites}</td>'
        f'<td>{crawls}</td><td>{size * sites * crawls:,}</td></tr>'
        for label, size, sites, crawls in scenarios
    )
    (lite_seats, lite_seat_price), (standard_seats, standard_seat_price), (advanced_seats, advanced_seat_price) = EXTRA_SEATS
    body = f"""
<p id="check-engine-answer">{check_engine_answer()} We make Check Engine SEO. Ahrefs Lite is ${lite_price:.2f} a month, so one payment here is less than one month of it.
The two are different tools: Ahrefs is a cloud suite with Site Audit as one part of it, and Check Engine runs on your computer and audits the site you point it at.</p>
<ul id="price-row">
<li><strong>Check Engine SEO:</strong> one payment, no subscription. {price_sentence()} {source_link("Check Engine pricing", "/pricing/")}, the live price.</li>
<li><strong>Ahrefs Lite:</strong> ${lite_price:.2f} a month, billed monthly. {source_link("Ahrefs pricing", PLANS)}, read {READ}.</li>
</ul>
{_cost_table(COMPETITORS["screaming-frog"], lite_price)}
<p class="verified-note">Ahrefs price read on {READ}. The Screaming Frog price is from {source_link("its pricing page", "https://www.screamingfrog.co.uk/seo-spider/pricing/")}, read {_human_date(COMPETITORS["screaming-frog"]["price_checked"])}. Later years assume the same prices.</p>

<h2>What one payment gets you</h2>
<ul>
<li>{N_CHECKS} checks across {N_LANES} areas, run on your own computer. No crawl credits to count.</li>
<li>Every problem in the order to fix it, with the change to make written out.</li>
<li>Any public site: yours, a client's or a competitor's. You do not have to verify it first.</li>
<li>Reports you can send, as a PDF, a web page or a spreadsheet.</li>
</ul>
<p>The free version shows the score, every problem by name and the top problem in full with its fix. The full plan and report exports need a license: {offer}</p>
{_measured("<p>This is our app checking our own site, so you can see the kind of plan it writes.</p>", "list")}

<h2>What Ahrefs adds</h2>
<p>Ahrefs is a wider suite. It has a backlink index, a keyword index, rank tracking and shared team workspaces, and its crawls run on its own servers. Those are not part of Check Engine, which does the audit and the fix plan.
If you need those every month, a paid plan earns its price. If what you need is the audit and the fixes, one payment covers it.
You can also use both: Ahrefs Free for the sites they can verify, and Check Engine for the fix plan and everyone else's sites.</p>
<p>To review links from other sites, use the <a href="/how-to/backlink-audit/">backlink audit worksheet</a> to record each source and your decision.
Check Engine's scheduled re-audits run only while the app is open and the computer is awake.</p>

<h2>What Ahrefs Site Audit gives you</h2>
<p id="measured-answer">Ahrefs Site Audit is the crawler: its {source_link("Site Audit page", AUDIT)} lists {ISSUES}+ SEO and AEO issues.
{source_link("Ahrefs Free, formerly Webmaster Tools", FREE)}, gives {FREE_CREDITS:,} crawl credits per verified project per month.
{source_link("Ahrefs pricing", PLANS)} lists Lite at ${lite_price:.2f} a month on monthly billing, with {lite_credits:,} crawl credits a month and at most {lite_pages:,} pages per project.
Ahrefs does not list a separate Content Audit tool on the pages read; its {source_link("content-audit blog", CONTENT)} describes a process.</p>
<p>The Ahrefs Site Audit tool crawls your site to find technical and on-page SEO issues. Redirects and error pages use no crawl credits. For a content audit, you can export URLs from Site Audit, then review each page to decide whether to keep, improve, merge or remove it.</p>
{checked("Ahrefs", ("Site Audit", AUDIT), ("Ahrefs Free", FREE), ("pricing", PLANS), ("content audit", CONTENT))}

<h2>What spends an Ahrefs Site Audit crawl credit?</h2>
<p>Ahrefs counts one credit for {rules["spends_a_credit"].replace(" (OK)", " OK")}. These are free to crawl.</p>
<ul>{free_items}</ul>
<p>Ahrefs Free gives you {free_allowance:,} credits per verified project each month.</p>
<p>{'Pay-as-you-go is off by default. ' if rules['pay_as_you_go_off_by_default'] else ''}If you turn it on,
those extra credits last {rules["pay_as_you_go_credits_last_billing_months"]} billing months.</p>
<p class="verified-note">{source_link(help_article['title'], help_article['url'])} is dated
{help_article["dated_by_ahrefs"]} by Ahrefs. We read it and the
{source_link("Ahrefs pricing page", credit_reading["source"])} on {read}.</p>
<p><strong>Our arithmetic.</strong> Check Engine crawled {pages:,} pages on our own site on {audit_date}.
If every one of those pages were an internal HTML page returning 200, the same count would take
{pages:,} &times; 1 credit, or {pages:,} credits. Count only pages that meet that rule when you do the math
for your own site.</p>
<p>That count {fit} the free monthly allowance for a verified project.
For a larger crawl, see the table under <strong>Read both paid crawl limits</strong> below.
Compare the monthly credits and the page cap for one project.</p>

<h2>Repeat-crawl worksheet</h2>
<p>Multiply pages per site by sites by crawls per site per month. Assume one project per site
and the same pages on every run. Count only internal HTML pages returning 200, at one credit each
under the Ahrefs rules we read on {read}. These are planning examples. Only the first two rows
use the page count from our {audit_date} crawl.</p>
<div class="wrap-tbl"><table class="cmp">
<caption>Monthly crawl credits using the Ahrefs limits read on {READ}</caption>
<thead><tr><th scope="col">Scenario</th><th scope="col">Pages per site</th><th scope="col">Sites</th>
<th scope="col">Crawls per site per month</th><th scope="col">Credits used per month</th></tr></thead>
<tbody>{worksheet}</tbody></table></div>
<p>In the second row, compare each site's {pages * small_site_runs:,} credits separately with the {FREE_CREDITS:,}
free credits per verified project. The third row uses all {lite_credits:,} monthly Lite credits.
One more run on each site takes the total over that allowance even though each project still
fits the {lite_pages:,}-page cap. We read both plans on {READ}.</p>

<h2>How do I run a first crawl with Ahrefs Site Audit?</h2>
<ol>
<li>Verify the site to use the <a href="{FREE}">Ahrefs Free</a> allowance.</li>
<li>If you use a paid plan, check the page cap per project in the paid plan table below. Use that number for the
size of one project and the monthly credits for how many pages you can read over the month.</li>
<li>Count successful internal HTML pages when you budget credits. Redirects, error pages, asset files
and links to other sites are free to crawl.</li>
</ol>
<p class="verified-note">Credit rules and project caps read on Ahrefs' own pages on {read}.</p>

<h2>Read both paid crawl limits</h2>
<p>Ahrefs' pricing page includes Site Audit and Always-on audit in Lite. Standard includes
Lite's features, and Advanced adds HTTP authentication in Site Audit. These are the monthly
billing figures and crawl limits read on that page:</p>
<div class="wrap-tbl"><table class="cmp">
<caption>Ahrefs monthly prices and Site Audit limits</caption>
<thead><tr><th scope="col">Plan</th><th scope="col">Monthly billing</th><th scope="col">Crawl credits per month</th><th scope="col">Max pages per project</th></tr></thead>
<tbody>{rows}</tbody></table></div>
<p>Prices exclude tax. Lite's monthly credit total does not allow a single project to pass
its page cap. Standard and Advanced also have separate monthly allowances and project caps.
Check both before putting a large site on a plan.</p>
<p>The pricing page offers extra users: up to {lite_seats} on Lite at ${lite_seat_price:.2f} a month each, {standard_seats} on Standard
at ${standard_seat_price:.2f} a month each, and {advanced_seats} on Advanced at ${advanced_seat_price:.2f} a month each. Include those charges if
more people need access.</p>
{checked("Ahrefs", ("Plans, limits and extra users", PLANS))}

<h2>Why the issue counts differ</h2>
<p>Ahrefs' Site Audit page says {ISSUES}+ SEO and AEO issues. Its Webmaster Tools page says
170+ technical and on-page SEO issues. We use the Site Audit page's count here and name the
page so you can check the claim. An issue count alone does not tell you which findings will
matter on your own pages.</p>
{checked("Ahrefs", ("Site Audit issue count", AUDIT), ("Webmaster Tools issue count", FREE))}

<h2>Is Ahrefs content audit another tool?</h2>
<p>No separate Content Audit tool was listed on the pricing, Site Audit or Webmaster Tools
pages read. Ahrefs' blog describes the work as a process: ask what holds the content back,
then improve it. The post describes using Site Audit to collect and export URLs.</p>
<p>For that work, read <a href="/how-to/content-audit/">how to do a content audit with Ahrefs</a>.
A list of URLs starts the review. You still need to decide what each page should do and
whether to keep it, improve it, merge it or remove it.</p>
{checked("Ahrefs", ("Pricing", PLANS), ("Site Audit", AUDIT), ("Webmaster Tools", FREE), ("Content-audit process", CONTENT))}


<h2>What can Check Engine export?</h2>
<p>The <code>checkengine audit --help</code> output captured on {cli_read} lists the supported report formats.</p>
<p>{format_list}. Text is the default. To write a PDF, give <code>-o</code> an output file.</p>
<p>Pick HTML or PDF if you want a report someone can read. Pick CSV if you want to work through
findings in a spreadsheet. JUnit XML gives you a test case for each check, using the same failure
threshold as the command's exit code.</p>
<p>Before sending a client a PDF, <a href="/best/white-label-seo-audit-tools/">check which plans let you put your own branding on the report</a>.</p>

<h2>Compare a result before spending money</h2>
<p>Pick a part of the site you know well and inspect the affected pages beside the report.
Check that you can find the reported problem and carry out its repair. After making the
change, repeat the check on the same pages. Save the crawl settings with the result so you
can explain a difference in coverage as well as a difference in findings.</p>
<p>For a different crawl setup, see <a href="/vs/screaming-frog-alternative/">Check Engine vs Screaming Frog</a>.
For Check Engine's license and refund terms, read <a href="/pricing/">our pricing page</a>.</p>
<p>If you are weighing other tools too, these pages answer the questions buyers ask next:
<a href="/best/screaming-frog-alternatives/">Screaming Frog alternatives for Mac and Windows</a>,
<a href="/vs/sitebulb-alternative/">the Sitebulb alternative comparison</a>,
<a href="/best/seo-audit-software-no-subscription/">SEO audit software without a monthly subscription</a>,
<a href="/best/seo-crawler-for-windows/">the best SEO crawler for Windows</a>,
<a href="/best/free-seo-audit-tools/">the free SEO audit tools compared</a>,
<a href="/mac-seo-audit-tool/">the Mac SEO audit tool page</a> and
<a href="/how-to/find-broken-links-and-seo-problems/">how to find broken links and SEO problems on your website</a>.</p>
{CTA_LINK_EXPERIMENT}
"""
    return render(
        cat="vs", slug="ahrefs-site-audit-alternative",
        # 22 Nov 2026 (AI visibility, CEO go): ChatGPT's E4 was "Ahrefs Site Audit alternative that's cheaper"; the title,
        # H1 and description now say alternative and cheaper in the question's words. The comparison is a fact: Ahrefs Lite is
        # a monthly plan, Check Engine one payment.
        # The buyer's own question, word for word (research/ai-visibility/buyer-questions.md, E4): Brave ranked this page
        # eighth for it. The title and heading say the question; the answer and the price row follow in the first screen.
        title="Ahrefs Site Audit alternative that's cheaper (2026)",
        desc=f"Ahrefs Site Audit alternative that's cheaper: Ahrefs Lite is ${lite_price:.2f} a month and Check Engine SEO is paid once. Read {READ}.",
        h1="Ahrefs Site Audit alternative that's cheaper",
        crumb='<a href="/">Check Engine</a> / <a href="/vs/">Compare</a> / Ahrefs',
        body=body, modified="2026-12-25",
        faq=[
            ("How many free Ahrefs crawl credits does a verified project get?",
             f"Ahrefs Free gives {FREE_CREDITS:,} crawl credits per verified project per month. "
             f"{source_link('Ahrefs Free allowance', FREE)}. Checked {READ}."),
            ("Does Lite's monthly credit allowance remove its project cap?",
             f"No. Lite has {lite_credits:,} crawl credits a month and a maximum of {lite_pages:,} pages per project. "
             f"It costs ${lite_price:.2f} a month on monthly billing. {source_link('Ahrefs pricing', PLANS)}. Checked {READ}."),
            ("Which Ahrefs page supplies the 180+ issue count here?",
             f"The Site Audit product page. Its Webmaster Tools page uses the older 170+ count. "
             f"{source_link('Site Audit', AUDIT)} and {source_link('Webmaster Tools', FREE)}. Checked {READ}."),
            ("Can Check Engine run scheduled crawls while my computer is off?",
             "No. Its scheduled re-audits run only while the app is open and the computer is awake."),
        ],
    )
