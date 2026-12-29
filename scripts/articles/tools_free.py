#!/usr/bin/env python3
"""/tools/: Docket's free online checkers, and the hub that lists them.

CEO, 2026-10-06, from Matthew's ask to multiply Docket's visitors: over 30 days
the only page besides the homepage that drew people on its own was the AI
crawler checker, and free online checkers are what people search for and link
to. So /tools/ is a front door: each checker answers one question about one URL
in seconds, then says plainly what the Mac audit adds.

EVERY RESULT IS REAL. The checks run in the Worker (workers/ai-crawler-check/,
deployed from the Mac) on the page or file it fetched a moment ago, with rules
ported from Docket's engine and tested against it. Nothing is cached beyond a
few minutes at the edge and nothing about the site checked is stored.
"""
from __future__ import annotations

import html
import json
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import comparisons  # noqa: E402
import facts as F  # noqa: E402
from articles.tools_download import download_links  # noqa: E402
from brand import SHORT  # noqa: E402
from crawler_fix import NO_SITE_JS  # noqa: E402
from render import (CHROME_ADDON, HAS_SAMPLE, INTEL, INTEL_DMG, N_CHECKS, N_LANES, price_line, PRICE_TODAY,  # noqa: E402
                    REFUND_DAYS, SAMPLE_REPORT, _human_date, buy_block, checkout_url, installer_link,
                    price_req_html, render)

WORKER = "https://ai-crawler-check.kerrco.workers.dev"

#: The limits and the schema types, as the Worker applies them
#: (workers/ai-crawler-check/src/page.js, ported from Docket's engine).
TITLE_MIN, TITLE_MAX, DESC_MIN, DESC_MAX = 25, 65, 70, 165
#: Where a search result cuts a title off (Docket's onpage.py states it).
TITLE_PX = 580
#: The engine's own example of a title that is short in characters and normal in
#: width (words.display_width). Its numbers are computed below, never typed.
JA_TITLE = "小形羊羹 24本入 | 株式会社 虎屋"


def display_width(text: str) -> int:
    """words.display_width: East Asian wide and fullwidth characters count two."""
    import unicodedata
    return sum(2 if unicodedata.east_asian_width(ch) in ("W", "F") else 1 for ch in text)
REQUIRED_PROPS = {
    "Product": ["name", "image"], "Offer": ["price", "priceCurrency"],
    "Recipe": ["name", "image", "recipeIngredient", "recipeInstructions"],
    "Event": ["name", "startDate", "location"],
    "JobPosting": ["title", "datePosted", "hiringOrganization", "jobLocation"],
    "FAQPage": ["mainEntity"], "HowTo": ["name", "step"], "Article": ["headline"],
    "BlogPosting": ["headline"], "LocalBusiness": ["name", "address"], "Organization": ["name"],
    "Review": ["reviewRating", "author"], "BreadcrumbList": ["itemListElement"],
    "VideoObject": ["name", "thumbnailUrl", "uploadDate"],
    "SoftwareApplication": ["name", "applicationCategory"],
}
REQUIRED_TYPES = list(REQUIRED_PROPS)

#: The free checkers, in the order the hub lists them. (slug, name, question).
TOOLS = [
    ("website-checker", "Website checker",
     "What needs fixing across up to 25 pages of your site?"),
    ("seo-checker", "SEO checker",
     "What is wrong with this page, how bad is it, and what should be fixed first?"),
    ("ai-crawler-checker", "AI crawler checker",
     "Can ChatGPT, Claude, Perplexity and Google's AI Overviews read your site?"),
    ("robots-txt-tester", "Robots.txt tester",
     "Is this exact page open or blocked for Googlebot, Bingbot and the AI crawlers, and which line decides?"),
    ("meta-tag-checker", "Title and meta tag checker",
     "Is this page's title the right length, is it indexable, and what will a shared link show?"),
    ("json-ld-checker", "JSON-LD structured data checker",
     "Is this page's structured data valid, and is anything missing that a rich result needs?"),
    ("title-ii-date", "ADA Title II date checker",
     "Which ADA Title II website date applies to us, and which documents are exempt?"),
    ("redirect-checker", "Redirect chain checker",
     "Where does this address send people, through how many hops, and with which status codes?"),
    ("http-header-checker", "HTTP header checker",
     "Which headers does this page send, and are the ones search engines and browsers rely on right?"),
    ("serp-preview", "Search result preview",
     "How will a title and description look in a search result, and where will they be cut off?"),
    ("llms-txt-generator", "llms.txt generator",
     "How do I write an llms.txt file with my site's summary and key pages?"),
]


def audit_next(src: str, *, what: str, own: bool = False, summary: str | None = None,
               heading: str = "", phone: str = "") -> str:
    """Shown after a result: what one free check was, and what the Mac audit adds.

    The free download comes first (content standard: one clear next step, Buy
    beside it), counted through the hub with this page's tag."""
    try_src = f"{src}-try-free"
    intel = (f'<p class="intel-dl dl-mac">Intel Mac? {installer_link(try_src + "-intel", "Get the app", to=INTEL_DMG)}</p>'
             if INTEL else "")
    sample = (f'<a class="btn-ghost" href="{SAMPLE_REPORT}" data-ev="Sample report" '
              f'data-ev-button="{src}">See a sample report</a>' if HAS_SAMPLE else "")
    own_line = '\n  <p class="checker-own" id="checker-own"></p>' if own else ""
    summary = summary or (f"Docket runs {N_CHECKS} checks across your whole site, ranked by "
                         "what to fix first, each with where it is and the change to make. "
                         "The free download shows your score and the top problem in full.")
    # With a heading, the next step is said first and the line about the short check is dropped.
    top = f"\n  <h2>{heading}</h2>" if heading else ""
    if heading:
        # The fuller next step: the price, then the free download and Buy as two equal buttons, then the small facts.
        sample = (f'<p class="hero-note"><a href="{SAMPLE_REPORT}" data-ev="Sample report" '
                  f'data-ev-button="{src}">See a sample report</a></p>' if HAS_SAMPLE else "")
        return f"""
<div class="checker-next" id="checker-next" hidden>{top}{own_line}
  <p>{summary}</p>
  <div class="buy-block compact">
    {price_line()}
    <div class="hero-cta">
      {download_links(try_src, "Download", button=True)}
      <a class="btn buy-btn" href="{checkout_url(src)}" data-ev="Buy" data-ev-price="{PRICE_TODAY}"
         data-ev-button="{src}">Buy Docket</a>
    </div>{phone}
    {price_req_html()}
    <p class="hero-note">{REFUND_DAYS}-day refund, no conditions.</p>
    {intel}{sample}
  </div>
</div>"""
    return f"""
<div class="checker-next" id="checker-next" hidden>{top}{own_line}
  <p><strong>That was {what}.</strong> {summary}</p>
  <div class="buy-block compact">
    <div class="hero-cta">
      {download_links(try_src, "Download", button=True)}
      <a class="btn-ghost" href="{checkout_url(src)}" data-ev="Buy" data-ev-price="{PRICE_TODAY}"
         data-ev-button="{src}">Buy Docket</a>
      {sample}
    </div>
    {price_line()}
    {price_req_html()}
    <p class="hero-note">{REFUND_DAYS}-day refund, no conditions.</p>
    {intel}
  </div>
</div>"""



def how_it_works(you_see: list[str], *, free: str, steps: list[str], step_up: str, addon: str = "") -> str:
    """No sign-up, three steps, what the result shows, then the step up to the app.

    Matthew, 2026-11-06, from reading the free-tool pages of the big SEO suites: they all say
    "no sign-up", give three steps and list what the report contains before the button is
    pressed, and end on what the paid product adds. Every argument is written for its own page:
    one block worded the same on five pages put three of them over lint.py's shared-phrasing
    limit, which is the near-duplicate signal search engines act on."""
    return f"""
<section class="tool-how" aria-label="How this checker works">
<p class="tool-free"><strong>Free, no sign-up required.</strong> {free}</p>
<ol class="tool-steps">{"".join(f"<li>{x}</li>" for x in steps)}</ol>
<p class="tool-see-h"><strong>You will see:</strong></p>
<ul class="tool-see">{"".join(f"<li>{x}</li>" for x in you_see)}</ul>
<p class="tool-step-up">{step_up}</p>
{addon_line(addon)}</section>"""


def addon_line(lead: str) -> str:
    """The Chrome add-on, offered where someone has just pasted one address to check one page (CEO, 2026-11-07,
    ratings step 1: put it where people who already want it will find it). The lead is worded per page."""
    if not lead:
        return ""
    return (f'<p class="tool-addon">{lead} The free <a href="{CHROME_ADDON}" rel="noopener" data-ev="Install" '
            f'data-ev-button="tools-addon">Docket SEO add-on for Chrome</a> does it from the tab you are on, '
            f'with nothing uploaded.</p>\n')

def hub() -> Path:
    items = "".join(
        f'<li><a href="/tools/{slug}/"><strong>{html.escape(name)}</strong></a>: {html.escape(q)}</li>'
        for slug, name, q in TOOLS)
    body = f"""
<p class="lede">Free checks you can start in your browser. Check up to 25 pages of a site, or look
more closely at one page. No sign-up required and nothing to install.</p>
<ul class="tool-list">{items}</ul>

<h2>Which one to use</h2>
<p><strong>You want to find problems across your website.</strong> The
<a href="/tools/website-checker/">website checker</a> reads up to 25 pages and puts the top issues
in order, with counts and example paths. Allow about 30 seconds for this quick check.</p>
<p><strong>You want to know what is wrong with a page, and what to fix first.</strong> Start with the
SEO checker. It reads the page and its robots.txt, gives a score, counts the problems in each area and
puts the worst one at the top with the fix. The checkers below go deeper on one question each.</p>
<p><strong>A page dropped out of search, or never showed up.</strong> Start with the robots.txt
tester. Paste the page's own address, not the homepage, because rules are written per path and the
homepage can be open while a whole section is closed. It names the line that decides, which is the
line to change.</p>
<p><strong>ChatGPT, Claude or Perplexity never mention you.</strong> The AI crawler checker reads the
same file for the crawlers those assistants send, and splits the ones that let an assistant quote
you from the ones that only collect training data. Blocking the second kind is a reasonable choice;
blocking the first kind usually is not.</p>

<p><strong>A search result shows the wrong title, or a cut-off one.</strong> The title and meta tag
checker measures the title and description the way Docket does, by width rather than character
count, and checks the tags that decide whether the page can be indexed and what a shared link shows.</p>
<p><strong>An old link lands somewhere odd, or the browser says too many redirects.</strong> The
redirect checker follows the address one hop at a time and shows each status code, so the hop that
loops or should not be there is easy to spot. The HTTP header checker reads what the final response
says about indexing, caching and security.</p>
<p><strong>You are writing a new title and want to see it first.</strong> The search result
preview shows the title and description as a result would, before anything is published, and marks
where Docket expects each to be cut off. It needs no address: type the words and watch.</p>
<p><strong>You want the basics checked on every page you open.</strong> The free
<a href="{CHROME_ADDON}" rel="noopener" data-ev="Install" data-ev-button="tools-chrome-addon">Docket SEO add-on for Chrome</a>
checks the page in the tab you are on, in your browser, with nothing uploaded and no account.</p>
<p><strong>Stars, prices or FAQs never appear under your result.</strong> The JSON-LD checker reads
every structured data block on the page, says which line breaks the JSON, and lists the properties a
rich result needs that are missing.</p>

<h2>What a free check can and cannot tell you</h2>
<p>The <a href="/tools/website-checker/">website checker</a> reads up to 25 pages and keeps only a
summary for one hour. The page checkers below read what a crawler would read at the moment you ask: one robots.txt file, for one
page. It cannot see a firewall or CDN that refuses a crawler the file allows, and it does not look at
the rest of your site. The rules come from Docket, the desktop app these pages belong to, so a free check
and the app give the same answer for the same page. The checkers fetch only what they need, name
themselves in the request, keep a copy for a few minutes so repeated checks do not hit your server,
and store nothing about the sites checked.</p>
<p>Docket runs {N_CHECKS} checks across a site and checks robots.txt rules for {F.ai_agents()} AI crawlers.
A separate check requests your homepage as {len(F.probes()['ai'])} AI crawlers plus {F.probes()['search']}
to find server refusals the file cannot show. It ranks what to fix first.</p>
<p>Comparing tools? <a href="/best/seo-audit-software-no-subscription/">SEO audit software with no monthly subscription</a> and <a href="/best/free-seo-audit-tools/">free SEO audit tools and their limits</a>.</p>
<h2>Choosing between audit tools?</h2>
<p>These pages set Docket beside the tools people most often weigh it against. Each vendor's prices
and limits are read from its own pages and dated, each page ends with when to pick the other tool
instead, and each shows a real Docket audit.</p>
<ul class="tool-list">
<li><a href="/vs/se-ranking-vs-screaming-frog/"><strong>SE Ranking vs Screaming Frog</strong></a>:
a cloud audit metered by pages per month against a desktop crawler with no meter.</li>
<li><a href="/vs/ahrefs-site-audit-alternative/"><strong>Docket vs Ahrefs Site Audit</strong></a>:
one module of a keyword and backlink platform against a one-time Mac audit.</li>
<li><a href="/vs/seoptimer-alternative/"><strong>SEOptimer alternative</strong></a>: white-label reports and a
monthly crawl allowance against an unmetered audit you run yourself.</li>
</ul>

{buy_block("tools-hub", try_app="tools-hub-try-free")}
"""
    return render(
        cat="tools", slug="",
        title="Free SEO checkers: robots.txt, meta tags, schema",
        desc=("Free online SEO checkers: robots.txt for Googlebot and AI crawlers, title and meta "
              "tags, and JSON-LD structured data, for any page. No account."),
        h1="Free SEO checkers",
        crumb='<a href="/">Docket</a> / Tools',
        body=body,
        published="2026-10-06",
        schema_type="CollectionPage",
        faq=[
            ("Are these tools free?",
             "Yes. These tools are free to use, with no account and nothing to install."),
            ("Do they check my whole site?",
             'No. The page checkers read one page at a time. The website checker reads up to 25 pages. '
             'The free <a href="/download/">Check Engine SEO app</a> checks the whole site.'),
            ("Do you store the sites I check?",
             'The checkers set no cookie and store nothing in your browser. The website checker '
             'keeps a summary of the result for one hour so a repeat check is quick. '
             'Its daily counts are deleted when the day ends. '
             'See the <a href="/legal/privacy/">privacy page</a> for what each tool sends and keeps.'),
        ],
    )


