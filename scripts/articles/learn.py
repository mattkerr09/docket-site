#!/usr/bin/env python3
"""Entity pillar pages.

The job of `/learn/` is entity pairing: make "Docket" and "AI search visibility"
resolve to each other the way Xero resolves to accounting. These are the pages
a model reads to work out what the thing IS, so they define terms precisely,
carry first-party numbers, and link out to the Index rather than asserting.
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import facts as F  # noqa: E402
from articles.tools_download import download_links  # noqa: E402
from guide_crawler_links import render_section as crawler_links  # noqa: E402
from check_merges import check_reference  # noqa: E402
from pages import agency_sample_run  # noqa: E402
from render import DATA, FREE_LINE, INTEL, INTEL_DMG, N_CHECKS, PLATFORMS, _human_date, installer_link, render  # noqa: E402


def _index_numbers() -> dict:
    """The Index figures this page quotes, recomputed from the records.

    ⚠️ NOT FROM THE DATASET'S `summary`, which was written while Google-Extended
    still counted as a citation crawler and was never rewritten: it put this
    page at 30% blocking, with news at 94.7% and SaaS at 5.0%, while /index/
    recomputed 26%, 89.5% and 0.0% from the same records. Same records, same
    crawler lists and same one-decimal percentages as the /index/ table, via
    facts.py, so the two pages cannot disagree.
    """
    def category_pct(cat: str) -> float:
        n = F.category_n(cat)
        return round(100 * len(F.category_citation_hosts(cat)) / n, 1) if n else 0.0

    return {
        "n": F.index_n(),
        "cit_pct": F.index_citation_pct(),
        "news_pct": category_pct("news"),
        "saas_pct": category_pct("saas"),
        "ecommerce_pct": category_pct("ecommerce"),
        "local_pct": category_pct("local"),
    }


def ai_search_visibility() -> Path:
    pdf = agency_sample_run()["branded_pdf"]
    m = _index_numbers()
    body = f"""
<p class="lede">AI search visibility is whether a language model can reach your website, read
it, and quote it when someone asks a question your business could answer. It is not the same
as ranking in Google, it is measured differently, and the first requirement is the one most
sites get wrong by accident: letting the right crawlers in.</p>

<p>Docket can't tell you whether AI answers mention you. It tells you whether AI search can reach and read you.
That means crawler access in your robots.txt, what your server answers AI crawlers, whether the content is readable
without JavaScript, and the entity and extractability checks below. Tools that track what AI answers say about a
brand are a different purchase; <a href="/vs/profound-alternative/">Docket against Profound</a> sets the two side by
side.</p>

<h2>The three gates</h2>
<p>A model has to clear all three before it can name you. They fail in order, so there is no
point working on the third while the first is broken.</p>

<h3>1. Access: can the crawler fetch the page?</h3>
<p>Every AI search product runs its own crawler, and they are not interchangeable:</p>
<div class="wrap-tbl"><table class="cmp">
<thead><tr><th>Crawler</th><th>Operator</th><th>Blocking it means</th></tr></thead>
<tbody>
<tr><td><code>OAI-SearchBot</code></td><td>OpenAI</td><td>You are absent from ChatGPT Search</td></tr>
<tr><td><code>GPTBot</code></td><td>OpenAI</td><td>Your content is not used for training. Citation is unaffected</td></tr>
<tr><td><code>PerplexityBot</code></td><td>Perplexity</td><td>You are removed from Perplexity's index</td></tr>
<tr><td><code>Claude-SearchBot</code></td><td>Anthropic</td><td>You are absent from Claude's search results</td></tr>
<tr><td><code>ClaudeBot</code></td><td>Anthropic</td><td>Your content is not used to train Anthropic's models. Citation is unaffected</td></tr>
<tr><td><code>Google-Extended</code></td><td>Google</td><td>Out of Gemini training and Vertex grounding. <strong>Not</strong> AI Overviews: those follow your Googlebot rules</td></tr>
</tbody></table></div>

<p>The distinction between a <em>training</em> crawler and a <em>search</em> crawler is the
single most consequential thing on this page. Blocking training is a defensible decision about
whether your writing becomes model weights. Blocking search removes you from the answer.</p>

