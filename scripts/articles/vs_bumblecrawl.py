"""Compare the two desktop audit apps using the vendors' published details."""
from pathlib import Path

import comparisons
from render import N_CHECKS, PRICE_COMPACT, PRICE_TODAY, REFUND_DAYS, SAMPLE_REPORT, checkout_url, download_buttons, price_sentence, render


# The vendor's list price and free crawl limit from the sources cited below.
BUMBLECRAWL_PRO_PRICE = 99
BUMBLECRAWL_FREE_LIMIT = 500


def build() -> Path:
    source = "vs-bumblecrawl"
    rival_price = f"${BUMBLECRAWL_PRO_PRICE}"
    sample = f'<a href="{SAMPLE_REPORT}">See the sample report</a>'
    body = f"""
<p class="ownership">We make Check Engine. We earn money if you buy it.</p>
<p id="measured-answer">BumbleCrawl is the better pick for crawling pages behind a login, running a desktop crawler on Linux,
or reading Search Console data next to crawl results. Its free version runs every feature on up to {BUMBLECRAWL_FREE_LIMIT} URLs per crawl.
Choose Check Engine when you want a ranked fix plan and a finished PDF to share. Check Engine is {PRICE_COMPACT}, and BumbleCrawl Pro costs {rival_price} once for one computer.</p>
<aside class="buy-block callout compact answer-box" id="buy"><div class="hero-cta">
{download_buttons(source + '-mac', source + '-win')}
<a class="btn buy-btn" href="{checkout_url(source)}" data-ev="Buy" data-ev-price="{PRICE_TODAY}" data-ev-button="{source}">Buy Check Engine</a></div>
<p>{price_sentence()} {REFUND_DAYS}-day refund.</p></aside>
<p class="claims-note byline"><strong>Checked and updated</strong><span class="sep">·</span>Facts about BumbleCrawl read <time datetime="{comparisons.CHECKED_ISO["bumblecrawl"]}">{comparisons.CHECKED_HUMAN["bumblecrawl"]}</time> from its <a href="https://www.bumblecrawl.com/" rel="nofollow noopener">home</a>, <a href="https://www.bumblecrawl.com/pricing" rel="nofollow noopener">pricing</a>, <a href="https://www.bumblecrawl.com/docs" rel="nofollow noopener">docs</a> and <a href="https://www.bumblecrawl.com/roadmap" rel="nofollow noopener">roadmap</a> pages. We have not run BumbleCrawl ourselves, so this page compares what each vendor says its app does.</p>

<h2>BumbleCrawl and Check Engine side by side</h2>
<p>Both apps run on your computer. The table shows which one has the edge for each job. Where neither wins, the last column says so.</p>
<div class="wrap-tbl"><table class="cmp">
<thead><tr><th scope="col">What matters</th><th scope="col">BumbleCrawl</th><th scope="col">Check Engine</th><th scope="col">Edge</th></tr></thead>
<tbody>
<tr><th scope="row">Price</th><td>{rival_price} once for Pro on one computer, $199 for three</td><td>{PRICE_COMPACT}. Paid once, for up to three computers at a time, with free 1.x updates. <a href="/pricing/">See pricing</a>.</td><td>Check Engine</td></tr>
<tr><th scope="row">Free tier</th><td>Every feature, up to {BUMBLECRAWL_FREE_LIMIT} URLs per crawl</td><td>Shows the score and names every problem. Shows the top problem and its fix in full.</td><td>BumbleCrawl</td></tr>
<tr><th scope="row">Check count</th><td>200+ checks</td><td>{N_CHECKS} checks</td><td>Even</td></tr>
<tr><th scope="row">JavaScript rendering</th><td>Renders pages in Chromium</td><td>Renders a sample of pages by default, in the WebKit engine macOS ships</td><td>BumbleCrawl</td></tr>
<tr><th scope="row">Crawling behind a login</th><td>Signs in through your login form</td><td>Crawl of public pages</td><td>BumbleCrawl</td></tr>
<tr><th scope="row">Linux</th><td>AppImage with a graphical interface</td><td>Command line only, and it cannot render JavaScript there</td><td>BumbleCrawl</td></tr>
<tr><th scope="row">Google data for each URL</th><td>Search Console clicks and impressions, Google Analytics 4 visits and real-user Core Web Vitals</td><td>Real-user Core Web Vitals from the Chrome UX Report, plus index checks for Google, Bing and Brave</td><td>BumbleCrawl</td></tr>
<tr><th scope="row">Link graph</th><td>Link graph, duplicate and similar-topic checks</td><td>Site map drawn as rings by depth, sized by link equity</td><td>Even</td></tr>
<tr><th scope="row">Customer reviews</th><td>A named customer review on its home page</td><td>Sample audit of our own site</td><td>BumbleCrawl</td></tr>
<tr><th scope="row">Ranked fix plan</th><td>Issues with an explanation each</td><td>Fixes in order of impact and effort, with time estimates and markup you can paste. {sample}.</td><td>Check Engine</td></tr>
<tr><th scope="row">AI crawler checks</th><td>Crawls as GPTBot, ClaudeBot or PerplexityBot</td><td>Compares robots.txt rules with what the server returns to each AI crawler. <a href="/how-to/fix-ai-crawler-access/">See how the check works</a>.</td><td>Check Engine</td></tr>
<tr><th scope="row">Client-ready PDF</th><td>PDF report today. A report with your logo is marked in progress on its <a href="https://www.bumblecrawl.com/roadmap" rel="nofollow noopener">roadmap</a>.</td><td>Carries your name and logo today. {sample}.</td><td>Check Engine</td></tr>
<tr><th scope="row">Works with AI assistants</th><td>MCP server for Claude and others</td><td>MCP server for Claude Code, Claude Desktop and the ChatGPT desktop app</td><td>Even</td></tr>
<tr><th scope="row">Competitor command</th><td>None listed on its pages</td><td><code>checkengine attack</code> ranks weak spots on a competing site. <a href="/how-to/outrank-a-bigger-competitor/">See the command in use</a>.</td><td>Check Engine</td></tr>
<tr><th scope="row">Free web tools</th><td>Free desktop app</td><td><a href="/tools/">Free tools in your browser</a>, including checks for robots.txt, titles and structured data</td><td>Check Engine</td></tr>
</tbody></table></div>

<h2>When the crawl itself is the job</h2>
<p>Try BumbleCrawl if the pages you need to inspect load their content with JavaScript or sit behind a login.
The free tier lets you try those features on the pages you care about. If the {BUMBLECRAWL_FREE_LIMIT} URL limit will cut a run short,
Pro removes the URL cap. Both the free tier and the Linux desktop app are good reasons to start there.</p>
<p>Per-URL data is another reason to use it. If you already work with Search Console and Google Analytics, you can look at
that data beside the page's crawl findings. A link graph helps when the question is how pages connect, and its duplicate
and similar-topic checks help you decide which related pages need a closer read.</p>
<p>When you try the free crawl, pick a site you know and look for a page whose content only shows up after it loads.
Check whether the result includes the text and links you see in your browser. If you need to audit a private section,
use a page you have permission to open and check that it appears in the results. That gives you a way to judge the
crawl on the work you expect it to do.</p>

<h2>When you need a list of changes to make</h2>
<p>A crawl can give you a long list, and you may only have time to fix a few things. Check Engine's plan puts the fixes in order
and tells you what each one takes. You can open a finding, see which pages it refers to, then read the suggested change.
Where a fix calls for markup, the plan gives you code you can paste into your site.</p>
<p>If a client asks for a report, look at the PDF before you buy. Read the scorecard as the client would, then look for the pages
and work behind it. BumbleCrawl already exports PDF, and a version with your logo is on its roadmap marked in progress.
If you want to send a report with your own name and logo today, Check Engine does that.</p>

<h2>What can an AI crawler actually read?</h2>
<p>BumbleCrawl lets you run a crawl using an AI crawler's name, such as GPTBot, ClaudeBot or PerplexityBot. Check Engine reads your robots.txt rules for each AI crawler
and checks what your server sends back to each one. A crawler can have permission in robots.txt and still face a block at the server.
Seeing the rule and the response together helps you find where to look. For a quick look at the rules, use the
<a href="/tools/ai-crawler-checker/">free AI crawler checker</a> in your browser.</p>

<h2>Who should pick which?</h2>
<ul>
<li><strong>Pick BumbleCrawl</strong> if you need a signed-in crawl, a Linux desktop app, or analytics beside each URL.
It is also the better free pick if you want to use every feature on a crawl of up to {BUMBLECRAWL_FREE_LIMIT} URLs.</li>
<li><strong>Pick Check Engine</strong> if you work on a Mac or Windows PC, want one license for up to three computers, and need to turn crawl findings into a short list of
work for yourself or a client. Open the sample report to see if the plan and PDF suit the way you work.</li>
</ul>
<p><a href="#buy">Download Check Engine</a> to see the first fix on your own site before paying.</p>
"""
    page = render(
        cat="vs", slug="bumblecrawl-alternative",
        title="BumbleCrawl alternative | Check Engine SEO",
        desc=("Compare BumbleCrawl and Check Engine SEO on price, free crawls, JavaScript, "
              "ranked fixes and client reports. See which desktop crawler fits your work."),
        h1="BumbleCrawl alternative",
        crumb='<a href="/">Check Engine</a> / <a href="/vs/">Compare</a> / BumbleCrawl',
        body=body, published="", schema_type="",
    )
    return page