#: Who the robots.txt tester asks about, in table order. Search engines first,
#: then the AI crawlers that decide whether an assistant can cite a page, then
#: the training crawlers.
ROBOTS_AGENTS = [
    ("Googlebot", "Google", "Google Search, including AI Overviews and AI Mode"),
    ("Bingbot", "Microsoft", "Bing, and Copilot, which crawls as Bingbot"),
    ("Applebot", "Apple", "Siri and Spotlight suggestions"),
    ("DuckDuckBot", "DuckDuckGo", "DuckDuckGo search"),
    ("OAI-SearchBot", "OpenAI", "ChatGPT Search results"),
    ("ChatGPT-User", "OpenAI", "ChatGPT fetching a page a user asked about"),
    ("Claude-SearchBot", "Anthropic", "Claude's search results"),
    ("PerplexityBot", "Perplexity", "Perplexity's index and citations"),
    ("GPTBot", "OpenAI", "OpenAI model training"),
    ("ClaudeBot", "Anthropic", "Anthropic model training"),
    ("Google-Extended", "Google", "Gemini training and grounding, not Search"),
    ("CCBot", "Common Crawl", "the open web corpus many models train on"),
]

#: Small robots.txt files that rule readers get wrong, recorded by Article Studio
#: on 22 November 2026. "must" is what RFC 9309 and Google's robots.txt
#: documentation (last updated 23 October 2026) say a crawler does. "older" and
#: "newer" are what Python's standard urllib.robotparser answered for the same
#: file, served through a stub rather than the network. A file is either the
#: robots.txt text or the HTTP status the server gave for robots.txt.
#: scripts/test_robots_tester_upgrade_1122.py runs every case through the
#: Worker's own reader and fails if its answer stops matching "must".
ROBOTS_CASES_READ = "22 November 2026"
ROBOTS_PYTHON = {"older": "3.14.2", "newer": "3.15.2"}
ROBOTS_CASES = [
    # (label, file or status, crawler, page, must allow, older allows, newer allows)
    ("The longest rule wins", "User-agent: *\nDisallow: /shop\nAllow: /shop/sale",
     "Googlebot", "/shop/sale/boots", True, False, True),
    ("A tie goes to Allow", "User-agent: *\nDisallow: /page\nAllow: /page",
     "Googlebot", "/page", True, False, True),
    ("A named group replaces *", "User-agent: *\nDisallow: /\n\nUser-agent: Googlebot\nDisallow:",
     "Googlebot", "/blog/", True, True, True),
    ("$ anchors the end", "User-agent: *\nDisallow: /*.pdf$",
     "Bingbot", "/guide.pdf", False, True, False),
    ("$ and a query string", "User-agent: *\nDisallow: /*.pdf$",
     "Bingbot", "/guide.pdf?v=2", True, True, True),
    ("Paths are case-sensitive", "User-agent: *\nDisallow: /Private/",
     "Googlebot", "/private/report", True, True, True),
    ("A version on the user-agent line", "User-agent: ChatGPT-User/2.0\nDisallow: /",
     "ChatGPT-User", "/", False, True, True),
    ("A blank line inside a group", "User-agent: GPTBot\n\nDisallow: /",
     "GPTBot", "/", False, True, False),
    ("No robots.txt", 404, "Googlebot", "/", True, True, True),
    ("robots.txt refused", 403, "Googlebot", "/", True, False, False),
    ("robots.txt server error", 503, "Googlebot", "/", False, False, False),
]
_SMALL = ("no", "one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten",
          "eleven", "twelve")


def _small(n: int) -> str:
    return _SMALL[n] if 0 <= n < len(_SMALL) else str(n)


def _verdict(allowed: bool) -> str:
    return "Allowed" if allowed else "Blocked"


def _tester_says(case) -> str:
    """What this page shows for the case: the Worker's answer, except a refused file."""
    _label, file, _agent, _path, must = case[:5]
    if file in (401, 403):
        return f"Unknown: the site refused this tester (Google: {_verdict(must).lower()})"
    return _verdict(must)


def robots_cases_table() -> str:
    rows = []
    for case in ROBOTS_CASES:
        label, file, agent, path, must, older, newer = case
        if isinstance(file, int):
            shown = f"robots.txt answers HTTP <code>{file}</code>"
        else:
            shown = "<code>" + "<br>".join(html.escape(line) for line in file.split("\n") if line) + "</code>"
        rows.append(
            f"<tr><td><strong>{html.escape(label)}</strong><br>{shown}<br>Page <code>{html.escape(path)}</code>, "
            f"crawler <code>{html.escape(agent)}</code></td><td>{_verdict(must)}</td><td>{_tester_says(case)}</td>"
            f"<td>{_verdict(older)}</td></tr>")
    return ('<div class="wrap-tbl"><table class="cmp" id="robots-cases">\n'
            f'<thead><tr><th>The file and the page</th><th>What crawlers must do</th><th>This tester</th>'
            f'<th>Python {ROBOTS_PYTHON["older"]}</th></tr></thead>\n<tbody>\n' + "\n".join(rows) + "\n</tbody></table></div>")


def robots_case_counts() -> dict:
    total = len(ROBOTS_CASES)
    refused = sum(1 for c in ROBOTS_CASES if c[1] in (401, 403))
    older = sum(1 for c in ROBOTS_CASES if c[5] != c[4])
    newer = sum(1 for c in ROBOTS_CASES if c[6] != c[4])
    return {"total": total, "tester": total - refused, "refused": refused, "older": older, "newer": newer,
            "fixed": older - newer}


def _robots_example() -> str:
    matcher = Path(__file__).resolve().parents[2] / "workers/ai-crawler-check/src/robots.js"
    # The title tests build a partial snapshot that only carries the page checker.
    if not matcher.is_file():
        return ""
    robots = """User-agent: Googlebot
Disallow: /drafts/
Allow: /drafts/preview/

User-agent: GPTBot
Disallow: /drafts/
Disallow: /notes/"""
    urls = [f"https://example.com{path}" for path in
            ("/", "/drafts/story/", "/drafts/preview/story/", "/notes/update/")]
    agents = ["Googlebot", "GPTBot"]
    verdict = """
function exampleVerdict(parsed, agent, address) {
  const url = new URL(address);
  const result = evaluate(parsed, agent, url.pathname + url.search);
  return (result.allowed ? 'Allowed' : 'Blocked') + (result.rule ? ' by ' + result.rule : ', no rule matches');
}
"""
    node = f"""import {{ parseRobots, evaluate }} from {json.dumps(matcher.as_uri())};
import {{ readFileSync }} from 'node:fs';
{verdict}
const [file, urls, agents] = JSON.parse(readFileSync(0, 'utf8'));
const parsed = parseRobots(file);
console.log(JSON.stringify(urls.map(url => agents.map(agent => exampleVerdict(parsed, agent, url)))));
"""
    result = subprocess.run(["node", "--input-type=module", "-e", node],
                            input=json.dumps([robots, urls, agents]), text=True,
                            stdout=subprocess.PIPE, check=True)
    rows = "".join(
        f'<tr><th scope="row"><code>{html.escape(url)}</code></th>'
        + "".join(f"<td>{html.escape(answer)}</td>" for answer in answers) + "</tr>"
        for url, answers in zip(urls, json.loads(result.stdout)))
    facts = F.robots_txt_facts()
    read = _human_date(facts["read"])
    return f"""
<h2>How do I test a robots.txt file before it goes live?</h2>
<p>Try the sample below, or paste your own rules over it. The table checks the example addresses
using the text in the box. You can change that text without changing a file on your site.
The check runs in this page with the same matcher as the live URL test above.</p>
<form id="robots-example" class="serp-form" method="post">
  <label for="robots-example-file">Robots.txt rules</label>
  <textarea id="robots-example-file" rows="8" spellcheck="false">{html.escape(robots)}</textarea>
  <button class="btn" type="submit">Test these rules</button>
  <p id="robots-example-status" role="status" aria-live="polite"></p>
</form>
<div class="wrap-tbl"><table class="cmp" id="robots-example-results">
<caption>What each crawler may read under these rules</caption>
<thead><tr><th scope="col">URL</th><th scope="col">Googlebot</th><th scope="col">GPTBot</th></tr></thead>
<tbody>{rows}</tbody></table></div>
<p>Look at the preview URL. The longer <code>Allow</code> wins for Googlebot because both paths
match. GPTBot has its own group and only has a <code>Disallow</code> for that folder. Try adding
the preview rule to its group, then run the test again and see which verdict changes.</p>
<p>The notes URL shows how a rule in one group applies to that crawler. The home page shows what
happens when neither crawler has a matching path. On your own site, start with a page meant for
search and a page you meant to block so you can spot an overly broad rule.</p>
<p class="verified-note">Rule sources read {read}.
{comparisons.source_link("Robots.txt standard", facts["sources"]["rfc9309"])} and
{comparisons.source_link("Google's robots.txt rules", facts["sources"]["google_spec"])}.</p>
<script type="module" id="robots-example-matcher">
{matcher.read_text(encoding="utf-8")}
{verdict}
const form = document.getElementById('robots-example');
const file = document.getElementById('robots-example-file');
const status = document.getElementById('robots-example-status');
const rows = document.querySelectorAll('#robots-example-results tbody tr');
const agents = {json.dumps(agents)};
form.addEventListener('submit', event => {{
  event.preventDefault();
  const parsed = parseRobots(file.value);
  for (const row of rows) {{
    agents.forEach((agent, index) => {{
      row.cells[index + 1].textContent = exampleVerdict(parsed, agent, row.cells[0].textContent);
    }});
  }}
  status.textContent = 'Results updated for the rules in the box.';
}});
</script>
"""