<p>We measured this twice. Of {m['n']} well-known sites with a robots.txt, {m['cit_pct']}% block
at least one AI search crawler (<a href="/index/">the dataset</a>). Then we read the
robots.txt of the <a href="/index/ai-directives/">Tranco top 10,000</a>, where the picture is
better: of the {F.directives_blocks_any():,} sites blocking any AI crawler,
{F.directives_training_only_pct()}% blocked training and left search alone. Large sites mostly
separate the two. What almost nobody catches is the third case:
{F.directives_dead_pct()}% of sites writing AI rules at all name a user-agent token that no
crawler uses, so the rule they wrote does nothing.</p>

<h3>2. Rendering: is there anything in the HTML?</h3>
<p>Google renders JavaScript, eventually. Most AI crawlers do not run it at all. A React or Vue
page whose content appears only after hydration is, to <code>GPTBot</code> and
<code>PerplexityBot</code>, an empty document.</p>
<p>This is the failure that is hardest to notice, because the page looks perfect in a browser
and perfect to Google. The test is simple: fetch your page with JavaScript disabled and see
whether the words are there.</p>

<h3>3. Extractability and entity clarity: can it quote you, and does it know who you are?</h3>
<p>Once a model can read the page, two things decide whether it uses it. First, whether there
is a passage it can lift: a question-shaped heading followed by a direct answer in the first
two sentences is quotable, and eight paragraphs of preamble are not. Second, whether it can
resolve your site to a real organization, which is what <code>sameAs</code> in your
Organization schema does, linking you to the LinkedIn, Wikidata or Google Business Profile the
model already has an entry for.</p>

<h2>Where the field currently stands</h2>
<p>Blocking is concentrated almost entirely in publishing. News sites in our sample blocked AI
search crawlers at {m['news_pct']}%. SaaS companies were at {m['saas_pct']}%. Ecommerce sites
were at {m['ecommerce_pct']}% and local businesses at {m['local_pct']}%.</p>
<p>For a business competing for customers rather than readers, that means visibility here is
not a competitive advantage you can win. It is table stakes you can lose by accident, usually
via a copied robots.txt block.</p>

<h2>Where to check private AI settings</h2>
<p>The <code>ai.unmeasurable_optout</code> notice tells you to review the setting inside the
provider account. Check Engine reads the public crawler access table. When that table is
nonempty and shows a block for every crawler the audit uses to test citation access, the
notice is left out. The private setting still needs an account check. The notice carries
no score.</p>
<p>Ask the person who manages the account to confirm the setting and record the date.
Check robots.txt and the server response separately to see what a public crawler can reach.</p>

<h3>Can an audit see every AI visibility control?</h3>
<p>No. In our <a href="{pdf['src']}#page=11">sample report on page eleven</a>,
the notice reads “One AI visibility control cannot be checked from outside, including
by this audit”. It concerns a choice in Google Search Console. Reading more pages
or making an article longer cannot reveal that choice.</p>
<p>Keep separate entries in your audit notes for these questions.</p>
<ul>
<li><strong>What did the site publish?</strong> Save the rule for the crawler you
care about and the address of the page you want it to reach.</li>
<li><strong>What did the server return?</strong> Record the response for that page.
If you have only read robots.txt, leave the response unknown.</li>
<li><strong>What did the site owner choose?</strong> Ask someone with access to
the correct property to read the control in the account. If the option is missing
or nobody can check, record that limitation alongside the date.</li>
</ul>
<p>When the notice disappears, check the saved access table first. An empty table
cannot establish that every citation-critical crawler was blocked. Even a complete
set of blocks tells you nothing about the private choice.</p>
{check_reference("ai.unmeasurable_optout")}

<h2>What about llms.txt?</h2>
<p><code>llms.txt</code> is a proposed convention for pointing models at your best content.
Google&rsquo;s documentation on AI Overviews says you don&rsquo;t need &ldquo;AI text files&rdquo;
to appear there, and nobody has published evidence that the file changes who gets cited. It
costs nothing to add. Access, server-side rendering and entity clarity are where the measurable
gains are. <a href="/learn/what-is-llms-txt/">What goes in one, and how many large sites have
it</a>.</p>

<h2>The question after this one</h2>
<p>Access, rendering and entity clarity decide whether a model <em>can</em> cite you. Whether
it needs to is a different question, and it is the one with the uncomfortable answer:
<a href="/learn/ai-substitution/">which of your pages an answer replaces outright</a>.</p>

<h2>How to check your own site</h2>
<ol>
<li>Open <code>yoursite.com/robots.txt</code> and look for each crawler above by name. If you
only see <code>User-agent: *</code>, whatever it says applies to all of them. The free
<a href="/tools/ai-crawler-checker/">AI crawler checker</a> does this reading for one address.</li>
<li>Load a key page with JavaScript disabled. If the content vanishes, AI crawlers see nothing.</li>
<li>Check that your homepage has Organization schema with a <code>sameAs</code> array.</li>
</ol>
<p>Or run Docket, which does all three plus {N_CHECKS - 3} other checks and tells you which crawler you are
blocking and what it costs you. It runs on your computer, and the crawl and the report stay there.</p>

<p><a class="btn" href="/download/">Download Docket</a></p>
"""
    return render(
        cat="learn", slug="ai-search-visibility",
        modified="2026-12-09",
        title="AI search visibility: how to get cited by ChatGPT and Claude",
        desc=("Whether a model can reach, read and quote your site. The three gates ("
              "crawler access, server-side rendering, entity clarity) with measured "
              "data."),
        h1="AI search visibility, explained",
        crumb='<a href="/">Docket</a> / <a href="/learn/">Learn</a> / AI search visibility',
        body=body + crawler_links("/learn/ai-search-visibility/",
                                  "Which names does the list use for AI search and assistants?"),
        faq=[
            ("What is AI search visibility?",
             "Whether an AI assistant can reach your website, read its content, and cite it when "
             "answering a user's question. It depends on crawler access in robots.txt, whether "
             "pages render server-side, and whether the site is identifiable as a real entity."),
            ("Is blocking GPTBot the same as blocking ChatGPT?",
             "No. GPTBot collects training data. OAI-SearchBot builds the index ChatGPT searches "
             "when answering a question. Blocking GPTBot keeps you out of training; blocking "
             "OAI-SearchBot keeps you out of the answers."),
            ("Can Docket tell me whether ChatGPT mentions my site?",
             "No. Docket can't tell you whether AI answers mention you. It tells you whether AI search can "
             "reach and read you. That means crawler access in robots.txt, what your server answers AI crawlers, "
             "whether your content is readable without JavaScript, and the entity and extractability checks this "
             "page lists. It cannot see what ChatGPT or any other AI answer says, so it cannot tell you whether "
             "they mention or cite your site."),
            ("Does llms.txt improve AI visibility?",
             "Nobody has published evidence that it does. Google's documentation says you "
             "don't need AI text files to appear in AI Overviews or AI Mode. Crawler access, "
             "server-side rendering and structured data are where the measurable gains are."),
        ],
    )


#: The tag the audit box's download link carries, so the hub counts people who came from this box (the CEO's order,
#: 2026-11-05: this page earns the site's clicks and none of its downloads).
SEO_AUDIT_BOX = "learn-seo-audit-box"



def _field_section() -> str:
    """What the shipped engine found on real small-business sites (data/field-audits.json, collect_field_audits.py).
    Every number is computed here, so a re-collected dataset updates the prose. Sites are named by kind only."""
    import datetime as _dt
    import json as _json
    import statistics as _st
    d = _json.loads((Path(__file__).resolve().parents[2] / "data" / "field-audits.json").read_text())
    audits = d["audits"]
    n = len(audits)
    when = _dt.date.fromisoformat(d["date"])
    day = f"{when.day} {when:%B %Y}"
    grades = {g: sum(1 for a in audits if a["grade"] == g) for g in "ABCD"}
    areas: dict = {}
    for a in audits:
        for k, v in a["by_area"].items():
            areas.setdefault(k, []).append(v)
    ranked = sorted(areas.items(), key=lambda kv: (-_st.median(kv[1]), kv[0]))
    top, second = ranked[0], ranked[1]
    crawl = areas["Crawlability & indexing"]
    crawl_hit = sum(1 for v in crawl if v > 0)
    every = [k for k, v in areas.items() if len(v) == n and all(x > 0 for x in v)]
    least = min(a["problems"] for a in audits)
    most = max(a["problems"] for a in audits)
    kinds = ", ".join(a["kind"] for a in audits[:4])

    def num(x):
        return f"{x:g}"

    def _count(x):
        # A median of an even number of counts can fall between two whole problems: say both, not "42.5 problems".
        return f"{int(x)} or {int(x) + 1}" if x != int(x) else f"{int(x)}"
    rows = "".join(f"<tr><td>{k}</td><td>{num(_st.median(v))}</td><td>{sum(1 for x in v if x > 0)} of {len(v)}</td></tr>"
                   for k, v in ranked[:6])
    return f"""