def robots_tester() -> Path:
    n = robots_case_counts()
    rows = "".join(
        f'<tr data-agent="{html.escape(a)}"><td><code>{html.escape(a)}</code></td>'
        f'<td>{html.escape(o)}</td><td>{html.escape(w)}</td><td class="verdict"></td></tr>'
        for a, o, w in ROBOTS_AGENTS)
    agents = ",".join(a for a, _, _ in ROBOTS_AGENTS)
    body = f"""
<p class="lede">This free robots.txt tester checks whether a page is allowed or blocked for
Googlebot, Bingbot and the AI crawlers. Paste the page address to see which robots.txt rule
decides. No sign-up is needed. It tests crawl rules, not whether a page is indexed or whether
a firewall lets a crawler through.</p>

<form class="checker-form" id="checker" autocomplete="off" novalidate>
  <label for="checker-url">Page address</label>
  <div class="checker-row">
    <input id="checker-url" name="url" type="text" inputmode="url"
           placeholder="yourbusiness.com/services/" spellcheck="false" required>
    <button class="btn" type="submit">Test this page</button>
  </div>
  <label for="checker-agent" class="checker-extra">Another crawler (optional)</label>
  <input id="checker-agent" class="checker-extra-input" type="text" placeholder="e.g. AhrefsBot"
         spellcheck="false" maxlength="40">
  <p class="checker-status" id="checker-status" role="status" aria-live="polite"></p>
</form>

<div class="wrap-tbl"><table class="cmp checker-table" id="robots-table">
<thead><tr><th>Crawler</th><th>Who</th><th>What it is for</th><th>This page</th></tr></thead>
<tbody>{rows}</tbody></table></div>
<p class="checker-sitemaps" id="checker-sitemaps" hidden></p>
{how_it_works([
    "Allowed or blocked for Googlebot, Bingbot and the AI crawlers, one row each",
    "The exact robots.txt line that decides, so you know which line to change",
    "The sitemaps the file lists",
], free="It works on any site, with nothing to verify first.",
   steps=["Paste the address of the page that dropped out of search, not only the homepage.",
          "Add another crawler's name if you want one, then press <strong>Test this page</strong>.",
          "Read each crawler's verdict beside the line that decides it."],
   step_up=(f'One file, read for one page. <a href="/download/">Docket</a> checks robots.txt rules for '
            f"{F.ai_agents()} AI crawlers across your site. A separate check requests your homepage as "
            f"{len(F.probes()['ai'])} AI crawlers plus {F.probes()['search']} to catch server refusals "
            f"the file cannot show, among its {N_CHECKS} checks."))}
{audit_next("tools-robots-tester", what="one file, read for one page")}

<h2>How to read your robots.txt checker result</h2>
<p><strong>Allowed</strong> or <strong>Blocked</strong> is what the file tells that crawler about this
page. The rule beside it is the line that decided, and "named in your file" means a group addresses
that crawler by name, so your <code>*</code> rules no longer apply to it. If no line matches, the page
is allowed.</p>
<p>The rules follow RFC 9309, the robots.txt standard, and match the parser inside Docket. A crawler
obeys every group that names it; only if none does, it obeys the <code>*</code> groups. The longest
matching rule wins, and <code>Allow</code> wins a tie. <code>*</code> matches any run of characters and
a <code>$</code> at the end anchors it. If the server answers robots.txt with a server error, crawlers
stay out of the whole site; if it answers "not found", everything is allowed.</p>

<h2>Where robots.txt testers disagree</h2>
<p>A tester is only as right as the rule reader inside it. On {ROBOTS_CASES_READ} we wrote {_small(n["total"])} small
robots.txt files, each testing one rule, and ran each one through this tester's reader (its source code, run on our own
computer) and through the reader that comes with Python (<code>urllib.robotparser</code>). Then we compared both with what RFC 9309 and Google's robots.txt
documentation say a crawler must do.</p>
{robots_cases_table()}
<p>This tester gave the required answer on {_small(n["tester"])} of the {_small(n["total"])}. On the other one, a site
that refuses robots.txt with <code>403</code>, it says it cannot know. Google reads any <code>4xx</code> except
<code>429</code> as "no file" and crawls everything, but a site that refuses this tester may still serve its file to
crawlers it trusts, so the tester does not guess.</p>
<p>Python {ROBOTS_PYTHON["older"]} gave a different answer on {_small(n["older"])} of the {_small(n["total"])}. It took the
first matching rule instead of the longest, read <code>*</code> and <code>$</code> as plain characters, dropped a group
at a blank line, missed the version on the user-agent line, and treated a refused file as a block.
Python {ROBOTS_PYTHON["newer"]} fixed {_small(n["fixed"])} of those, and the version and the refused file still differ.
If a script or tool you rely on reads robots.txt, try the files above on it before you trust its verdict.</p>

{_robots_example()}

<h2>Where did Google's robots.txt tester go?</h2>
<p>Google no longer runs a robots.txt Tester in Search Console. In its place is the robots.txt report. It shows
which robots.txt files Google found for the top {comparisons._GRR["top_hosts"]} hosts of a property, when each was last crawled, and any warnings or
errors, and it lets you request a recrawl of a file in an emergency. It is available only for properties at the domain
level, and Google's help page describes no way to type in a page address and see whether that page is blocked.</p>
<p>This tester does that part. It fetches the file the way a crawler would, for the page you give it, and shows which
rule decided. Use the report to see what Google last fetched, and this to see what a rule does to a page.</p>
<p>When you change the file, compare what Google last fetched with the copy your site serves now.
{comparisons.source_link("Google's guide to updating robots.txt", comparisons._GRR["claims"][1][1])}
points to the report to copy the file and to request a recrawl. Read
{comparisons.CHECKED_HUMAN["gsc-robots-report"]}.</p>

<h2>What robots.txt does not do</h2>
<ul>
<li><strong>It does not remove a page from search.</strong> A blocked page can still be indexed from
links pointing at it, without its content. To keep a page out, allow crawling and add a
<code>noindex</code> tag.</li>
<li><strong>It is a request, not a lock.</strong> Well-behaved crawlers obey it. A firewall or CDN rule
is what actually refuses a request, and this tester cannot see one.</li>
<li><strong>It is per host.</strong> <code>www.</code> and the bare domain, and every subdomain, each
have their own file. The tester reads the file for the host you type.</li>
<li><strong>It is not the only signal an AI crawler may read.</strong> This tester reads <code>Allow</code> and
<code>Disallow</code> only. Anthropic says that since 30 October 2026 it also honors a &ldquo;no AI training&rdquo;
signal from an IETF draft, written as a <code>Content-Usage</code> line, which this tester ignores. A rule that names
<code>ClaudeBot</code> still takes priority over it: see <a href="/learn/what-is-claudebot/">what is ClaudeBot</a>.</li>
</ul>

<h2>Checking every page</h2>
<p>Docket also checks the <code>noindex</code> tags and headers this tester cannot see,
then ranks what to fix with the rest of its {N_CHECKS} checks.</p>
{buy_block("tools-robots-tester", try_app="tools-robots-tester-try-free")}

<h2>Related</h2>
<ul>
<li><a href="/tools/website-checker/">Free website checker: check up to 25 pages</a></li>
<li><a href="/learn/seo-audit/">What an SEO audit checks beyond robots.txt</a></li>
<li><a href="/best/free-seo-audit-tools/">Free website audit tools and their limits</a></li>
<li><a href="/tools/ai-crawler-checker/">AI crawler checker: can ChatGPT read your site?</a></li>
<li><a href="/learn/ai-crawler-directives/">Which AI crawlers to block and which to keep</a></li>
<li><a href="/learn/does-noindex-stop-ai-crawlers/">Does noindex stop AI crawlers?</a></li>
<li><a href="/learn/what-is-robots-txt/">What robots.txt controls, and what it cannot</a></li>
<li><a href="/learn/crawler-directives/">Crawler directives: robots.txt, meta robots and X-Robots-Tag</a></li>
<li><a href="/vs/ahrefs-site-audit-alternative/">Ahrefs Site Audit</a>: what a paid crawler checks, and how a crawl is paid for</li>
</ul>
{comparisons._verified_note("gsc-robots-report", closing="Google's pages change; if one has moved on from what is described here, <a href='/contact/'>tell us</a> and it will be corrected.")}

<script>
(function () {{
  {NO_SITE_JS}
  var ENDPOINT = {json.dumps(WORKER + "/check")};
  var AGENTS = {json.dumps(agents)};
  var form = document.getElementById('checker');
  var input = document.getElementById('checker-url');
  var extra = document.getElementById('checker-agent');
  var status = document.getElementById('checker-status');
  var tbody = document.querySelector('#robots-table tbody');
  if (!form || !window.fetch) return;
  function say(t) {{ status.textContent = t; }}
  function row(agent) {{
    var tr = tbody.querySelector('tr[data-agent="' + agent + '"]');
    if (tr) return tr;
    tr = document.createElement('tr'); tr.setAttribute('data-agent', agent); tr.className = 'custom';
    ['', '', 'the crawler you added', ''].forEach(function (t, i) {{
      var td = document.createElement('td'); if (i === 0) {{ var c = document.createElement('code'); c.textContent = agent; td.appendChild(c); }} else td.textContent = t;
      if (i === 3) td.className = 'verdict'; tr.appendChild(td);
    }});
    tbody.appendChild(tr); return tr;
  }}
  form.addEventListener('submit', function (e) {{
    e.preventDefault();
    var v = (input.value || '').trim();
    if (!v) {{ say('Enter a page address.'); return; }}
    var custom = (extra.value || '').trim().replace(/[^A-Za-z_-]/g, '');
    [].forEach.call(tbody.querySelectorAll('tr.custom'), function (tr) {{ tr.remove(); }});
    var agents = AGENTS + (custom ? ',' + custom : '');
    if (custom) row(custom);
    var path = '/';
    try {{ var u = new URL(/^[a-z]+:\\/\\//i.test(v) ? v : 'https://' + v); path = (u.pathname || '/') + (u.search || ''); }} catch (err) {{}}
    [].forEach.call(tbody.querySelectorAll('.verdict'), function (c) {{ c.textContent = '…'; c.className = 'verdict'; }});
    say('Reading robots.txt…');
    fetch(ENDPOINT + '?url=' + encodeURIComponent(v) + '&path=' + encodeURIComponent(path) + '&agents=' + encodeURIComponent(agents))
      .then(function (r) {{ return r.json().then(function (j) {{ return {{ ok: r.ok, j: j }}; }}); }})
      .then(function (res) {{
        var j = res.j;
        var missing = j.error ? '' : noSite(j);
        if (!res.ok || j.error || missing) {{ say(j.error || missing || 'That address could not be checked.'); [].forEach.call(tbody.querySelectorAll('.verdict'), function (c) {{ c.textContent = ''; }}); return; }}
        var refused = j.state === 'unavailable' && (j.status === 401 || j.status === 403);
        (j.results || []).forEach(function (r) {{
          var c = row(r.agent).querySelector('.verdict');
          if (refused) {{ c.className = 'verdict'; c.textContent = 'Unknown: the site refused this tester'; return; }}
          c.className = 'verdict ' + (r.allowed ? 'yes' : 'no');
          var how = r.governedBy === 'name' ? 'named in your file' : r.governedBy === 'wildcard' ? 'by your * rules' : r.governedBy === 'status' ? 'by the server’s answer' : 'no rule matches';
          c.textContent = (r.allowed ? 'Allowed' : 'Blocked') + ': ' + how + (r.rule ? ' (' + r.rule + ')' : '');
        }});
        var msg = {{ parsed: 'Read ' + j.robots_url + ' for ' + j.path + '.', unavailable: (j.status === 401 || j.status === 403) ? j.robots_url + ' refused this checker (HTTP ' + j.status + '). The site may send crawlers it trusts a file this checker cannot see, so the answer is unknown.' : j.robots_url + ' was not found (HTTP ' + j.status + '), so every crawler may crawl.', unreachable: j.robots_url + ' could not be read' + (j.status ? ' (HTTP ' + j.status + ')' : '') + ', so crawlers stay out until it can.', blocked: j.note || 'That address could not be checked.' }}[j.state] || '';
        if (j.note && j.state !== 'blocked') msg += ' ' + j.note;
        if (j.warnings && j.warnings.length) msg += ' ' + j.warnings.slice(0, 2).join(' ');
        say(msg);
        var sm = document.getElementById('checker-sitemaps');
        if (j.sitemaps && j.sitemaps.length) {{ sm.textContent = 'Sitemaps listed in the file: ' + j.sitemaps.join(', '); sm.hidden = false; }} else sm.hidden = true;
        var next = document.getElementById('checker-next'); if (next) next.hidden = false;
        if (window.plausible) window.plausible('Checker', {{ props: {{ tool: 'robots', state: j.state }} }});
      }})
      .catch(function () {{ say('The tester could not be reached. Try again in a minute.'); }});
  }});
}})();
</script>
"""
    return render(
        cat="tools", slug="robots-txt-tester",
        social_title_matches_title=True,
        modified="2026-12-03",
        title="Robots txt tester: free robots.txt checker for any page",
        desc=("Free robots.txt tester and checker. Enter a page URL to see whether Googlebot, "
              "Bingbot and AI crawlers may crawl it, and the rule that decides."),
        h1="Robots txt tester: check crawler access",
        crumb='<a href="/">Docket</a> / <a href="/tools/">Tools</a> / Robots.txt tester',
        body=body,
        published="2026-10-06",
        schema_type="WebPage",
        faq=[
            ("Is this robots.txt checker free?",
             "Yes. Paste a page address with no sign-up. The checker reads the robots.txt for "
             "that host and tests the rules for Googlebot, Bingbot, AI crawlers and a crawler "
             "you name. It does not check indexing or firewall access."),
            ("Where is the robots.txt tester in Google Search Console?",
             "Google replaced it with the robots.txt report, which lists the files Google found, when it last crawled "
             "them and any errors. The report does not take a page address, so to see whether one page is blocked, "
             "paste its address into the tester on this page."),
            ("How do I test my robots.txt?",
             "Paste the address of a page into the tester above. It fetches the site's robots.txt, "
             "applies the rules the way crawlers do, and shows for each crawler whether that page is "
             "allowed and which line decided."),
            ("Does Disallow in robots.txt remove a page from Google?",
             "No. It stops Googlebot fetching the page, but the page can still be indexed from links "
             "to it, without its content. To keep a page out of search, allow crawling and add a "
             "noindex tag."),
            ("Why is a page blocked when my * rules allow it?",
             "Because a group names that crawler. A crawler that finds a group addressed to it by "
             "name obeys only that group and ignores the * rules entirely."),
            ("Why do two robots.txt testers give different answers?",
             "Because their rule readers differ. A crawler that follows RFC 9309 uses the longest matching rule, "
             "lets Allow win a tie, reads * and $ as patterns and treats a missing file as no rules. A reader that "
             "takes the first matching rule or ignores the patterns can call the same page blocked. In our test, "
             f"Python {ROBOTS_PYTHON['older']}'s built-in reader disagreed with the standard on "
             f"{_small(n['older'])} of {_small(n['total'])} small files."),
        ],
    )