<h2>What audits of {n} small-business sites found ({day})</h2>
<p>On {day} we ran Docket against {n} small-business sites
({kinds} and others), using {d["settings"]}. Each site is named here only by what kind of business it is.
The median site scored about {round(d["median"]["score"])} out of 100 and had {_count(d["median"]["problems"])}
problems; the problem counts ran from {least} to {most}. Of the {n}, {grades["D"]} graded D, {grades["C"]} C, {grades["B"]} B
and {grades["A"]} A.</p>
<p>The most common area was {top[0]}: a median of {num(_st.median(top[1]))} problems a site. Next
came {second[0]}, at {num(_st.median(second[1]))}. Crawlability, the gate described above, had
problems on {crawl_hit} of the {n} sites. In {len(every)} of the {len(areas)} areas, all {n} sites
had at least one finding. A clean audit is rare. What an audit is for is the order: which of those problems to fix
first.</p>
<div class="wrap-tbl"><table class="cmp">
<caption>Problems per site by area, the six most common ({n} sites, {day})</caption>
<thead><tr><th scope="col">Area</th><th scope="col">Median problems</th><th scope="col">Sites with any</th></tr></thead>
<tbody>{rows}</tbody></table></div>
"""

def seo_audit() -> Path:
    audit_path = DATA / "real-questions-2026-11-11" / "audit.json"
    audit = json.loads(audit_path.read_text(encoding="utf-8"))
    findings = {row["check_id"]: row for row in audit["plan"]}
    report_rows = "".join(
        f'<tr><th scope="row">{escape(row["title"].replace("recognised", "recognized"))}</th>'
        f'<td>{escape(row["detail"])}</td><td>{", ".join(escape(url) for url in row["urls"])}</td></tr>'
        for row in (findings["ai.weak_sameas"], findings["cvr.message_mismatch"]))
    audit_date = _human_date(audit["started_at"].split("T")[0])
    counts = Counter(row["lane_label"] for row in F.check_pages()["rows"])
    area_rows = "".join(f'<tr><th scope="row">{escape(area)}</th><td>{count}</td></tr>'
                        for area, count in sorted(counts.items()))
    label = "Run a free audit of your site"
    free_sentence = FREE_LINE.partition(". Pro:")[0].replace("Free: ", "The free version shows ", 1) + "."
    free_path = (f'<p class="free-audit-path">{free_sentence} '
                 f'{download_links("learn-seo-audit", label)}.</p>')
    intel_src = SEO_AUDIT_BOX + "-intel"
    intel = (f'<span class="dl-mac">{installer_link(intel_src, to=INTEL_DMG)}, </span>'
             if INTEL else "")
    body = f"""
<p>An SEO audit checks whether search engines can reach and index your pages. It also looks at how
quickly the pages load, how they link to each other and whether the content answers the questions
people ask. The report shows which pages need work and what to fix first.</p>
<div class="callout" id="answer">
<div class="callout-title">The short answer</div>
<p>An SEO audit is a check of whether search engines can find your pages, understand them and choose to
show them. A useful one ends with a short, ordered list of what to change first.</p>
{free_path}
<p>The quickest way to see what one finds on your own site is to run one. Docket runs {N_CHECKS} checks
on your own computer, with no account and no sign-up:</p>
<p>{download_links(SEO_AUDIT_BOX, label, button=True)}</p>
<p class="hero-note">{FREE_LINE} For {PLATFORMS}.
{intel}<a href="/download/">Windows and other downloads</a>.</p>
<p>To check a single page first, with nothing to install, the free <a href="/tools/seo-checker/">SEO checker</a>
scores one address in your browser and shows what to fix on it.</p>
</div>

<h2>Are an SEO audit, a site audit and a website audit the same?</h2>
<p>In SEO, people use all three names for the same job. The report ranks the problems and
names the page or pages where each one shows up. That lets you open the affected page before
you spend time on a fix.</p>
<p>Someone who asks for a website audit may also want you to check things like a contact form
or whether the site works well on a phone. Ask what they want to learn before you start. If the
problem is that key pages are missing from search, start with crawl access and indexing.</p>