#: The result renderer both page checkers share: one list of findings, each
#: with its level, its label and what to do.
RESULT_JS = """
  function renderFindings(box, findings) {
    box.innerHTML = '';
    var order = { problem: 0, warning: 1, note: 2, ok: 3 };
    var words = { problem: 'Fix', warning: 'Worth fixing', note: 'Note', ok: 'Fine' };
    findings.slice().sort(function (a, b) { return order[a.level] - order[b.level]; }).forEach(function (f) {
      var li = document.createElement('li'); li.className = 'finding ' + f.level;
      var tag = document.createElement('span'); tag.className = 'finding-level'; tag.textContent = words[f.level] || f.level;
      var b = document.createElement('strong'); b.textContent = f.label;
      li.appendChild(tag); li.appendChild(b);
      if (f.detail) { var p = document.createElement('span'); p.className = 'finding-detail'; p.textContent = f.detail; li.appendChild(p); }
      box.appendChild(li);
    });
  }
  function checkPage(v, done, say) {
    say('Reading the page…');
    fetch(PAGE + '?url=' + encodeURIComponent(v))
      .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
      .then(function (res) {
        var j = res.j;
        if (!res.ok || j.error) { say(j.error || 'That address could not be checked.'); return; }
        done(j);
        var next = document.getElementById('checker-next'); if (next) next.hidden = false;
      })
      .catch(function () { say('The checker could not be reached. Try again in a minute.'); });
  }
"""


def _form(button: str, placeholder: str) -> str:
    return f"""
<form class="checker-form" id="checker" autocomplete="off" novalidate>
  <label for="checker-url">Page address</label>
  <div class="checker-row">
    <input id="checker-url" name="url" type="text" inputmode="url" placeholder="{placeholder}"
           spellcheck="false" required>
    <button class="btn" type="submit">{button}</button>
  </div>
  <p class="checker-status" id="checker-status" role="status" aria-live="polite"></p>
</form>"""


#: Robots tags and headers that noindex checkers read differently, recorded by
#: Article Studio on 22 November 2026. "google" and "bing" are what Google's
#: robots meta tag documentation (last updated 24 March 2026) and its JavaScript
#: SEO basics (last updated 4 March 2026), and Bing's "Robots meta tags and
#: attributes that Bing supports", say happens. "flags" is whether this checker
#: (workers/ai-crawler-check/src/page.js, checkMeta) reports a noindex for the
#: case. metas follows what extract() keeps: robots and googlebot only.
#: scripts/test_meta_tag_checker_upgrade_1122.py runs every case through
#: checkMeta with node and fails if its answer stops matching "flags".
META_CASES_READ = "22 November 2026"
META_CASES = [
    # (label, shown, metas, x_robots, google_drops, google, bing, flags)
    ("A robots tag", '<meta name="robots" content="noindex">', {"robots": ["noindex"]}, "",
     True, "Not indexed", "Not indexed", True),
    ("none", '<meta name="robots" content="none">', {"robots": ["none"]}, "",
     True, "Not indexed (none is noindex, nofollow)", "Not documented by Bing", True),
    ("Two robots tags that conflict", '<meta name="robots" content="index">\n<meta name="robots" content="noindex">',
     {"robots": ["index", "noindex"]}, "",
     True, "Not indexed: the more restrictive rule applies", "Not documented by Bing", True),
    ("A tag for Google only", '<meta name="googlebot" content="noindex">', {"googlebot": ["noindex"]}, "",
     True, "Not indexed", "Not documented by Bing", True),
    ("A tag for Bing only", '<meta name="bingbot" content="noindex">', {}, "",
     False, "Indexed: Google ignores other names", "Not indexed", False),
    ("A tag for Google News", '<meta name="googlebot-news" content="noindex">', {}, "",
     False, "Indexed in Search, kept out of News", "Not documented by Bing", False),
    ("A header", "X-Robots-Tag: noindex", {}, "noindex",
     True, "Not indexed", "Not indexed", True),
    ("A header for another crawler", "X-Robots-Tag: otherbot: noindex", {}, "otherbot: noindex",
     False, "Indexed: the rule names another crawler", "Not documented by Bing", True),
    ("A header for Bing only", "X-Robots-Tag: bingbot: noindex", {}, "bingbot: noindex",
     False, "Indexed", "Not documented by Bing", True),
    ("Google's own two-header example", "X-Robots-Tag: googlebot: nofollow\nX-Robots-Tag: otherbot: noindex, nofollow",
     {}, "googlebot: nofollow, otherbot: noindex, nofollow",
     False, "Indexed, links not followed", "Not documented by Bing", True),
    ("A removal date that has passed", '<meta name="robots" content="unavailable_after: 2026-11-01">',
     {"robots": ["unavailable_after: 2026-11-01"]}, "",
     True, "Dropped after the date", "Not documented by Bing", False),
    ("noindex added by JavaScript", "No robots tag in the HTML; a script adds noindex", {}, "",
     True, "Can be dropped once the page is rendered", "Not documented by Bing", False),
]


def _meta_flag(case) -> str:
    label, shown, metas, x, drops, google, bing, flags = case
    if not flags:
        return "Indexable"
    return "Noindex (header)" if x else "Noindex (page tag)"


def meta_case_counts() -> dict:
    agree = sum(1 for c in META_CASES if c[7] == c[4])
    return {"total": len(META_CASES), "agree": agree, "differ": len(META_CASES) - agree}


def meta_cases_table() -> str:
    rows = []
    for case in META_CASES:
        label, shown, metas, x, drops, google, bing, flags = case
        code = "<br>".join(html.escape(line) for line in shown.split("\n"))
        mark = "" if flags == drops else "<br><em>differs from Google</em>"
        rows.append(f"<tr><td><strong>{html.escape(label)}</strong><br><code>{code}</code></td>"
                    f"<td>{html.escape(google)}</td><td>{html.escape(bing)}</td>"
                    f"<td>{_meta_flag(case)}{mark}</td></tr>")
    return ('<div class="wrap-tbl"><table class="cmp" id="noindex-cases">\n'
            "<thead><tr><th>The tag or header</th><th>Google</th><th>Bing</th><th>This checker</th></tr></thead>\n"
            "<tbody>\n" + "\n".join(rows) + "\n</tbody></table></div>")


def meta_checker() -> Path:
    mc = meta_case_counts()
    body = f"""
<p class="lede">A title tag length checker: paste the address of any page and it measures the title against
about {TITLE_MAX} characters, the width Docket uses before a search result cuts it off, and the meta description
against {DESC_MIN} to {DESC_MAX}. It then reads the canonical, robots tags, headings and sharing tags, and says
what to fix.</p>
{_form("Check this page", "yourbusiness.com/services/")}
<div class="meta-summary" id="meta-summary" hidden>
  <dl>
    <dt>Title</dt><dd id="ms-title"></dd>
    <dt>Description</dt><dd id="ms-desc"></dd>
    <dt>Canonical</dt><dd id="ms-canon"></dd>
    <dt>H1</dt><dd id="ms-h1"></dd>
  </dl>
</div>
<ul class="findings" id="findings"></ul>
{how_it_works([
    "The title and meta description, measured the way Docket measures them, with a verdict on each",
    "Whether the page can be indexed, from its robots tag and its headers",
    "The canonical, the main heading, and what a shared link will show",
], free="Nothing to install; the page is read once and nothing about it is stored.",
   steps=["Paste the address of a live page, yours or a rival's.", "Press <strong>Check this page</strong>.",
          "Start with the first item: the worst comes first, with the change to make."],
   addon="Checking tags on many pages?",
   step_up=('One page at a time. <a href="/download/">Docket</a> measures the title and description of '
            "every page on your site and finds the pages that share a title or point a canonical at an "
            "address that cannot be indexed."))}
{audit_next("tools-meta-checker", what="one page, read once")}

<h2>How long should a title be?</h2>
<p>Search results cut a title off at about {TITLE_PX} pixels, which is roughly {TITLE_MAX} Latin characters.
Docket measures width rather than counting characters, because Chinese, Japanese and Korean characters
render about twice as wide: a {len(JA_TITLE)}-character Japanese title is {display_width(JA_TITLE)} wide and perfectly normal. Below
{TITLE_MIN} wide, a result has little to show. Put the words that say what the page is first; a
brand name at the end is the first thing to be cut.</p>

<h2>How long should a meta description be?</h2>
<p>Between {DESC_MIN} and {DESC_MAX} wide is the range Docket uses. Google writes its own snippet when the
description does not match what someone searched for, so the description is a suggestion. A good one
says what the page offers and why to click, in the first sentence.</p>

<h2>What the other checks mean</h2>
<ul>
<li><strong>Indexable.</strong> A <code>noindex</code> in a robots meta tag, or in the
<code>X-Robots-Tag</code> header, keeps the page out of search. The checker reads both, and a tag
named <code>googlebot</code>. It does not yet read the crawler name at the start of a header, so check
those by hand (see below).</li>
<li><strong>Canonical.</strong> It tells search engines which address to show for this page. Pointing at
another address is fine when it is deliberate, such as a filtered view pointing at the main list.</li>
<li><strong>H1, language and viewport.</strong> One main heading, a <code>lang</code> on the
<code>&lt;html&gt;</code> tag, and a viewport tag so phones get a page made for them.</li>
<li><strong>Open Graph.</strong> <code>og:title</code>, <code>og:description</code> and
<code>og:image</code> decide what a link shows when it is shared in a chat or on social media.</li>
</ul>

<h2>Where noindex checkers disagree</h2>
<p>A noindex rule can name one crawler, and a checker that ignores the name gives the wrong answer for
the others. On {META_CASES_READ} we ran {_small(mc["total"])} small cases through this checker's own
code and set its answer beside what Google and Bing document. It agreed with Google on
{_small(mc["agree"])} and differed on {_small(mc["differ"])}.</p>
{meta_cases_table()}
<p>Three things cause the differences. First, a header can start with a crawler name:
<code>X-Robots-Tag: otherbot: noindex</code> is Google's own example of a rule Google ignores, and this
checker reports it as a noindex for every search engine. Second, Google reads only the names
<code>robots</code>, <code>googlebot</code> and <code>googlebot-news</code> in a meta tag, and Bing reads
<code>robots</code> and <code>bingbot</code>, so a <code>bingbot</code> tag keeps a page out of Bing alone,
and this checker does not read it. Third, a removal date and a script are rules that act later, and a
checker reads the page as it is now, without running its scripts.</p>
<p>Google adds a warning about scripts: when the HTML it first fetches says noindex, it may skip running
the page's JavaScript, so a script that removes the noindex may never run. If a page should be indexed,
leave noindex out of the HTML the server sends. To read the tag and the header yourself, follow
<a href="/how-to/check-a-page-for-noindex/">how to check a page for noindex</a>.</p>

<h2>What one page cannot tell you</h2>
<p>Whether two pages <a href="/how-to/fix-duplicate-title-tags/">share the same title</a>, whether the canonical you point at is itself indexable, and
whether the page's text matches what its tags promise. Docket checks those across every page of a site,
with the rest of its {N_CHECKS} checks, and ranks what to fix first.</p>
{buy_block("tools-meta-checker", try_app="tools-meta-checker-try-free")}

<h2>Related</h2>
<ul>
<li><a href="/tools/website-checker/">Free website checker: check up to 25 pages</a></li>
<li><a href="/how-to/write-title-tags-that-fit/">Write title tags that fit</a></li>
<li><a href="/how-to/write-meta-descriptions/">Write meta descriptions for every page</a></li>
<li><a href="/how-to/fix-favicon-not-showing-in-search/">Fix a favicon that is not showing</a></li>
<li><a href="/tools/json-ld-checker/">JSON-LD structured data checker</a></li>
<li><a href="/tools/robots-txt-tester/">Robots.txt tester</a></li>
<li><a href="/how-to/check-a-page-for-noindex/">How to check a page for noindex</a></li>
</ul>

<script>
(function () {{
  var PAGE = {json.dumps(WORKER + "/page")};
  {RESULT_JS}
  var form = document.getElementById('checker');
  var input = document.getElementById('checker-url');
  var status = document.getElementById('checker-status');
  if (!form || !window.fetch) return;
  function say(t) {{ status.textContent = t; }}
  function set(id, t) {{ document.getElementById(id).textContent = t; }}
  form.addEventListener('submit', function (e) {{
    e.preventDefault();
    var v = (input.value || '').trim();
    if (!v) {{ say('Enter a page address.'); return; }}
    checkPage(v, function (j) {{
      var m = j.meta;
      set('ms-title', m.title ? m.title + ' (' + m.titleWidth + ' wide)' : 'none');
      set('ms-desc', m.description ? m.description + ' (' + m.descriptionWidth + ' wide)' : 'none');
      set('ms-canon', m.canonical || 'none');
      set('ms-h1', m.h1 && m.h1.length ? m.h1.join(' | ') : 'none');
      document.getElementById('meta-summary').hidden = false;
      renderFindings(document.getElementById('findings'), m.findings);
      var n = m.findings.filter(function (f) {{ return f.level === 'problem' || f.level === 'warning'; }}).length;
      say('Read ' + j.final_url + (j.redirects && j.redirects.length ? ' after ' + j.redirects.length + ' redirect(s)' : '') + '. ' + (n ? n + ' thing' + (n === 1 ? '' : 's') + ' to fix.' : 'Nothing to fix on this page.'));
      if (window.plausible) window.plausible('Checker', {{ props: {{ tool: 'meta', issues: String(n) }} }});
    }}, say);
  }});
}})();
</script>
"""
    return render(
        cat="tools", slug="meta-tag-checker",
        modified="2026-11-22",
        title="Title tag length checker (free): meta, noindex, OG",
        desc=(f"Free title tag length checker: paste a page to see if its title (about {TITLE_MAX} characters) and "
              "meta description fit, plus noindex, canonical, H1 and Open Graph tags."),
        h1="Title tag and meta description length checker",
        crumb='<a href="/">Docket</a> / <a href="/tools/">Tools</a> / Title and meta tag checker',
        body=body,
        published="2026-10-06",
        schema_type="WebPage",
        faq=[
            ("How long should a title tag be?",
             f"Up to about {TITLE_PX} pixels, roughly {TITLE_MAX} Latin characters, before search results "
             "cut it off. Width matters more than count: East Asian characters are about twice as wide."),
            ("How long should a meta description be?",
             f"Between {DESC_MIN} and {DESC_MAX} wide is the range Docket uses. Google may still write "
             "its own snippet when the description does not match the search."),
            ("How do I check if a page is set to noindex?",
             "Paste it into the checker above. It reads the robots and googlebot meta tags on the page "
             "and the X-Robots-Tag header the server sends, and reports a noindex in either. A header "
             "that starts with a crawler name, such as otherbot: noindex, applies to that crawler only, "
             "so read those by hand."),
            ("Does a bingbot noindex tag keep a page out of Google?",
             "No. Google reads only the robots, googlebot and googlebot-news names in a meta tag. A "
             "bingbot tag is for Bing, which documents the robots and bingbot names."),
        ],
    )


def jsonld_checker() -> Path:
    types = ", ".join(sorted(REQUIRED_TYPES))
    body = f"""
<p class="lede">Paste the address of any page. The checker reads every JSON-LD block on it, says
which line breaks the JSON if one does, and lists the properties each item needs for a rich result
that are missing.</p>
{_form("Check structured data", "yourshop.com/products/kettle/")}
<div class="wrap-tbl" id="ld-items-wrap" hidden><table class="cmp" id="ld-items">
<thead><tr><th>Block</th><th>Type</th><th>Name</th><th>Missing</th></tr></thead><tbody></tbody></table></div>
<ul class="findings" id="findings"></ul>
{how_it_works([
    "Every JSON-LD block on the page, with its type and name",
    "The line and column where broken JSON stops a parser",
    "The properties a rich result needs that are missing",
], free="No account, and nothing about the page you check is stored.",
   steps=["Paste the address of a product, recipe, event or article page.",
          "Press <strong>Check structured data</strong>.",
          "Read each block's verdict and the properties it still needs."],
   addon="Reading structured data page after page?",
   step_up=('This reads the page you paste. <a href="/download/">Docket</a> reads the structured data on '
            "every page of your site and checks that what the markup says matches what the page shows."))}
{audit_next("tools-jsonld-checker", what="one page, read once")}

<h2>What it checks</h2>
<ul>
<li><strong>Whether each block is valid JSON.</strong> One stray comma makes a search engine discard the
whole block. The checker names the line and column where the parser stopped.</li>
<li><strong>Whether it says it is schema.org.</strong> A block with no <code>@context</code> declares
types that mean nothing to a search engine.</li>
<li><strong>Required properties.</strong> For {len(REQUIRED_TYPES)} types ({types}), the properties Google
requires for a rich result, from the same table Docket uses. Items inside other items, such as an
Offer inside a Product, are checked too.</li>
</ul>

<h2>Which properties each type needs</h2>
<p>The checker reports a type as incomplete when one of these is missing or empty. The list is the one
inside Docket, taken from Google's structured data documentation.</p>
<div class="wrap-tbl"><table class="cmp"><thead><tr><th>Type</th><th>Needs</th></tr></thead><tbody>
{"".join(f"<tr><td><code>{t}</code></td><td>{', '.join(f'<code>{p}</code>' for p in props)}</td></tr>" for t, props in REQUIRED_PROPS.items())}
</tbody></table></div>
<p>An Offer is usually nested inside a Product, and a Review inside a Product or a LocalBusiness. Both
are checked where they sit, so a Product with a complete name and image can still fail on the price
of its Offer.</p>

<h2>What it does not check</h2>
<ul>
<li><strong>Microdata and RDFa.</strong> It reads JSON-LD, the format Google recommends.</li>
<li><strong>Whether the markup matches the page.</strong> A price or rating in the markup that the
visitor cannot see is against Google's guidelines. Docket compares the markup with the visible page;
one free check cannot.</li>
<li><strong>Whether Google will show a rich result.</strong> Valid, complete markup makes a page
eligible. Google decides whether to show it.</li>
</ul>
<p>Docket reads the structured data on every page it crawls, compares it with what each page shows,
and ranks what to fix with the rest of its {N_CHECKS} checks.</p>
{buy_block("tools-jsonld-checker", try_app="tools-jsonld-checker-try-free")}

<h2>What a broken block looks like</h2>
<p>Check Engine's desktop audit checked a small local test site. These are the findings it reported,
not results from the online tool above.</p>
<div class="wrap-tbl"><table class="cmp"><thead><tr><th>What was wrong</th><th>What the audit reported</th><th>How to fix it</th></tr></thead><tbody>
<tr><td>A JSON-LD block had a trailing comma.</td><td>JSON-LD that fails to parse. High severity. The parser said: <code>Expecting property name enclosed in double quotes</code>.</td><td>Remove the trailing comma so the whole block can parse.</td></tr>
<tr><td>A Product block had no image.</td><td>incomplete Product markup. Medium severity.</td><td>Add the missing image to the Product block.</td></tr>
<tr><td>A complete Article block was the control.</td><td>No finding.</td><td>No fix was needed.</td></tr>
</tbody></table></div>
<p>Use the tool above to test the JSON-LD on your own page.</p>

<h2>Related</h2>
<ul>
<li><a href="/tools/website-checker/">Free website checker: check up to 25 pages</a></li>
<li><a href="/how-to/json-ld-parser-errors/">Fix JSON-LD parser errors</a></li>
<li><a href="/tools/meta-tag-checker/">Title and meta tag checker</a></li>
<li><a href="/tools/robots-txt-tester/">Robots.txt tester</a></li>
</ul>

<script>
(function () {{
  var PAGE = {json.dumps(WORKER + "/page")};
  {RESULT_JS}
  var form = document.getElementById('checker');
  var input = document.getElementById('checker-url');
  var status = document.getElementById('checker-status');
  if (!form || !window.fetch) return;
  function say(t) {{ status.textContent = t; }}
  form.addEventListener('submit', function (e) {{
    e.preventDefault();
    var v = (input.value || '').trim();
    if (!v) {{ say('Enter a page address.'); return; }}
    checkPage(v, function (j) {{
      var ld = j.jsonld;
      var tb = document.querySelector('#ld-items tbody'); tb.innerHTML = '';
      ld.nodes.forEach(function (n) {{
        var tr = document.createElement('tr');
        [String(n.block), n.types.join(', '), n.name || '', n.missing.length ? n.missing.join(', ') : 'nothing'].forEach(function (t, i) {{
          var td = document.createElement('td'); td.textContent = t; if (i === 3) td.className = n.missing.length ? 'verdict no' : 'verdict yes'; tr.appendChild(td);
        }});
        tb.appendChild(tr);
      }});
      document.getElementById('ld-items-wrap').hidden = !ld.nodes.length;
      renderFindings(document.getElementById('findings'), ld.findings);
      say('Read ' + j.final_url + ': ' + ld.blocks + ' JSON-LD block' + (ld.blocks === 1 ? '' : 's') + ', ' + ld.nodes.length + ' item' + (ld.nodes.length === 1 ? '' : 's') + '.');
      if (window.plausible) window.plausible('Checker', {{ props: {{ tool: 'jsonld', blocks: String(ld.blocks) }} }});
    }}, say);
  }});
}})();
</script>
"""
    return render(
        cat="tools", slug="json-ld-checker",
        title="JSON-LD testing tool: test structured data on any page",
        desc=("Find broken JSON-LD and missing required properties on a page. Paste its address to see "
              "where the JSON stops parsing and what each item needs."),
        h1="JSON-LD structured data checker",
        crumb='<a href="/">Docket</a> / <a href="/tools/">Tools</a> / JSON-LD checker',
        body=body,
        published="2026-10-06",
        modified="2026-11-21",  # Added the desktop audit example and comma FAQ.
        schema_type="WebPage",
        faq=[
            ("How do I test my structured data?",
             "Paste the page address into the checker above. It reads every JSON-LD block on the page, "
             "reports invalid JSON with the line and column, and lists missing required properties."),
            ("Why is my structured data not showing in Google?",
             "Usually because the JSON is invalid, a required property is missing, or the marked-up "
             "content is not visible on the page. Valid, complete markup makes a page eligible; Google "
             "decides whether to show a rich result."),
            ("Does this check Microdata or RDFa?",
             "No. It reads JSON-LD, the format Google recommends for structured data."),
            ("Why does one comma break my whole JSON-LD block?",
             "JSON does not allow a trailing comma. One trailing comma is enough to make the whole "
             "JSON-LD block fail to parse. On the local test site, Check Engine's desktop audit "
             "reported JSON-LD that fails to parse, with the parser's message: "
             "Expecting property name enclosed in double quotes."),
        ],
    )


#: The worker's copy of words.display_width's wide ranges, read from its source so the preview,
#: the meta tag checker and the app can never measure the same title differently.
_PAGE_JS = Path(__file__).resolve().parents[2] / "workers" / "ai-crawler-check" / "src" / "page.js"


def _wide_ranges_js() -> str:
    m = re.search(r"const WIDE = (\[\[.*?\]\])", _PAGE_JS.read_text(), re.S)
    if not m:
        raise SystemExit(f"{_PAGE_JS}: no WIDE table; the preview would measure differently from the checker")
    return " ".join(m.group(1).split())


def titles_data() -> dict:
    """The newest homepage title survey (scripts/collect_titles.py)."""
    newest = sorted((Path(__file__).resolve().parents[2] / "data").glob("titles-*.json"))[-1]
    return json.loads(newest.read_text())


def _day(iso: str) -> str:
    import datetime
    d = datetime.date.fromisoformat(iso)
    return f"{d.day} {d:%B %Y}"