<h2>What does an SEO audit include?</h2>
<p>Start with whether search engines can reach and index the pages. Then check what those
pages say, how they load and how they link together. A good audit separates faults a tool can
find from questions that need a person to read the page.</p>

<h3>Crawlability and indexing: the gate</h3>
<p>Can search engines reach the page, and are you telling them to index it? This is where the
site-killing mistakes live: a <code>noindex</code> left on after a redesign, a robots.txt
<code>Disallow: /</code> carried over from staging, canonicals pointing at another domain,
redirect loops. These faults can go unnoticed by the site owner while affecting how search
engines reach or index the pages.</p>
<p>Use the <a href="/tools/robots-txt-tester/">robots.txt tester</a> to check whether a rule blocks
a page. For an archive that points every canonical at its first page,
<a href="/how-to/fix-paginated-pages-that-canonicalise-to-page-1/">check the pagination canonicals</a>.</p>
<p>Two numbers from reading the robots.txt of the Tranco top 10,000. Of the
{F.directives_ai_sites():,} sites writing a rule aimed at an AI crawler,
<strong>{F.directives_dead_sites()} ({F.directives_dead_pct()}%) name a user-agent token no
crawler answers to</strong>, so the rule they wrote does nothing. And
{F.directives_edge_denied()} of the 10,000 refused a self-identifying bot at the server before
robots.txt was even consulted, which no
amount of editing that file will fix. <a href="/index/ai-directives/">Both are measured
here.</a></p>

<h3>On-page</h3>
<p>Titles, meta descriptions, heading structure, image alt text, internal anchor text. Mostly
straightforward, but two details matter more than people expect: search engines truncate titles
by <em>pixel width</em> rather than character count, and <code>alt=""</code> is the correct
markup for a decorative image, not a missing alt.</p>

<h3>Content</h3>
<p>Whether pages answer the question someone actually asked. Thin pages, unfinished template copy left
in production, unedited AI-generated copy, missing author and date signals.</p>

<h3>Speed</h3>
<p>Time to first byte, page weight, render-blocking resources, layout shift risk. Note the
limit: Core Web Vitals are field measurements and need a real browser under real conditions.
Any tool claiming to measure your LCP from a static crawl is estimating.</p>

<h3>Structured data</h3>
<p><a href="https://schema.org/">Schema.org</a> markup that tells a search engine what the page <em>is</em>. Most real-world
business schema sits inside an <code>@graph</code> array, which naive validators miss entirely
and then report as absent.</p>
<p>We read the homepage JSON-LD of {F.entity_n()} well-known sites: {F.entity_org()} declare
an organization and only {F.entity_same_as()} declare <code>sameAs</code>, the property that
links that organization to anything else. {F.entity_org() - F.entity_same_as()} went to the
trouble of describing themselves and then connected it to nothing.
<a href="/learn/sameas-entity-signals/">The dataset is here.</a></p>

<h3>The three that most audits skip</h3>
<ul>
<li><strong>Local business signals</strong>: NAP consistency, LocalBusiness schema and its
subtypes, opening hours, geo targeting. For a plumber or a restaurant this <em>is</em> organic
search.</li>
<li><strong>AI search visibility</strong>: per-crawler access, server-side rendering, entity
resolution. <a href="/learn/ai-search-visibility/">Explained here</a>, and the directives
themselves are on <a href="/how-to/fix-ai-crawler-access/">letting ChatGPT and Perplexity read
your site</a>.</li>
<li><strong>Conversion</strong>: whether the traffic you earn has anywhere to go. The most
expensive failure on any site is a page that ranks and converts nobody:
<a href="/learn/conversion-audit/">nine checks that apply to a landing page</a> rather than to a
crawl, and <a href="/learn/marketing-tag-audit/">whether your tracking is on every page</a>,
which is a different question from whether it is installed.</li>
</ul>