def serp_preview() -> Path:
    t = titles_data()
    m = t["summary"]
    lim = t["limits"]
    tmin, tmax, dmin, dmax = lim["title_min"], lim["title_max"], lim["desc_min"], lim["desc_max"]
    when = _day(t["measured"])
    with_title = m["read"] - m["no_title"]
    with_desc = m["read"] - m["no_desc"]
    silent = m["attempted"] - m["read"] - m["refused"]
    n403 = sum(1 for r in t["records"] if not r.get("read") and not r.get("refused") and r["status"] == 403)
    title_cut_pct = round(100 * m["title_over"] / with_title)
    desc_cut_pct = round(100 * m["desc_over"] / with_desc)
    body = rf"""
<p class="lede">Type a title and a meta description to see them as a search result shows them. A result
cuts a title off at about {TITLE_PX} pixels, roughly {tmax} Latin characters, and this preview cuts it
where Docket does, so you can move the important words to the front before anything goes live.</p>

<form class="checker-form serp-form" id="serp" method="post" autocomplete="off" novalidate onsubmit="return false">
  <label for="serp-title">Title</label>
  <input id="serp-title" type="text" maxlength="300" spellcheck="true"
         value="Emergency plumber in Grand Rapids, open 24 hours a day | Your Business Name">
  <p class="serp-count" id="serp-title-count" aria-live="polite"></p>
  <label for="serp-desc">Meta description</label>
  <textarea id="serp-desc" rows="3" maxlength="700" spellcheck="true">Burst pipe or no hot water? A licensed plumber at your door within the hour, day or night. Upfront prices, and every repair guaranteed for a year.</textarea>
  <p class="serp-count" id="serp-desc-count" aria-live="polite"></p>
  <label for="serp-url">Page address (optional)</label>
  <input id="serp-url" type="text" inputmode="url" placeholder="yourbusiness.com/emergency-plumber/" spellcheck="false">
</form>

<div class="serp-box" id="serp-box">
  <div class="serp-site"><span id="serp-host">yourbusiness.com</span> <span class="serp-path" id="serp-path"></span></div>
  <div class="serp-title" id="serp-title-out"></div>
  <div class="serp-desc" id="serp-desc-out"></div>
</div>
<div class="serp-copy">
  <button class="btn-ghost" type="button" id="serp-copy">Copy the HTML tags</button>
  <span class="serp-count" id="serp-copied" aria-live="polite"></span>
</div>
{how_it_works([
    "The title and description laid out as a search result, with the cut-off point marked in red",
    f"Each one's width in Docket's units, against {tmin} to {tmax} for a title and {dmin} to {dmax} for a description",
    "The two HTML tags, ready to paste into the page's head",
], steps=["Type or paste a title.", "Type or paste a meta description, and the page address if you like.",
          "Watch the preview. Anything past the red mark will not be shown, so move what matters in front of it."],
   free="Nothing to install, and nothing you type leaves your browser.",
   step_up=('These are words you typed. To see the titles a site really serves, <a href="/download/">Docket</a> '
            "reads every page and reports the missing, repeated and cut-off ones."))}

<h2>Will Google cut off my title?</h2>
<p>If it is wider than about {TITLE_PX} pixels, yes. Docket turns that into a width of {tmax}, counting an
East Asian character as two because it renders about twice as wide as a Latin one. Under {tmin} wide, a
result has little to show. Google can also replace a title it thinks does not describe the page, so a
title that fits is necessary, not sufficient.</p>

<h2>How often well-known sites go over</h2>
<p>On {when}, Docket read the homepages of the {m["attempted"]} well-known sites in its measurement
sample with its own fetcher and width rule. {m["read"]} answered with a page. {silent} did not return one
to a plain request ({n403} of them answered 403, access denied) and {m["refused"]} showed a bot check;
those are left out.</p>
<div class="wrap-tbl"><table class="cmp">
<thead><tr><th></th><th>Title</th><th>Meta description</th></tr></thead>
<tbody>
<tr><td>Inside Docket's range</td><td>{m["title_in_range"]} of {with_title}</td><td>{m["desc_in_range"]} of {with_desc}</td></tr>
<tr><td>Wider, so a result cuts it</td><td>{m["title_over"]} ({title_cut_pct}%)</td><td>{m["desc_over"]} ({desc_cut_pct}%)</td></tr>
<tr><td>Shorter than the range</td><td>{m["title_under"]}</td><td>{m["desc_under"]}</td></tr>
<tr><td>None at all</td><td>{m["no_title"]}</td><td>{m["no_desc"]}</td></tr>
<tr><td>Median width</td><td>{m["title_median"]:g}</td><td>{m["desc_median"]:g}</td></tr>
</tbody></table></div>
<p class="table-note">Homepages only, measured {when}. The sites are not named: the figures are the
point, not who they belong to.</p>
<p>A short title can be right for a name people already type into a search box. It is a poor choice
for a page that has to be found by what it does. A long one loses its end first, so a brand name
added after the words that matter is the cheapest thing to lose.</p>

<h2>How long should a meta description be?</h2>
<p>Docket uses {dmin} to {dmax} wide. Google sets no fixed limit and often writes its own snippet from
the page when the description does not match what someone searched for. Put the reason to click in
the first sentence, so it survives a cut.</p>

<h2>A preview checks words; an audit checks the site</h2>
<p>This shows one title you typed. It cannot tell you that a dozen pages share the same title, that a
template left a page with none, or that the live title differs from the one you meant to publish.
Docket reads every page of a site and reports each of those, with the rest of its {N_CHECKS} checks,
ranked by what to fix first. To check a page that is already live, use the
<a href="/tools/meta-tag-checker/">title and meta tag checker</a>.</p>
{buy_block("tools-serp-preview", try_app="tools-serp-preview-try-free")}

<h2>Related</h2>
<ul>
<li><a href="/tools/website-checker/">Free website checker: check up to 25 pages</a></li>
<li><a href="/how-to/write-title-tags-that-fit/">Write title tags that fit</a></li>
<li><a href="/how-to/write-meta-descriptions/">Write meta descriptions for every page</a></li>
<li><a href="/how-to/fix-duplicate-title-tags/">Fix duplicate title tags</a></li>
<li><a href="/tools/meta-tag-checker/">Title and meta tag checker</a></li>
</ul>

<script>
(function () {{
  var WIDE = {_wide_ranges_js()};
  var TMAX = {tmax}, TMIN = {tmin}, DMAX = {dmax}, DMIN = {dmin};
  function cw(ch) {{ var c = ch.codePointAt(0); for (var i = 0; i < WIDE.length; i++) if (c >= WIDE[i][0] && c <= WIDE[i][1]) return 2; return 1; }}
  function width(s) {{ var n = 0; for (var ch of s) n += cw(ch); return n; }}
  function cut(s, max) {{
    if (width(s) <= max) return {{ shown: s, rest: '' }};
    var n = 0, i = 0, chars = Array.from(s);
    for (; i < chars.length; i++) {{ if (n + cw(chars[i]) > max - 1) break; n += cw(chars[i]); }}
    var shown = chars.slice(0, i).join('');
    var sp = shown.lastIndexOf(' ');
    if (sp > shown.length * 0.6) shown = shown.slice(0, sp);
    return {{ shown: shown.replace(/[\s,|:;\-]+$/, ''), rest: chars.slice(shown.length).join('') }};
  }}
  function verdict(w, lo, hi, what) {{
    if (!w) return {{ t: 'No ' + what + ' yet.', over: false }};
    if (w > hi) return {{ t: w + ' wide. Too long: a result cuts it after about ' + hi + '.', over: true }};
    if (w < lo) return {{ t: w + ' wide. Short: under ' + lo + ' leaves a result little to show.', over: false }};
    return {{ t: w + ' wide. Fits {SHORT}\'s range of ' + lo + ' to ' + hi + '.', over: false }};
  }}
  function el(id) {{ return document.getElementById(id); }}
  function put(box, s, max) {{
    box.textContent = '';
    var c = cut(s, max);
    box.appendChild(document.createTextNode(c.shown));
    if (c.rest) {{ var m = document.createElement('span'); m.className = 'serp-cut'; m.textContent = ' …'; m.title = 'Cut here'; box.appendChild(m); }}
  }}
  var sent = false;
  function update() {{
    var t = el('serp-title').value.replace(/\s+/g, ' ').trim();
    var d = el('serp-desc').value.replace(/\s+/g, ' ').trim();
    var u = el('serp-url').value.trim().replace(/^https?:\/\//i, '');
    var host = u.split('/')[0] || 'yourbusiness.com';
    var path = u.split('/').slice(1).filter(Boolean);
    el('serp-host').textContent = host;
    el('serp-path').textContent = path.length ? '› ' + path.join(' › ') : '';
    put(el('serp-title-out'), t || 'Your title appears here', TMAX);
    put(el('serp-desc-out'), d || 'Your description appears here.', DMAX);
    var vt = verdict(width(t), TMIN, TMAX, 'title'), vd = verdict(width(d), DMIN, DMAX, 'description');
    el('serp-title-count').textContent = vt.t; el('serp-title-count').className = 'serp-count' + (vt.over ? ' over' : '');
    el('serp-desc-count').textContent = vd.t; el('serp-desc-count').className = 'serp-count' + (vd.over ? ' over' : '');
  }}
  function esc(s) {{ return s.replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/"/g, '&quot;'); }}
  ['serp-title', 'serp-desc', 'serp-url'].forEach(function (id) {{
    el(id).addEventListener('input', function () {{
      update();
      if (!sent && window.plausible) {{ sent = true; window.plausible('Checker', {{ props: {{ tool: 'serp' }} }}); }}
    }});
  }});
  el('serp-copy').addEventListener('click', function () {{
    var t = el('serp-title').value.replace(/\s+/g, ' ').trim(), d = el('serp-desc').value.replace(/\s+/g, ' ').trim();
    var tags = '<title>' + esc(t) + '</title>\n<meta name="description" content="' + esc(d) + '">';
    var done = function () {{ el('serp-copied').textContent = 'Copied.'; }};
    if (navigator.clipboard) navigator.clipboard.writeText(tags).then(done, function () {{ el('serp-copied').textContent = tags; }});
    else el('serp-copied').textContent = tags;
  }});
  update();
}})();
</script>
"""
    return render(
        cat="tools", slug="serp-preview",
        title="SERP preview tool: will Google cut off your title?",
        desc=(f"Free search result preview: type a title and meta description and see where a result cuts "
              f"them, measured against {tmax} and {dmax} wide. No sign-up."),
        h1="Search result preview: see where your title gets cut off",
        crumb='<a href="/">Docket</a> / <a href="/tools/">Tools</a> / Search result preview',
        body=body,
        published=t["measured"],
        schema_type="WebPage",
        faq=[
            ("Will Google cut off my title?",
             f"Yes, if it is wider than about {TITLE_PX} pixels, roughly {tmax} Latin characters. On {when} "
             f"{m['title_over']} of {with_title} well-known homepages Docket measured had titles that wide."),
            ("How long should a meta description be?",
             f"Docket uses {dmin} to {dmax} wide. Google sets no fixed limit and may write its own snippet "
             "when the description does not match the search."),
            ("Does the preview send what I type anywhere?",
             "No. The preview runs in your browser and nothing you type is sent to Docket or anyone else."),
        ],
    )


#: The page score: 100, less this much for each finding of that level. Stated on the page.
PROBLEM_COST, WARNING_COST = 12, 5
#: Crawlers the checker asks robots.txt about: the two search engines, then the AI search
#: crawlers that decide whether an assistant can find and quote a page (collect_index.py's
#: CITATION_BOTS). Training crawlers are left out: blocking them is a choice, not a fault.
SEO_SEARCH_AGENTS = ["Googlebot", "Bingbot"]
SEO_CITE_AGENTS = ["OAI-SearchBot", "Claude-SearchBot", "PerplexityBot"]
#: Areas in the order the result lists them, the order they fail in: a page that cannot be
#: crawled gains nothing from a better title.
SEO_AREAS = ["Crawling and indexing", "Security", "Search listing", "Page basics", "AI search",
             "Structured data", "Sharing"]


def field_audits() -> dict:
    return json.loads((Path(__file__).resolve().parents[2] / "data" / "field-audits.json").read_text())


def seo_checker() -> Path:
    fa = field_audits()
    fa_when = _day(fa["date"])
    fa_n = fa["sites"]
    fa_pages = fa["median"]["pages"]
    fa_problems = fa["median"]["problems"]
    fa_least = min(a["problems"] for a in fa["audits"])
    fa_most = max(a["problems"] for a in fa["audits"])
    area_rows = "".join(f"<tr><td>{a}</td><td>{w}</td></tr>" for a, w in [
        ("Crawling and indexing", "Whether the page answers, whether robots.txt lets Googlebot and Bingbot "
         "crawl it, any noindex in the page or its headers, the canonical, and the redirects on the way"),
        ("Security", "Whether the page is served over HTTPS"),
        ("Search listing", f"The title and meta description, measured against {TITLE_MIN} to {TITLE_MAX} and "
         f"{DESC_MIN} to {DESC_MAX} wide, and duplicate tags"),
        ("Page basics", "One main heading, a declared language, and a viewport tag for phones"),
        ("AI search", f"Whether robots.txt lets the {len(SEO_CITE_AGENTS)} AI search crawlers read the page, "
         "the ones behind ChatGPT search, Claude and Perplexity"),
        ("Structured data", "Whether each JSON-LD block is valid and has what a rich result needs"),
        ("Sharing", "The Open Graph and X card tags that decide what a shared link shows"),
    ])
    body = rf"""
<p class="lede">This free checker is made by Check Engine SEO, the site audit app for Mac and Windows. Paste the address of any page for a free SEO audit of that page: a score, the problems
in each area, and the first thing to fix with the change to make. It reads the page the way a search engine does and checks its
robots.txt for Googlebot and the AI search crawlers. It takes a few seconds.</p>
{_form("Check this page", "yourbusiness.com/services/")}

<div class="seo-result" id="seo-result" hidden>
  <div class="seo-score-row">
    <p class="seo-score"><span class="seo-score-n" id="seo-score"></span><span class="seo-score-of">/ 100</span></p>
    <p class="seo-score-what" id="seo-counts"></p>
  </div>
  <div class="seo-top" id="seo-top" hidden>
    <p class="seo-top-h">Fix this first</p>
    <p class="seo-top-label" id="seo-top-label"></p>
    <p class="seo-top-detail" id="seo-top-detail"></p>
  </div>
  <div class="wrap-tbl"><table class="cmp" id="seo-areas"><thead><tr><th>Area</th><th>Problems</th><th>Worth fixing</th></tr></thead><tbody></tbody></table></div>
  <details class="seo-all"><summary id="seo-all-sum">Every finding on this page</summary><ul class="findings" id="findings"></ul></details>
  <p class="table-note">The score is 100, less {PROBLEM_COST} for each problem and {WARNING_COST} for each
  thing worth fixing, on this one page. Docket's app scores a whole site across {N_LANES} areas, so its
  number will differ.</p>
</div>
{how_it_works([
    "A score out of 100 for the page, and how many problems it has",
    "Problems counted by area, from crawling and indexing to sharing",
    "The worst one in full, with what it means and the change that fixes it",
], free="Nothing to install, and nothing about the page is stored.",
   steps=["Paste a page that matters: your homepage, a service page or a product page.",
          "Press <strong>Check this page</strong>.",
          "Fix the item at the top first, then check again to watch the score move."],
   addon="Want this check on every page you open?",
   step_up=('Want to check more pages here? The <a href="/tools/website-checker/">free website checker</a> '
            f'reads up to 25 pages. <a href="/download/">Docket</a> crawls every page and runs {N_CHECKS} '
            "checks, including the ones that only show up between pages, like two pages with one title or a "
            "page nothing links to."))}
{audit_next("tools-seo-checker", what="one page, read once", own=True)}

<h2>How do I audit my website for free?</h2>
<p>Start with the pages that earn you money: the homepage, then each service or product page. Paste
each one above. Fix what comes first on each, because the result is in the order things fail: a page
search engines cannot crawl gains nothing from a better title. Then check the whole site, because
most sites have problems no single page shows. Docket's free download crawls every page and shows
your site's score and its top problem in full.</p>

<h2>What this checker looks at</h2>
<div class="wrap-tbl"><table class="cmp"><thead><tr><th>Area</th><th>What it checks on the page</th></tr></thead>
<tbody>{area_rows}</tbody></table></div>
<p>The rules are Docket's own, ported from its engine and tested against it, so this page and the app
give the same answer about the same page.</p>

<h2>How many problems does a real site have?</h2>
<p>More than one page can show. On {fa_when}, Docket audited {fa_n} small-business sites with its app
at the default settings. The median site had {fa_pages:g} pages and {fa_problems:g} problems; the
cleanest had {fa_least} and the worst {fa_most}. Many of them exist only between pages: two pages
with one title, a page that nothing links to, a section reached through a chain of redirects. A
one-page check cannot see those, and that is what the app is for.</p>
{buy_block("tools-seo-checker", try_app="tools-seo-checker-try-free")}

<h2>Related</h2>
<ul>
<li><a href="/tools/website-checker/">Free website checker: check up to 25 pages</a></li>
<li><a href="/learn/seo-audit/">What is an SEO audit?</a></li>
<li><a href="/best/free-seo-audit-tools/">Free SEO audit tools, compared</a></li>
<li><a href="/tools/meta-tag-checker/">Title and meta tag checker</a></li>
<li><a href="/tools/robots-txt-tester/">Robots.txt tester</a></li>
<li><a href="/tools/serp-preview/">Search result preview</a></li>
</ul>

<script>
(function () {{
  var PAGE = {json.dumps(WORKER + "/page")}, CHECK = {json.dumps(WORKER + "/check")};
  var SEARCH = {json.dumps(SEO_SEARCH_AGENTS)}, CITE = {json.dumps(SEO_CITE_AGENTS)};
  var AREAS = {json.dumps(SEO_AREAS)}, PCOST = {PROBLEM_COST}, WCOST = {WARNING_COST};
  {RESULT_JS}
  var form = document.getElementById('checker'), input = document.getElementById('checker-url');
  var status = document.getElementById('checker-status');
  if (!form || !window.fetch) return;
  function say(t) {{ status.textContent = t; }}
  function el(id) {{ return document.getElementById(id); }}
  function get(url) {{
    return fetch(url).then(function (r) {{ return r.json().then(function (j) {{ return {{ ok: r.ok, j: j }}; }}); }})
      .catch(function () {{ return {{ ok: false, j: {{ error: 'The checker could not be reached. Try again in a minute.' }} }}; }});
  }}
  function areaOf(label) {{
    if (/og:|twitter/i.test(label)) return 'Sharing';
    if (/title|description/i.test(label)) return 'Search listing';
    if (/index|canonical|nofollow/i.test(label)) return 'Crawling and indexing';
    return 'Page basics';
  }}
  function robotsItems(j, items) {{
    if (!j || j.error) {{ items.push({{ area: 'Crawling and indexing', level: 'note', label: 'robots.txt was not checked', detail: (j && j.error) || '' }}); return; }}
    if (j.state === 'unavailable' && (j.status === 401 || j.status === 403)) {{
      items.push({{ area: 'Crawling and indexing', level: 'note', label: 'The site refused this checker its robots.txt', detail: 'HTTP ' + j.status + '. Crawler access is unknown, so it is not scored.' }}); return; }}
    if (j.state === 'unreachable') {{
      items.push({{ area: 'Crawling and indexing', level: 'problem', label: 'robots.txt could not be read', detail: j.robots_url + (j.status ? ' answered HTTP ' + j.status : ' did not answer') + '. Crawlers stay out until it can be read. Make it return 200, or 404 if you have no rules.' }}); return; }}
    if (j.state === 'blocked') return;
    var by = {{}}; (j.results || []).forEach(function (r) {{ by[r.agent] = r; }});
    SEARCH.forEach(function (a) {{
      var r = by[a]; if (!r) return;
      if (!r.allowed) items.push({{ area: 'Crawling and indexing', level: 'problem', label: a + ' may not crawl this page', detail: 'robots.txt blocks it' + (r.rule ? ' with "' + r.rule + '"' : '') + '. Remove or narrow that line if the page should appear in search.' }});
      else items.push({{ area: 'Crawling and indexing', level: 'ok', label: a + ' may crawl this page', detail: '' }});
    }});
    var shut = CITE.filter(function (a) {{ return by[a] && !by[a].allowed; }});
    if (shut.length) items.push({{ area: 'AI search', level: 'warning', label: shut.length + ' of ' + CITE.length + ' AI search crawlers are blocked', detail: shut.join(', ') + '. These decide whether ChatGPT search, Claude and Perplexity can find and quote the page. Allow them in robots.txt unless you mean to stay out of AI answers.' }});
    else items.push({{ area: 'AI search', level: 'ok', label: 'AI search crawlers may read this page', detail: CITE.join(', ') }});
  }}
  form.addEventListener('submit', function (e) {{
    e.preventDefault();
    var v = (input.value || '').trim();
    if (!v) {{ say('Enter a page address.'); return; }}
    var path = '/';
    try {{ var u = new URL(/^[a-z]+:\/\//i.test(v) ? v : 'https://' + v); path = (u.pathname || '/') + (u.search || ''); }} catch (err) {{}}
    say('Reading the page and its robots.txt…');
    el('seo-result').hidden = true;
    Promise.all([get(PAGE + '?url=' + encodeURIComponent(v)),
                 get(CHECK + '?url=' + encodeURIComponent(v) + '&path=' + encodeURIComponent(path) + '&agents=' + encodeURIComponent(SEARCH.concat(CITE).join(',')))])
      .then(function (res) {{
        var pg = res[0].j, rb = res[1].j;
        if (!res[0].ok || pg.error) {{ say(pg.error || 'That address could not be checked.'); return; }}
        var items = [];
        if (pg.status && pg.status !== 200) items.push({{ area: 'Crawling and indexing', level: 'problem', label: 'The page answered HTTP ' + pg.status, detail: 'Search engines index pages that answer 200. Fix the address or the server.' }});
        if (/^http:/i.test(pg.final_url || '')) items.push({{ area: 'Security', level: 'problem', label: 'The page is not served over HTTPS', detail: 'Browsers mark it not secure. Serve it over HTTPS and redirect the http:// address to it.' }});
        else items.push({{ area: 'Security', level: 'ok', label: 'Served over HTTPS', detail: '' }});
        var hops = (pg.redirects || []).length;
        if (hops > 1) items.push({{ area: 'Crawling and indexing', level: 'warning', label: hops + ' redirects before the page', detail: 'Each hop costs time and crawl budget. Link straight to ' + pg.final_url + '.' }});
        robotsItems(res[1].ok ? rb : (rb || {{}}), items);
        (pg.meta.findings || []).forEach(function (f) {{ items.push({{ area: areaOf(f.label), level: f.level, label: f.label, detail: f.detail }}); }});
        (pg.jsonld.findings || []).forEach(function (f) {{ items.push({{ area: 'Structured data', level: f.level, label: f.label, detail: f.detail }}); }});
        var np = items.filter(function (f) {{ return f.level === 'problem'; }}).length;
        var nw = items.filter(function (f) {{ return f.level === 'warning'; }}).length;
        el('seo-score').textContent = Math.max(0, 100 - PCOST * np - WCOST * nw);
        el('seo-counts').textContent = (np ? np + ' problem' + (np === 1 ? '' : 's') : 'No problems') + ' and ' + (nw ? nw + ' thing' + (nw === 1 ? '' : 's') + ' worth fixing' : 'nothing else worth fixing') + ' on ' + pg.final_url;
        var rank = {{ problem: 0, warning: 1 }};
        var top = items.filter(function (f) {{ return f.level in rank; }}).sort(function (a, b) {{ return rank[a.level] - rank[b.level] || AREAS.indexOf(a.area) - AREAS.indexOf(b.area); }})[0];
        el('seo-top').hidden = !top;
        if (top) {{ el('seo-top-label').textContent = top.label + ' (' + top.area + ')'; el('seo-top-detail').textContent = top.detail; }}
        var tb = document.querySelector('#seo-areas tbody'); tb.innerHTML = '';
        AREAS.forEach(function (a) {{
          var mine = items.filter(function (f) {{ return f.area === a; }}); if (!mine.length) return;
          var tr = document.createElement('tr');
          [a, mine.filter(function (f) {{ return f.level === 'problem'; }}).length, mine.filter(function (f) {{ return f.level === 'warning'; }}).length].forEach(function (t) {{ var td = document.createElement('td'); td.textContent = t; tr.appendChild(td); }});
          tb.appendChild(tr);
        }});
        renderFindings(el('findings'), items);
        el('seo-all-sum').textContent = 'Every finding on this page (' + items.length + ')';
        var own = el('checker-own');
        if (own) own.textContent = ((np + nw) ? 'This page has ' + np + ' problem' + (np === 1 ? '' : 's') + ' and ' + nw + ' thing' + (nw === 1 ? '' : 's') + ' worth fixing.' : 'This page came back clean.') + ' A whole site has more between its pages: the median of the {fa_n} small-business sites audited had {fa_problems:g} problems across {fa_pages:g} pages.';
        el('seo-result').hidden = false;
        var next = el('checker-next'); if (next) next.hidden = false;
        say('Read ' + pg.final_url + (hops ? ' after ' + hops + ' redirect' + (hops === 1 ? '' : 's') : '') + '.');
        if (window.plausible) window.plausible('Checker', {{ props: {{ tool: 'seo', issues: String(np + nw) }} }});
      }});
  }});
}})();
</script>
"""
    return render(
        cat="tools", slug="seo-checker",
        title="Free SEO checker: score any page and see what to fix",
        desc=("Free SEO checker: paste a page for a score out of 100, its problems by area and the first "
              "fix to make. Checks robots.txt for Google and AI crawlers. No sign-up."),
        h1="Free SEO checker",
        crumb='<a href="/">Docket</a> / <a href="/tools/">Tools</a> / SEO checker',
        body=body,
        published="2026-11-06",
        schema_type="WebPage",
        faq=[
            ("Is this SEO checker free?",
             "Yes. There is no sign-up and nothing to install. It checks one page at a time, as often as you like."),
            ("How is the score worked out?",
             f"It starts at 100 and loses {PROBLEM_COST} for each problem and {WARNING_COST} for each thing worth "
             "fixing on the page. The rule is the same for every page, so a fix always moves it."),
            ("Can it check my whole website?",
             "This tool checks one page. The free website checker reads up to 25 pages. "
             f"Docket's app crawls the whole site with {N_CHECKS} checks, and its free "
             "download shows the site's score and the top problem in full."),
        ],
    )


#: Shared by the redirect checker and the header checker: one request to the worker's /trace,
#: which walks the chain hop by hop and returns the final response's headers with Docket's verdicts.
TRACE_JS = r"""
  function traceTable(tb, j) {
    tb.innerHTML = '';
    var rows = (j.hops || []).map(function (h, i) { return [String(i + 1), h.url, String(h.status), h.location || ''] });
    if (j.final) rows.push([String(rows.length + 1), j.final.url, String(j.final.status), 'the page']);
    rows.forEach(function (r) {
      var tr = document.createElement('tr');
      r.forEach(function (t, i) { var td = document.createElement('td'); td.textContent = t; if (i === 1 || i === 3) td.className = 'trace-url'; tr.appendChild(td); });
      tb.appendChild(tr);
    });
  }
  function runTrace(v, done, say) {
    say('Following the address…');
    fetch(TRACE + '?url=' + encodeURIComponent(v))
      .then(function (r) { return r.json().then(function (j) { return { ok: r.ok, j: j }; }); })
      .then(function (res) {
        var j = res.j;
        if (!res.ok || (j.error && !j.hops)) { say(j.error || 'That address could not be checked.'); return; }
        done(j);
        var next = document.getElementById('checker-next'); if (next) next.hidden = false;
      })
      .catch(function () { say('The checker could not be reached. Try again in a minute.'); });
  }
"""


def redirect_data() -> dict:
    newest = sorted((Path(__file__).resolve().parents[2] / "data").glob("redirects-*.json"))[-1]
    return json.loads(newest.read_text())