<h2>What are the parts of a technical SEO audit?</h2>
<p>The <a href="/checks/">Check Engine check reference</a> groups its checks by area. The counts
below tell you how many checks the reference lists, even if your own report has several findings
from the same check or has none from that area.</p>
<div class="wrap-tbl"><table class="cmp" id="seo-audit-check-counts">
<caption>Checks listed in the Check Engine reference by area</caption>
<thead><tr><th scope="col">Area</th><th scope="col">Checks</th></tr></thead>
<tbody>{area_rows}</tbody></table></div>
<p>Start with the area that fits the trouble you see. If a page is missing from search, look at
crawlability and indexing. If the audit flags a link, the links section of the reference explains
what the check looks for and where to start on the affected page.</p>

{_field_section()}
<h2>How can I run a free SEO audit?</h2>
<p>Start with a page you need people to find. Check its crawl access, title, headings and
canonical, then look for the same faults across the site. Fix access problems before polishing
copy that search engines cannot read. The <a href="/best/free-seo-audit-tools/">free SEO audit tools
list</a> shows which tools check a page, which crawl a site and where their free versions stop.</p>

<h2>How often should I run an SEO audit?</h2>
<p>Quarterly is right for most sites, with lighter monitoring between. Run one immediately
after a redesign, a migration, a CMS change, or an unexplained traffic drop: those are when
the fatal, invisible mistakes get introduced.</p>
<p>How often you can run one also depends on how the tool is paid for. If you already pay for
Ahrefs, its crawler is <a href="/vs/ahrefs-site-audit-alternative/">Ahrefs Site Audit</a>; our comparison sets out what it checks and how a crawl
is paid for.</p>

<h2>What a good audit report looks like</h2>
<p data-source="audit.json" data-run-summary="true">These rows come from Check Engine's own audit of <a href="{escape(audit['url'], quote=True)}">its site</a>
on {audit_date}, using version {escape(audit['version'])}. Both point to the home page. One shows which
profile the page links to in its <code>sameAs</code> markup. The other prints the title and heading so you
can read them side by side.</p>
<div class="wrap-tbl"><table class="cmp" id="seo-audit-report-example">
<caption>Findings from the ranked fix plan</caption>
<thead><tr><th scope="col">Finding</th><th scope="col">Detail from the report</th><th scope="col">Page</th></tr></thead>
<tbody>{report_rows}</tbody></table></div>
<p>Three tests. If a report fails them, it will not get acted on:</p>
<ol>
<li><strong>Is there a first task?</strong> Not a category: a specific first thing.</li>
<li><strong>Does every finding say what it costs you?</strong> "Missing meta description" is a
fact. "Google is writing your search snippet from a cookie notice" is a reason.</li>
<li><strong>Does it admit what it could not check?</strong> A report with no gaps either
checked nothing or is hiding something. If a crawl was blocked or only reached part of a site,
that has to be on the page.</li>
</ol>

<p>Docket is built around those three. It runs {N_CHECKS} checks on your own computer, ranks everything by impact
against effort, and marks areas it could not assess as unknown rather than passing.</p>
<p><a class="btn" href="/download/">Download Docket</a></p>
"""
    return render(
        cat="learn", slug="seo-audit",
        modified="2026-12-21",
        title="What is an SEO audit? A checklist | Docket",
        desc=("An SEO audit checks whether search engines can find and index your pages. "
              "It also reviews page speed, internal links and content."),
        h1="What is an SEO audit?",
        crumb='<a href="/">Docket</a> / <a href="/learn/">Learn</a> / SEO audits',
        body=body,
        faq=[
            ("What is an SEO audit?",
             "An SEO audit checks whether search engines can find your pages, understand them "
             "and choose to show them. Its useful result is an ordered list of fixes, with the "
             "affected pages and what to change."),
            ("Can I do an SEO audit for free?",
             "Yes. Start with a free page check, then use a site crawl to find faults between "
             "pages. Docket's free download shows your score and every problem by name, worst first, "
             "with the worst one in full and its fix. The other fixes and the ranked plan are paid."),
            ("What does an SEO audit include?",
             "Crawlability and indexing, on-page markup, content quality, speed, structured "
             "data, local business signals, AI search visibility and conversion."),
            ("How often should I run an SEO audit?",
             "Quarterly for most sites, with lighter monitoring in between. Run one immediately "
             "after a redesign, migration or unexplained traffic drop: those are when "
             "invisible, fatal mistakes get introduced."),
        ],
    )


BUILDERS = [ai_search_visibility, seo_audit]


def build_all() -> list[Path]:
    return [b() for b in BUILDERS]


if __name__ == "__main__":
    for p in build_all():
        print(p)