def redirect_checker() -> Path:
    d = redirect_data()
    m = d["summary"]
    when = _day(d["measured"])
    read = m["read"]
    hop_rows = "".join(f"<tr><td>{k}</td><td>{v}</td></tr>" for k, v in m["hops"].items())
    chain_pct = round(100 * m["two_or_more"] / read)
    from urllib.parse import urlparse
    chains = [r for r in d["records"] if r.get("read") and r["hops"] >= 2]
    to_www = sum(1 for r in chains if (urlparse(r["final"]).hostname or "").startswith("www.")
                 and not r["host"].startswith("www."))
    body = rf"""
<p class="lede">Paste an address to see every hop it takes before a page answers: each address, its
HTTP status code and where it points next. Start with the oldest form people still type, such as
<code>http://</code> without <code>www</code>, because that is where chains and loops hide.</p>
{_form("Trace redirects", "http://yourbusiness.com/old-page/")}
<div class="wrap-tbl" id="trace-wrap" hidden><table class="cmp" id="trace">
<thead><tr><th>Hop</th><th>Address</th><th>Status</th><th>Goes to</th></tr></thead><tbody></tbody></table></div>
<ul class="findings" id="findings"></ul>
{how_it_works([
    "Every hop in order, with its status code: 301 and 308 for a permanent move, 302 and 307 for a temporary one",
    "The address the chain ends on, and whether that answers with a page or an error",
    "Loops, chains of two or more, and an http:// address that never reaches HTTPS",
], free="Nothing to install, and nothing about the addresses you trace is stored.",
   steps=["Paste an old link, a short link or the bare domain with http:// in front.",
          "Press <strong>Trace redirects</strong>.",
          "Look for the hop that should not be there, then point the first address straight at the last."],
   step_up=(f'One address at a time. <a href="/download/">Docket</a> follows every link on your site and '
            "lists each one that redirects, so internal links can point at the final address."))}
{audit_next("tools-redirect-checker", what="one address, followed once")}

<h2>How do I check a redirect chain?</h2>
<p>Paste the address into the checker above. It requests the address without following anything
automatically, reads the status code and the <code>Location</code> header, and repeats until an
address answers with something other than a redirect. You can do the same from a terminal:</p>
<pre><code>curl -sIL http://yourbusiness.com/ | grep -iE '^(HTTP|location)'</code></pre>
<p>Each <code>HTTP</code> line is one hop. More than one before the final <code>200</code> is a chain.</p>

<h2>Why does my site have too many redirects?</h2>
<p>"Too many redirects" in a browser means a loop: the chain comes back to an address it already
visited, so it never ends. The checker names the address that repeats. The usual causes:</p>
<ul>
<li><strong>A CDN and the server disagree about HTTPS.</strong> The CDN reaches the server over
http, the server redirects to https, and the CDN asks over http again.</li>
<li><strong>Two rules disagree about www.</strong> One sends visitors to <code>www</code>, another
sends them back to the bare domain.</li>
<li><strong>The site's own address setting conflicts with the server.</strong> A content
management system set to an http address, behind a server that forces https.</li>
</ul>
<p>Fix the rule at the hop that repeats, then trace again until the chain ends on a page.</p>

<h2>How many hops do well-known sites take?</h2>
<p>On {when}, Docket walked from <code>http://</code> to the homepage of each of the {m["attempted"]}
well-known sites in its measurement sample. {read} ended on a page; {m["status_403"]} answered 403 and
{m["refused"]} showed a bot check, and those are left out.</p>
<div class="wrap-tbl"><table class="cmp"><thead><tr><th>Redirects before the page</th><th>Sites</th></tr></thead>
<tbody>{hop_rows}</tbody></table></div>
<p class="table-note">From the address with http:// in front, measured {when}. No site is named.</p>
<p>{m["two_or_more"]} of {read} ({chain_pct}%) took two or more hops, which Docket reports as a chain.
{to_www} of those {m["two_or_more"]} ended on a <code>www</code> address the typed domain did not have:
one rule adds https, another adds www, and each makes sense alone. Sending <code>http://</code> straight
to the final address removes a hop for everyone who types the short form.</p>

<h2>301 or 302?</h2>
<p>A 301 or 308 says the page has moved for good, and search engines move to the new address. A 302 or
307 says the move is temporary, so the old address may stay in results. Use a temporary code only
when the old address is coming back.</p>
{buy_block("tools-redirect-checker", try_app="tools-redirect-checker-try-free")}

<h2>Related</h2>
<ul>
<li><a href="/tools/website-checker/">Free website checker: check up to 25 pages</a></li>
<li><a href="/how-to/fix-redirect-problems/">Fix redirect problems</a></li>
<li><a href="/how-to/redirect-http-to-https/">Redirect http to https</a></li>
<li><a href="/tools/http-header-checker/">HTTP header checker</a></li>
<li><a href="/tools/seo-checker/">Free SEO checker</a></li>
</ul>

<script>
(function () {{
  var TRACE = {json.dumps(WORKER + "/trace")};
  {RESULT_JS}
  {TRACE_JS}
  var form = document.getElementById('checker'), input = document.getElementById('checker-url');
  var status = document.getElementById('checker-status');
  if (!form || !window.fetch) return;
  function say(t) {{ status.textContent = t; }}
  form.addEventListener('submit', function (e) {{
    e.preventDefault();
    var v = (input.value || '').trim();
    if (!v) {{ say('Enter an address.'); return; }}
    runTrace(v, function (j) {{
      traceTable(document.querySelector('#trace tbody'), j);
      document.getElementById('trace-wrap').hidden = false;
      renderFindings(document.getElementById('findings'), j.redirects || []);
      var n = (j.hops || []).length;
      say(n + ' redirect' + (n === 1 ? '' : 's') + (j.final ? ', ending on ' + j.final.url + ' (HTTP ' + j.final.status + ').' : '.'));
      if (window.plausible) window.plausible('Checker', {{ props: {{ tool: 'redirect', hops: String(n) }} }});
    }}, say);
  }});
}})();
</script>
"""
    return render(
        cat="tools", slug="redirect-checker",
        title="Redirect checker: trace every hop and status code",
        desc=("Free redirect chain checker: paste an address to see every hop, its 301, 302 or other status "
              "code and where it ends. Finds loops and long chains. No sign-up."),
        h1="Redirect chain checker",
        crumb='<a href="/">Docket</a> / <a href="/tools/">Tools</a> / Redirect checker',
        body=body,
        published=d["measured"],
        schema_type="WebPage",
        faq=[
            ("How do I check a redirect chain?",
             "Paste the address into the checker. It follows each redirect itself and lists every hop with its "
             "status code and destination, up to the page the chain ends on."),
            ("Why does my site say too many redirects?",
             "The redirects form a loop. A CDN and the server disagreeing about HTTPS, or two rules disagreeing "
             "about www, are the usual causes. The checker names the address that repeats."),
            ("Is a 302 redirect bad for SEO?",
             "Not in itself. It says the move is temporary, so search engines may keep showing the old address. "
             "For a permanent move, use a 301 or 308."),
        ],
    )


def header_checker() -> Path:
    d = redirect_data()
    m = d["summary"]
    when = _day(d["measured"])
    https = m["https"]
    body = rf"""
<p class="lede">Paste an address to see the HTTP headers the page sends: the status code, the headers
that tell search engines what to do with it, and the security headers browsers act on. Each one Docket
checks gets a verdict, and redirects on the way are followed and listed.</p>
{_form("Show headers", "yourbusiness.com")}
<p class="checker-sitemaps" id="hdr-final" hidden></p>
<div class="wrap-tbl" id="hdr-wrap" hidden><table class="cmp" id="hdr">
<thead><tr><th>Header</th><th>Value</th></tr></thead><tbody></tbody></table></div>
<ul class="findings" id="findings"></ul>
{how_it_works([
    "The final status code and the address that sent it, after any redirects",
    "The headers that matter for search and security, each with its value",
    "Docket's verdict on HSTS, X-Content-Type-Options, Referrer-Policy and any noindex in X-Robots-Tag",
], free="Nothing to install, and the headers are read once, not kept.",
   steps=["Type a domain or paste the full address of one page.", "Press <strong>Show headers</strong>.",
          "Read the verdicts first, then the raw values underneath."],
   step_up=(f'This reads the headers of one response. <a href="/download/">Docket</a> reads them for your '
            f"whole site along with {N_CHECKS} checks on what each page contains."))}
{audit_next("tools-http-header-checker", what="one response, read once")}

<h2>How do I check my HTTP headers?</h2>
<p>Paste the address above. To see them yourself, there are two ways:</p>
<ul>
<li><strong>In the browser.</strong> Open the developer tools, choose the Network tab, reload the
page, click the first request and read Response Headers.</li>
<li><strong>In a terminal.</strong> <code>curl -sI https://yourbusiness.com/</code> prints the status
line and every header. Add <code>-L</code> to follow redirects.</li>
</ul>

<h2>Which headers matter</h2>
<div class="wrap-tbl"><table class="cmp"><thead><tr><th>Header</th><th>What it does</th></tr></thead><tbody>
<tr><td><code>X-Robots-Tag</code></td><td>Search engine instructions for files that have no HTML, such as PDFs. A
<code>noindex</code> here keeps the page out of search however the page itself is tagged.</td></tr>
<tr><td><code>Link</code></td><td>Can carry a canonical address for a file, the same way a canonical tag does in a page.</td></tr>
<tr><td><code>Cache-Control</code></td><td>How long browsers and CDNs may reuse the response before asking again.</td></tr>
<tr><td><code>Strict-Transport-Security</code></td><td>Tells browsers to use HTTPS for the site from now on.</td></tr>
<tr><td><code>X-Content-Type-Options</code></td><td><code>nosniff</code> stops a browser guessing a file's type from its contents.</td></tr>
<tr><td><code>Referrer-Policy</code></td><td>How much of the page's address is passed on when a visitor follows a link away.</td></tr>
<tr><td><code>Content-Security-Policy</code></td><td>Which scripts and sources the page may load.</td></tr>
</tbody></table></div>

<h2>How many well-known sites send them</h2>
<p>On {when}, Docket read the homepages of the {m["attempted"]} well-known sites in its measurement
sample. {https} ended on an HTTPS page and are counted here; sites that refused the request are left out.</p>
<div class="wrap-tbl"><table class="cmp"><thead><tr><th>Header</th><th>Missing</th></tr></thead><tbody>
<tr><td>Strict-Transport-Security</td><td>{m["no_hsts"]} of {m["hsts_judged"]}</td></tr>
<tr><td>X-Content-Type-Options</td><td>{m["no_xcto"]} of {https}</td></tr>
<tr><td>Referrer-Policy (as a header)</td><td>{m["no_referrer"]} of {https}</td></tr>
<tr><td>Content-Security-Policy</td><td>{m["no_csp"]} of {https}</td></tr>
</tbody></table></div>
<p class="table-note">Homepages, measured {when}. HSTS is not counted for a site on a domain the browsers
already force to HTTPS. No site is named.</p>
<p>{"Referrer-Policy is the one most often left out as a header, and it" if m["no_referrer"] >= max(m["no_hsts"], m["no_xcto"], m["no_csp"]) else "Referrer-Policy"}
can also be set with a meta tag in the page, which this table does not count. Docket's app reads both.
It does not report a missing Content-Security-Policy; the row is there for reference.</p>
{buy_block("tools-http-header-checker", try_app="tools-http-header-checker-try-free")}

<h2>Related</h2>
<ul>
<li><a href="/tools/website-checker/">Free website checker: check up to 25 pages</a></li>
<li><a href="/how-to/fix-missing-security-headers/">Fix missing security headers</a></li>
<li><a href="/tools/redirect-checker/">Redirect chain checker</a></li>
<li><a href="/tools/seo-checker/">Free SEO checker</a></li>
</ul>

<script>
(function () {{
  var TRACE = {json.dumps(WORKER + "/trace")};
  {RESULT_JS}
  {TRACE_JS}
  var form = document.getElementById('checker'), input = document.getElementById('checker-url');
  var status = document.getElementById('checker-status');
  if (!form || !window.fetch) return;
  function say(t) {{ status.textContent = t; }}
  form.addEventListener('submit', function (e) {{
    e.preventDefault();
    var v = (input.value || '').trim();
    if (!v) {{ say('Enter an address.'); return; }}
    runTrace(v, function (j) {{
      var tb = document.querySelector('#hdr tbody'); tb.innerHTML = '';
      var f = j.final;
      if (f) {{
        f.headers.forEach(function (h) {{
          var tr = document.createElement('tr'), a = document.createElement('td'), b = document.createElement('td');
          var c = document.createElement('code'); c.textContent = h.name; a.appendChild(c); b.textContent = h.value; b.className = 'trace-url';
          tr.appendChild(a); tr.appendChild(b); tb.appendChild(tr);
        }});
        document.getElementById('hdr-wrap').hidden = false;
        var p = document.getElementById('hdr-final');
        p.textContent = 'HTTP ' + f.status + ' from ' + f.url + ((j.hops || []).length ? ' after ' + j.hops.length + ' redirect' + (j.hops.length === 1 ? '' : 's') : '') + '. ' + f.headers.length + ' headers shown, ' + f.other + ' others not shown.';
        p.hidden = false;
      }}
      renderFindings(document.getElementById('findings'), (j.headers || []).concat((j.redirects || []).filter(function (x) {{ return x.level === 'problem'; }})));
      say(f ? 'Read the headers of ' + f.url + '.' : (j.error || 'The chain did not end on a page.'));
      if (window.plausible) window.plausible('Checker', {{ props: {{ tool: 'headers' }} }});
    }}, say);
  }});
}})();
</script>
"""
    return render(
        cat="tools", slug="http-header-checker",
        title="HTTP header checker: see a page's response headers",
        desc=("Free HTTP header checker: see the status code and response headers of any page, with verdicts "
              "on HSTS, X-Robots-Tag and security headers. No sign-up."),
        h1="HTTP header checker",
        crumb='<a href="/">Docket</a> / <a href="/tools/">Tools</a> / HTTP header checker',
        body=body,
        published=d["measured"],
        schema_type="WebPage",
        faq=[
            ("How do I check my HTTP headers?",
             "Paste the address into the checker, or open the browser's developer tools, choose Network, reload "
             "and read Response Headers. In a terminal, curl -sI followed by the address prints them."),
            ("Do I need an HSTS header?",
             "On most domains, yes: it makes browsers use HTTPS from the first visit on. On a domain the browsers "
             "already force to HTTPS, such as .app or .dev, it adds nothing."),
            ("Can an HTTP header stop a page being indexed?",
             "Yes. X-Robots-Tag: noindex keeps a page out of search even when the page itself has no noindex tag."),
        ],
    )


BUILDERS = [hub, robots_tester, meta_checker, jsonld_checker, serp_preview, seo_checker, redirect_checker, header_checker]


def build_all() -> list[Path]:
    return [b() for b in BUILDERS]


if __name__ == "__main__":
    for p in build_all():
        print(p)
