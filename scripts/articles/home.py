#!/usr/bin/env python3
"""Build the Check Engine homepage with its own layout and the shared site services."""
from __future__ import annotations

from datetime import date
from html import escape, unescape
import hashlib
import json
from pathlib import Path
import re
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(1, str(Path(__file__).resolve().parent))
import brand
import facts
import llms_questions
import comparisons
import ahrefs_first_screen as ahrefs
import render as site
from offer_clock import checkout_tag
from hero_check import hero_check_block
from render import BASE, DMG, DMG_SIZE, INTEL_DMG, MACOS, MS_STORE, N_CHECKS, WIN_PUBLISHER, WIN_SETUP, WIN_SETUP_SIZE

DATA = site.DATA
TITLE = "Check Engine: SEO audit for Mac and Windows"
HEADLINE = "See what to fix first on your website."
DESCRIPTION = (
    "Check up to 25 pages online or audit your whole site free on Mac or Windows. "
    "Pay once for the full SEO fix plan and PDF reports across all your sites."
)
modified = "2027-01-01"  # the name verify_datelines.py looks for
MODIFIED = modified
HERO = json.loads((DATA / "hero-recording.json").read_text(encoding="utf-8"))
DEMO = json.loads((DATA / "demo-recording.json").read_text(encoding="utf-8"))
RESULT = json.loads((DATA / "home-result.json").read_text(encoding="utf-8"))
SAMPLE = json.loads((DATA / "sample-run.json").read_text(encoding="utf-8"))
DEMO_SITE = DEMO["target"].removeprefix("https://").removesuffix("/")
recorded = date.fromisoformat(DEMO["recorded"])
DEMO_DATE = f"{recorded:%B} {recorded.day}, {recorded.year}"
# The recording score bands are checked by verify_numbers.py.
_BANDS = ((85, "--ok"), (70, "--warn"), (50, "--bad"))

FREE_STRONG = "Free, with no account, no key and no time limit."
FREE_RESULT = (
    "See your score and every problem by name, worst first. Each entry tells you how serious it is. "
    "When a fix is available for the top problem, the app explains it in full and includes any code to paste."
)
PRO_RESULT = (
    "Get written instructions for every problem and a plan that puts the most useful fixes first. "
    "Export the report as a PDF with your own name and logo."
)
FREE_REST = FREE_RESULT
LICENSE_TERMS = (
    f"Use your key on up to {facts.licence_activations()} computers at a time, Mac or Windows. "
    "Deactivate one to move it to another computer."
)
REFUND_ANSWER = (
    f"Reply to your receipt within {site.REFUND_DAYS} days for a full refund. "
    "No conditions or questions. We revoke the key and the app goes back to the free version."
)
# Each figure was read on the seller's own page on PRICES_READ. A price that page didn't show stays out.
PRICES_READ = "December 28, 2026"
SITEBULB_URL = site.COMPETITORS["sitebulb"]["price_source"]
AHREFS_URL = site.COMPETITORS["ahrefs-site-audit"]["price_source"]
SEMRUSH_URL = site.COMPETITORS["semrush-site-audit"]["price_source"]
RETAINER = site.AGENCIES["ahrefs-survey-retainer"]
AGENCY_URL = RETAINER["source"]


def monthly_price(slug: str, name: str, description: str, joiner: str = "to") -> tuple:
    low, high = site.rival_monthly_range(slug)
    return name, description, f"${low} {joiner} ${high} a month", int(low)


# Name, what it is, monthly price and lowest monthly dollars.
RIVAL_PRICES = (
    monthly_price("sitebulb", "Sitebulb", "Desktop app", "or"),
    monthly_price("ahrefs-site-audit", "Ahrefs", "Lite to Advanced, with Site Audit"),
    monthly_price("semrush-site-audit", "Semrush", "SEO to Advanced, with Site Audit"),
    ("SEO agency", "Average of the agencies Ahrefs polled",
     site.agency_amount("ahrefs-survey-retainer") + " a month", int(RETAINER["amount"])),
)

# build.write_llms_txt also consumes this list. Keep its inputs unchanged.
FAQ = [
    ("Does the app send you my audit?",
     "The report stays on your computer. The app sends anonymous usage counts without site addresses or "
     "findings. For speed and topic suggestions, it sends Google page addresses and topic words. "
     'You can turn those checks off and measure speed locally. <a href="/legal/privacy/">See what the app sends.</a>'),
    ("Can I tell whether Google indexed a page?",
     "If you’ve verified your site with Google, Check Engine can ask Google about a specific page using "
     "your Search Console credentials. IndexNow tells search engines a page changed. It doesn’t show "
     'the page is indexed. <a href="/learn/index-coverage/">How index checks work</a>'),
    ("Do I pay for updates?",
     "All 1.x updates are included. If a future major release costs extra, the version you bought keeps working."),
    ("Will my license work offline?",
     "Once the app first checks your key online, the license works offline for up to 14 days."),
    ("Can I resell my license?",
     'The license belongs to whoever bought it and can’t be resold or sublicensed. <a href="/legal/terms/">License terms</a>'),
    ("What if I can’t find my key?",
     f"Look in the receipt email or write to {site.SUPPORT_EMAIL}. Matthew Kerr builds Check Engine "
     'and reads the <a href="/contact/">support inbox</a> himself.'),
]


# The free, refund and client sections answer the other November questions.
# Keep the FAQ here and in FAQPage in step without changing the input to llms.txt.
RESTORED_QUESTIONS = {
    "How many computers does one license cover?",
    "Are updates included?",
    "Does it run on Windows?",
    "How do I get help?",
    "How is Docket different from Screaming Frog?",
    "Can Docket tell me if ChatGPT can see my website?",
}
COMMON_QUESTIONS = [
    (brand.text(q), brand.text(a).replace(", in the WebKit engine macOS already ships.", "."))
    for q, a in llms_questions.QUESTIONS if q in RESTORED_QUESTIONS
] + [(q, a) for q, a in FAQ if q != "Do I pay for updates?"]


def faq_items() -> str:
    rename = ("Is Check Engine the same product as Docket SEO?", "Yes. Same product, new name.")
    return "\n".join(f"            <details><summary>{question}</summary><p>{answer}</p></details>"
                     for question, answer in [*COMMON_QUESTIONS, rename])


def buy(source: str, classes: str) -> str:
    amount = site.OFFER["cents"] / 100
    return (f'<a class="{classes}" href="{site.checkout_url(source)}" rel="nofollow" data-ev="Buy" '
            f'data-ev-button="{source}" data-ev-price="{amount:g}">Buy Check Engine</a>')


def offer_line(*, countdown: bool = False) -> str:
    offer = site.OFFER
    # Reserve the space for the longest scheduled price even when this copy
    # is built at full price. The shared clock updates only the price spans.
    reserve = escape(site._reserve_line(), quote=True)
    hidden = "" if offer["sale"] else " hidden"
    then = site._then()
    clock = (f'<span class="small countdown-slot"><small data-checkout-time{hidden}>'
             f'{offer["deadline"]}</small></span>'
             if countdown else "")
    return (f'<p class="offer checkout-price" data-offer-reserve="{reserve}"><span>'
            f'<strong data-checkout-price="checkengine">{offer["text"]}</strong>'
            f'<span data-offer-once{hidden}>.</span>{then}</span>{clock}</p>')


def price_table() -> str:
    offer = site.OFFER
    hidden = "" if offer["sale"] else " hidden"
    rows = "\n".join(
        f'              <tr><th scope="row">{name} <span class="small">{what}</span></th>'
        f"<td>{price}</td><td>${monthly * 12:,}</td></tr>"
        for name, what, price, monthly in RIVAL_PRICES)
    return f"""<table class="cmp prices" aria-label="What SEO audit tools and agencies cost in US dollars">
            <thead><tr><th scope="col">Tool</th><th scope="col">Price</th><th scope="col">One year, from</th></tr></thead>
            <tbody>
              <tr class="ours"><th scope="row">Check Engine <span class="small">App for Mac and Windows</span></th><td class="our-price"><strong data-checkout-price="checkengine">{offer["text"]}</strong><span data-offer-once{hidden}>.</span>{site._then()} All your sites.</td><td>Nothing more to pay</td></tr>
{rows}
            </tbody>
          </table>"""


DOWNLOAD_ICON = ('<svg class="os-icon" width="20" height="20" viewBox="0 0 20 20" fill="none" '
                 'stroke="currentColor" stroke-width="1.7" aria-hidden="true">'
                 '<path d="M10 2v11M5 8l5 5 5-5M2 13v4h16v-4"/></svg>')

SEND = (
    '<a class="link send" data-ev="Send Mac Link" data-ev-button="phone-card" data-phone-send href="/download/">'
    '<svg width="19" height="19" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" '
    'aria-hidden="true"><rect x="1.5" y="3.5" width="17" height="13" rx="1.5"/><path d="m2 5 8 6 8-6"/></svg>'
    '<span class="mail-label">Send me the link</span><noscript>Get the app link</noscript></a>'
)
SHARE = (
    '<a class="button outline send" data-send-mac-link href="/download/">'
    '<span class="mail-label">Send me the link</span><noscript>Get the app link</noscript></a>'
)


def installer(source: str, target: str, label: str, *, button: bool = False) -> str:
    if not target:
        return ""
    platforms = {DMG: "Mac (Apple silicon)", INTEL_DMG: "Intel Mac", WIN_SETUP: "Windows"}
    url = escape(site.download_url(source, to=target), quote=True)
    classes = ' class="button outline windows"' if button else ""
    icon = DOWNLOAD_ICON if button else ""
    return (f'<a{classes} href="{url}" rel="nofollow" aria-label="Download for {platforms[target]}" '
            f'data-ev="Download" data-ev-button="{source}">{icon}{label}</a>')


def store_link() -> str:
    if not MS_STORE:
        return ""
    url = MS_STORE.partition("?")[0] + "?cid=docketseo-home"
    return (f'<a href="{url}" rel="noopener" data-ev="Download" '
            'data-ev-button="home-msstore">Microsoft Store</a>')


def desktop_downloads(mac_source: str, intel_source: str, win_source: str) -> str:
    return f"""<details class="choose">
            <summary class="button outline">{DOWNLOAD_ICON}Download for Mac
              <svg width="16" height="16" viewBox="0 0 16 16" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="m2 5 6 6 6-6"/></svg>
            </summary>
            <div class="mac-list">
              <p class="small">Choose your Mac chip</p>
              {installer(mac_source, DMG, 'Apple silicon')}
              {installer(intel_source, INTEL_DMG, 'Intel Mac')}
            </div>
          </details>
          {installer(win_source, WIN_SETUP, 'Download for Windows', button=True)}"""


def hero_actions() -> str:
    # Phones can send the link or go to the platform choices below. Only the
    # existing installer links count a download or request a file.
    return f"""<div class="actions">
            <div class="purchase">
              {buy("home-hero", "button buy buy-btn desktop-buy")}
              {buy("home-phone-line", "button buy buy-btn mobile-buy")}
              {offer_line(countdown=True)}
            </div>
            {SEND}
            <div class="downloads">
              {desktop_downloads("home-try-free", "home-try-free-intel", "home-hero-win")}
              <a class="button outline phone-choice" href="#download-mac">Download for Mac</a>
              <a class="button outline phone-choice" href="#download-windows">Download for Windows</a>
            </div>
          </div>"""


def closing_actions() -> str:
    return "\n        ".join((
        buy("home-closer", "button buy buy-btn"),
        desktop_downloads("home-after-faq", "home-after-faq-intel", "home-after-faq-win"),
        SHARE,
    ))


COMPARE_LINKS = (
    ("/best/screaming-frog-alternatives/", "Screaming Frog alternatives for Mac and Windows"),
    ("/vs/sitebulb-alternative/", "Sitebulb alternative"),
    ("/vs/ahrefs-site-audit-alternative/", "Cheaper Ahrefs Site Audit alternative"),
    ("/best/seo-audit-software-no-subscription/", "SEO audit software with no monthly subscription"),
    ("/best/seo-crawler-for-windows/", "Best desktop SEO crawler for Windows"),
    ("/how-to/find-broken-links-and-seo-problems/", "How to find broken links and SEO problems on your site"),
    ("/best/free-seo-audit-tools/", "Free SEO audit tools and their limits"),
    ("/mac-seo-audit-tool/", "SEO audit tools for Mac"),
)


def compare_links() -> str:
    return "\n          ".join(f'<li><a href="{href}">{label}</a></li>' for href, label in COMPARE_LINKS)


def sample_section() -> str:
    """The cover and its caption come from the same PDF export."""
    s = SAMPLE
    cover = s["image"]
    host = escape(s["url"].removeprefix("https://").rstrip("/"))
    day = site._human_date(s["report_date"])
    notices = s["counts"]["notice"]
    problems = s["issues"] - notices
    fix = ""
    if s.get("actionable") and s.get("ceiling", 0) > s["score"]:
        fix = f" The report estimates that addressing {s['actionable']} findings could raise the score to {s['ceiling']}/100."
        if s["excluded"]:
            noun = "finding" if s["excluded"] == 1 else "findings"
            fix += (f" It leaves {s['excluded']} {noun} out of that sum because "
                    "the app could not measure something on our site.")
    return f"""<section class="entry" id="client-reports" aria-labelledby="report">
        <div class="columns">
          <div class="copy">
            <h2 id="report">This is the actual report. Run against our own site.</h2>
            <p>It is page one of the PDF Check Engine writes, from an audit of our own agency site,
            {host}, made by Check Engine{site.recorded_with(s['engine'])} on {day}. We pointed it at
            our own site because publishing someone else's audit without asking is not ours to do.</p>
            <h3>What you can send a client</h3>
            <p>Audit any number of sites (yours, a client's, a prospect's or a competitor's)
            and charge clients for the work. The PDF includes the score, the ordered fixes and a page
            explaining what the audit covered and what it couldn’t measure.</p>
            <a class="link" href="{site.SAMPLE_REPORT}" data-ev="Sample report" data-ev-button="home-actual-report">Read the whole report (PDF)</a>
          </div>
          <figure class="recording report">
            <img src="{cover['src']}" width="{cover['width']}" height="{cover['height']}" loading="lazy" decoding="async"
                 alt="First page of the Check Engine audit of {host}, with our company name above the score and the findings grouped by severity.">
            <figcaption class="small">One run on {day}. {s['pages']} pages crawled in {s['seconds']} seconds
            (the time depends on the computer and the connection). It grades our own site
            <strong>{s['score']}/{s['grade']}</strong> and still lists {problems} problems and {notices} notices.{fix}</figcaption>
          </figure>
        </div>
        <div class="columns more-checks">
          <div class="copy">
            <h3 id="cost">One license for all your sites</h3>
            <p>Pay once for Pro. Audit any number of sites, any time. There’s no subscription or fee per page.</p>
            <p>{LICENSE_TERMS} <a href="/legal/terms/">License terms</a></p>
          </div>
          <div class="price" id="buy" data-kc-cta>
            {offer_line()}
            {buy("home-after-compare", "button")}
            <p class="small">Prices are in US dollars. Dodo Payments shows your currency and any local tax at checkout. Your key arrives with your email receipt, usually in about a minute.</p>
            <p class="small owner-note">Already own one of our apps? 25% off your second: its thank-you page shows your code, good for 60 days. During a sale you pay whichever price is lower.</p>
          </div>
        </div>
      </section>"""


def ranking_section() -> str:
    return f"""<section class="entry" aria-labelledby="order">
        <div class="columns">
          <div class="copy">
            <h2 id="order">Most tools hand you a list. This one hands you an order.</h2>
            <p>Semrush publishes 140+ website issues and Ahrefs lists {ahrefs.ISSUES}+. Both sort what they find
            by severity, into errors, warnings and notices. <a href="/vs/sitebulb-alternative/">Sitebulb</a>
            prioritises too.</p>
            <p class="small">Checked against <a href="/vs/semrush-site-audit-alternative/">Semrush</a>
            on {comparisons.CHECKED_HUMAN['semrush']}, <a href="/vs/ahrefs-site-audit-alternative/">Ahrefs</a>
            on {ahrefs.READ} and Sitebulb on {comparisons.CHECKED_HUMAN['sitebulb']}.</p>
          </div>
          <div class="copy">
            <p>Check Engine ranks every finding by impact against the effort of fixing it and says how
            long each fix takes, so the plan answers <em>what first</em> and <em>how long</em> together.</p>
            <div class="split">
              <div>
                <h3>What a crawler gives you</h3>
                <ul>
                  <li>Short titles</li>
                  <li>Missing meta descriptions</li>
                  <li>Pages set to noindex</li>
                  <li>Images without alt text</li>
                  <li>Redirect chains</li>
                </ul>
              </div>
              <div>
                <h3>What Check Engine gives you</h3>
                <ol>
                  <li>The homepage is set to noindex</li>
                  <li>Analytics missing from pages</li>
                  <li>OAI-SearchBot blocked in robots.txt</li>
                  <li>No LocalBusiness schema on service pages</li>
                  <li>Images without alt text</li>
                </ol>
              </div>
            </div>
            <p class="small">An example. <a href="/assets/app-plan.webp">See the ranked plan inside the product.</a>
            Every item is numbered in the order to do it, grouped into phases, and carries what it is worth,
            how long it takes, how many pages it touches, and the fix, written out.</p>
          </div>
        </div>
      </section>"""


def crawler_sections() -> str:
    return f"""<section class="entry columns" aria-labelledby="four">
        <div class="copy">
          <h2 id="four">Four things a crawler will not tell you.</h2>
          <p>Technical SEO is table stakes, and it is most of what a crawler is built to return.
          Three of these four appear in neither the Screaming Frog nor the Sitebulb feature list,
          and the fourth appears in Screaming Frog's only as a user-agent setting.</p>
          <p class="small">We <a href="/vs/">checked their own documentation</a> on {comparisons.HOME_CLAIM_CHECKED_HUMAN}.</p>
        </div>
        <ul class="steps">
          <li>
            <h3>AI search visibility</h3>
            <p>{facts.ai_agents()} AI crawlers in one pass, because <code>GPTBot</code> trains models and
            <code>OAI-SearchBot</code> builds the index ChatGPT answers from. Blocking them is not the same decision.
            A crawler can answer this one a user-agent at a time. Screaming Frog lets you
            <a href="https://www.screamingfrog.co.uk/seo-spider/user-guide/configuration/#robots-txt" rel="nofollow noopener">switch agent and follow that agent's robots.txt directives</a>.
            Check Engine also asks the server and tells you when the two disagree.
            A CDN rule blocking <code>GPTBot</code> is invisible in a <code>robots.txt</code> that permits it.</p>
          </li>
          <li>
            <h3>Conversion &amp; landing pages</h3>
            <p>Calls to action, the above-the-fold promise, form friction, social proof, whether the
            price is findable, and whether the headline matches what the search result promised.</p>
          </li>
          <li>
            <h3>Brand consistency</h3>
            <p>Whether your company name is spelled the same way in your title tags, your schema, your
            og:site_name and your logo alt text. Plus typeface and palette sprawl, and whether every page
            makes the same promise or a different one.</p>
          </li>
          <li>
            <h3>Local business SEO</h3>
            <p>NAP consistency, LocalBusiness schema and its subtypes, opening hours, geo signals,
            review markup. It also knows a software company with an office is not a local business.</p>
          </li>
        </ul>
      </section>

      <section class="entry columns" aria-labelledby="reach">
        <div class="copy">
          <h2 id="reach">Can an AI answer even reach you?</h2>
          <p>Check Engine asks your server as <code>OAI-SearchBot</code>, as <code>ClaudeBot</code>
          and as <code>PerplexityBot</code>, and compares the answer to what your <code>robots.txt</code> file promises.</p>
          <p>Try it on your own site now, free. Use <a href="#ai-check">the AI crawler checker</a>
          and <a href="/tools/robots-txt-tester/">the robots.txt tester</a>, or see
          <a href="/tools/">every free checker</a>, including title, meta tag and structured data checks.</p>
          <p><a href="/ai-assistants/">Also inside ChatGPT: check any page from a chat.</a></p>
          <p>A free Check Engine SEO connector for Claude and ChatGPT checks one page at a time, with nothing to install.</p>
        </div>
        <ul class="steps">
          <li>
            <h3>The file says yes, the server says no</h3>
            <p>A bot-protection rule at your CDN can block anything not on its known-good list.
            Nothing in your <code>robots.txt</code> shows it. Check Engine makes the request and reports the disagreement.</p>
          </li>
          <li>
            <h3>AI crawler access</h3>
            <p>Blocking <code>GPTBot</code> on purpose is a decision, not a defect. It trains models.
            <code>OAI-SearchBot</code> builds the index ChatGPT answers from, which is a different decision.
            The server check reports the crawlers your own file permits and your server refuses anyway.</p>
          </li>
          <li>
            <h3>{site.N_AI_CHECKS} checks, not one</h3>
            <p>Whether your content survives without JavaScript, whether your claims are specific enough to quote,
            whether your entity is defined, whether your dates are machine-readable, and one control that
            <em>cannot</em> be measured from outside, which Check Engine says plainly rather than guessing.</p>
          </li>
        </ul>
      </section>

      <section class="entry columns" aria-labelledby="coverage">
        <div class="copy">
          <h2 id="coverage">Is the page actually <em>in</em> there?</h2>
          <p>Being indexed is not a property of your HTML, so no crawler can read it off your page.
          Check Engine asks Google, Bing and Brave directly, with your own credentials, and records
          what you announced through IndexNow. Then it says which of those answered about the
          page and which answered about the site.</p>
          <a class="link" href="/learn/index-coverage/">How each engine is asked →</a>
        </div>
        <ul class="steps">
          <li>
            <h3>Per page, where per page exists</h3>
            <p>Google answers for a single URL against a property you have verified, so that column is real.
            Bing answers for the whole site and says so, because its per-URL call throttles long before
            a real site finishes. Two different questions, never averaged into one score.</p>
          </li>
          <li>
            <h3>It will not invent an absence</h3>
            <p>Brave can only be enumerated to a fixed depth. Past it, “not in the results” and
            “past what anyone could read” are the same observation, so Check Engine reports blindness
            rather than telling you a page is missing when nobody looked.</p>
          </li>
          <li>
            <h3>Announcing is not indexing</h3>
            <p>IndexNow records that you told the search engines a URL changed. That is a real action
            and a useful one, and it is still your outbox rather than anyone's index, so it is
            labelled a submission and never counted toward whether you are indexed.</p>
          </li>
        </ul>
      </section>"""


def index_section() -> str:
    # Use the same live records as /index/. The historical summary includes Google-Extended.
    rows = []
    for key, label in (("news", "News &amp; media"), ("reference", "Reference"), ("ecommerce", "Ecommerce"),
                       ("local", "Local business"), ("saas", "SaaS"), ("seo-tools", "SEO tools"),
                       ("nonprofit", "Nonprofit")):
        n = facts.category_n(key)
        if n:
            share = 100 * len(facts.category_citation_hosts(key)) / n
            rows.append(f'<li>{label}<span aria-hidden="true"><i style="width:{share:.1f}%"></i></span>'
                        f'<strong>{share:.0f}%</strong></li>')
    return f"""<section class="entry columns" aria-labelledby="measured">
        <div class="copy">
          <h2 id="measured">We measured who's blocking AI search.</h2>
          <p><strong>{facts.index_citation_pct()}% of the {facts.index_n()} major sites we measured block at least
          one AI search crawler.</strong> Among those blocking any AI crawler, {facts.index_conflated_pct()}%
          also blocked one used by ChatGPT, Perplexity or Claude for search.</p>
          <p>Our sample is heavy on news sites. In the larger survey,
          of {facts.directives_blocks_any():,} sites blocking any AI crawler, {facts.directives_training_only_pct()}%
          blocked training crawlers and left search crawlers alone.</p>
          <a class="link" href="/index/">Read the full Index →</a>
        </div>
        <figure>
          <ul class="index-chart">{''.join(rows)}</ul>
          <figcaption class="small">Share of sites in each category blocking at least one AI <em>search</em> crawler.
          {facts.index_n()} sites with a robots.txt, measured {site._human_date(facts.index_measured())}
          with Check Engine's own parser. The script and the site list ship with the dataset.
          Re-run it and check.</figcaption>
        </figure>
      </section>"""


def features_section() -> str:
    connectors = facts.optional_connectors_word()
    return f"""<section class="entry" aria-labelledby="features">
        <div class="copy">
          <h2 id="features">What you actually get.</h2>
          <p id="more-checks"><a href="/assets/app-finding.webp">One item, as the app writes it</a>.
          What is wrong, how bad, which area, how long it takes, and the change to make.
          This one is real and it is ours. Check Engine found it auditing {brand.HOST}.</p>
        </div>
        <ul class="features">
          <li>
            <h3>A sequence, not a pile</h3>
            <p>Every finding ranked by impact against effort, in four phases. Every finding carries its
            evidence, the page it is on, the exact value found there, and the fix.</p>
          </li>
          <li>
            <h3>Client-ready PDF</h3>
            <p>Designed to send, not rebuild. Score, scorecard, ranked plan, paste-ready markup, and
            a scope page saying exactly what was and was not measured.</p>
          </li>
          <li>
            <h3>Scheduled monitoring</h3>
            <p>Scheduled re-audits tell you what changed. Regressions come first, because a site that
            was clean and broke is the thing you need to know. The schedule runs while Check Engine
            is open and your computer is awake. Quitting it stops the clock.</p>
          </li>
          <li>
            <h3>Accessibility checks with Pro</h3>
            <p>It finds common accessibility faults on a website and saves them as a PDF report.
            It finds faults, it does not certify that a site meets a law.</p>
          </li>
          <li>
            <h3>Go on the offensive</h3>
            <p>Against a rival with years and links you cannot match, Check Engine finds where none of
            that helps them. Crawlers they have blocked, rich results they cannot win, searches neither
            of you answers. It reads their domain authority from <a href="https://commoncrawl.org/">Common Crawl</a>.
            <a href="/how-to/outrank-a-bigger-competitor/">See what it finds</a>.</p>
          </li>
          <li>
            <h3>The report stays on your computer</h3>
            <p>No account. The crawl and the report stay on your computer. The app sends three anonymous
            counts, with no site address or audit result. <a href="/legal/privacy/">What is sent and how to turn it off</a>.</p>
            <p>{connectors.capitalize()} optional checks fetch data Check Engine cannot produce alone and are on by
            default. Google PageSpeed is sent the addresses of your homepage and top pages,
            and Google's autocomplete your site's topic words. The others look up mail domains in DNS,
            check what your server tells AI crawlers and refresh the app's knowledge file.</p>
            <p>Checking links to other sites and rendering pages can also contact other sites.
            For a single audit, “Keep it private” or <code>--offline</code> turns all {connectors} checks off
            and limits the audit to your site. The report says what it left out. The license key is checked
            with our payment provider when you activate it and about once a day after that.</p>
          </li>
          <li>
            <h3>A CLI, and an MCP server for your AI assistant</h3>
            <p><code>{brand.CLI} audit</code> exits non-zero on a critical issue, such as a noindexed homepage
            or a 5xx, so CI can fail the build before it ships. <code>{brand.CLI} mcp</code> speaks the Model
            Context Protocol over stdio, so Claude Desktop or any MCP client can audit a site, read back
            a kept audit or compare two. Five tools, no API key. <a href="/for/developers/#mcp">The config
            to paste</a>. <code>{brand.CLI} attack</code> ranks a competitor's weak points by how winnable they are.</p>
          </li>
        </ul>
      </section>"""


def agency_comparison() -> str:
    """Keep the published service and survey separate from the monthly software plans."""
    service = site.AGENCIES["webfx-audit"]
    project = site.AGENCIES["ahrefs-survey-project"]
    checked = comparisons.CHECKED_HUMAN["audit-agency-prices-pricing"]
    return f"""<div class="columns more-checks">
            <div class="copy">
              <h3>Or you could pay someone to do it.</h3>
              <p>At Check Engine's regular price, one month at the published agency rate buys at least
              {site.agency_multiple("webfx-audit")} Check Engine licenses. The bottom of the most common
              one-off project band buys at least {site.agency_multiple("ahrefs-survey-project")}.</p>
              <p>Check Engine is bought once and run as often as you like. Every finding says how bad
              it is, how long the fix takes and the exact change to make, and names the pages when it
              is a page-level problem rather than a site-wide one.</p>
              <a class="link" href="/vs/">See the honest comparisons →</a>
            </div>
            <div class="copy">
              <table aria-label="Agency rates and project fees">
                <thead><tr><th scope="col">What you could buy</th><th scope="col">Price</th><th scope="col">For that you get</th></tr></thead>
                <tbody>
                  <tr><th scope="row">{service['name']}, published rate</th>
                      <td>From {site.agency_amount('webfx-audit')}/month</td>
                      <td>{service['scope'].replace('; ', ' and ')}</td></tr>
                  <tr><th scope="row">Agency retainer, survey average</th>
                      <td>{site.agency_amount('ahrefs-survey-retainer')}/month</td><td>{RETAINER['scope']}</td></tr>
                  <tr><th scope="row">One-off project, most common band</th>
                      <td>{site.agency_amount('ahrefs-survey-project')}+</td><td>{project['scope'].replace('–', ' to ')}</td></tr>
                </tbody>
              </table>
              <p class="small">{comparisons.source_link(service['name'], service['source'])}’s own published price,
              read {service['checked']}. {comparisons.source_link(project['name'], project['source'])},
              published {project['checked']}.</p>
              <p>{comparisons.source_link("SEOProfy", "https://seoprofy.com/blog/seo-audit-pricing/")}
              quotes an SEO audit at {comparisons.SEO_AUDIT_RANGE}. In WebFX's survey,
              {comparisons.WEBFX_AUDIT_SHARE} of businesses pay {comparisons.WEBFX_AUDIT_RANGE} for an audit.
              Checked {checked}. Prices vary with the work and the site.</p>
            </div>
          </div>"""


def limits_section() -> str:
    return f"""<section class="entry columns" aria-labelledby="limits">
        <div class="copy">
          <h2 id="limits">What Check Engine cannot do</h2>
          <p>Because finding out later is worse, and a tool that claims everything is worth less than
          one that draws a line.</p>
          <p>This list keeps getting shorter. JavaScript rendering,
          tag manager contents and browser-measured timings came off it. So did Core Web Vitals,
          read from the Chrome UX Report, and so did keyword research and domain authority, both
          computed from free public data rather than a bought index.</p>
        </div>
        <ul class="steps">
          <li>
            <h3>Per-page backlinks and anchor text</h3>
            <p>Check Engine reads Common Crawl's hyperlink graph ({facts.graph_domains_m()} million domains
            in the {facts.graph_release_human()} release). It gives you a domain's authority rank when
            the domain is in the part Check Engine reads. It also lists the domains linking to a site,
            which takes minutes. Which individual <em>page</em> links to you, and with what anchor text,
            lives in archive files far too large to stream from a laptop. Ahrefs and Semrush sell that,
            and it is worth paying for if you need it.</p>
          </li>
          <li>
            <h3>Search volumes</h3>
            <p>Check Engine finds the queries people actually type, from Google's own autocomplete,
            ordered by how common they are.
            It will not print a monthly volume, because it does not have one.</p>
          </li>
          <li>
            <h3>Non-English copy checks</h3>
            <p>Copy-quality checks are English-only. On other languages they stand down and the report
            says which ones did. The technical checks work in any language.</p>
          </li>
          <li>
            <h3>Five things we chose not to build</h3>
            <p>Rank tracking, a cloud version, team accounts, server-side scheduling and uptime monitoring.
            Check Engine exists so you do not get a monthly bill.</p>
          </li>
        </ul>
      </section>"""


def ai_access_check() -> str:
    # Distinguish the robots.txt form from the full website checker above it.
    return hero_check_block().replace(">Check it free</button>", ">Check AI access</button>", 1)


def body() -> str:
    return rf"""<div class="hero-background">
  <section class="wrap hero" aria-labelledby="home-title">
    <div class="intro">
      <h1 id="home-title">{HEADLINE.replace(" on your", "<br> on your")}</h1>
      <p class="lead">Check up to 25 pages here, or run a free SEO audit of your whole site on Mac or Windows.</p>
      <form class="home-check" id="home-check" method="get" action="/tools/website-checker/" autocomplete="off">
        <div class="field-label">
          <label class="label" for="home-check-url">Website address</label>
          <span class="small" id="account">No account needed</span>
        </div>
        <div class="checker-row">
          <svg width="22" height="22" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.6" aria-hidden="true"><circle cx="12" cy="12" r="9.5"/><ellipse cx="12" cy="12" rx="4" ry="9.5"/><path d="M2.5 12h19"/></svg>
          <input id="home-check-url" type="text" inputmode="url" aria-describedby="account" placeholder="yoursite.com" required pattern=".*\S.*" autocapitalize="none" spellcheck="false">
          <button type="submit">Check it free
            <svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M2 12h19m-8-8 8 8-8 8"/></svg>
          </button>
        </div>
        <noscript><p class="small">With JavaScript off, enter your address again on the checker page.</p></noscript>
      </form>
      <div class="buy-block">
        <div class="checkout-cta" data-kc-cta>
          {hero_actions()}
        </div>
      </div>
    </div>
    <ul class="trust">
      <li>Pay once for every fix.</li>
      <li>Notarized by Apple</li>
      <li>Signed by {escape(WIN_PUBLISHER)}</li>
      <li><a href="/legal/refunds/">{site.REFUND_DAYS}-day refund</a></li>
      <li>One license, all your sites</li>
    </ul>

    <figure class="ticket">
      <svg class="gauge" viewBox="0 0 200 200" aria-hidden="true"><circle class="dial" cx="100" cy="100" r="94"/><path class="low" d="M37.3 136.2A72.4 72.4 0 0 1 63.8 37.3"/><path class="mid" d="M63.8 37.3A72.4 72.4 0 0 1 136.2 37.3"/><path class="high" d="M136.2 37.3A72.4 72.4 0 0 1 162.7 136.2"/><g class="ticks"><path d="M100 14v20" transform="rotate(-120 100 100)"/><path d="M100 14v12" transform="rotate(-108 100 100)"/><path d="M100 14v12" transform="rotate(-96 100 100)"/><path d="M100 14v12" transform="rotate(-84 100 100)"/><path d="M100 14v12" transform="rotate(-72 100 100)"/><path d="M100 14v20" transform="rotate(-60 100 100)"/><path d="M100 14v12" transform="rotate(-48 100 100)"/><path d="M100 14v12" transform="rotate(-36 100 100)"/><path d="M100 14v12" transform="rotate(-24 100 100)"/><path d="M100 14v12" transform="rotate(-12 100 100)"/><path d="M100 14v20" transform="rotate(0 100 100)"/><path d="M100 14v12" transform="rotate(12 100 100)"/><path d="M100 14v12" transform="rotate(24 100 100)"/><path d="M100 14v12" transform="rotate(36 100 100)"/><path d="M100 14v12" transform="rotate(48 100 100)"/><path d="M100 14v20" transform="rotate(60 100 100)"/><path d="M100 14v12" transform="rotate(72 100 100)"/><path d="M100 14v12" transform="rotate(84 100 100)"/><path d="M100 14v12" transform="rotate(96 100 100)"/><path d="M100 14v12" transform="rotate(108 100 100)"/><path d="M100 14v20" transform="rotate(120 100 100)"/></g><path class="needle" d="M97 104 100 34l3 70Z"/><circle class="hub" cx="100" cy="100" r="9"/><text x="100" y="152">FIX FIRST</text></svg>
      <figcaption class="ticket-head">
        <span class="label tag">Top problem</span>
        <strong>Our company site</strong>
        <span class="label">From the free app</span>
      </figcaption>
      <picture class="finding">
        <source media="(max-width:1160px)" srcset="{RESULT['phone']['file']}" width="{RESULT['phone']['width']}" height="{RESULT['phone']['height']}">
        <img src="{RESULT['fix']['file']}" width="{RESULT['fix']['width']}" height="{RESULT['fix']['height']}" fetchpriority="high"
          decoding="async" alt="Check Engine found no phone number on our site. High priority, estimated effort of minutes. Put the phone number in the header as a tappable tel: link and repeat it on the contact page.">
      </picture>
      <div class="tear">
        <a class="link" href="{site.SAMPLE_REPORT}" data-ev="Sample report" data-ev-button="home-hero">See a client report (PDF)
          <svg width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M4 16 16 4M4 4h12v12"/></svg>
        </a>
        <span class="small">You can charge clients for audits.</span>
      </div>
    </figure>
  </section>
  <section class="wrap hero-notes" aria-labelledby="overview">
    <div class="copy">
      <h2 id="overview">Everything wrong with your website, in the order to fix it.</h2>
      <p class="lead">For people who run their own website. One ranked list of fixes, with the markup to paste. Runs on Mac and Windows.</p>
      <p>Free version: your score and every problem by name.</p>
      {'<a class="link" href="#downloads">On the Microsoft Store</a>' if MS_STORE else ''}
    </div>
    <div class="copy">
      <p><strong>Point Check Engine at any site.</strong> <a href="/checks/">{N_CHECKS} checks</a> across technical SEO, copy,
      conversion, brand, AI search visibility and campaign tracking, then one ranked plan with the markup to paste.
      No page meter, no credit counter, nothing to check before you run an audit.</p>
      <p><strong>Why fix the phone number first?</strong> Our company site scored {RESULT['score']}/100 on {site._human_date(RESULT['date'])}.
      But the app found no phone number anywhere on it. A missing phone number can cost a business calls.
      Adding a tap-to-call link takes minutes. The free app named all {RESULT['problems']} problems and showed us this fix in full.</p>
      <p>I'm Matthew Kerr, and I build Check Engine in Grand Rapids.
      <a href="/assets/app-demo.mp4">Our screen recording</a>, sped up, shows it auditing {escape(HERO['target'].split('//')[-1])}
      in {site.speed_words(HERO['seconds'])}. Recorded {site._human_date(HERO['recorded'])}.</p>
    </div>
  </section>
</div>
<div class="lights">
  <ul class="wrap">
    <li><strong>Up to 25 pages</strong> checked here, free</li>
    <li><strong>{N_CHECKS} checks</strong> in the desktop app</li>
    <li><strong>{site.REFUND_DAYS} days</strong> to change your mind</li>
  </ul>
</div>

  <div class="sheet">
    <div class="wrap">
      <section class="entry" id="watch" aria-labelledby="evidence">
        <div class="columns">
          <div class="copy">
            <h2 id="evidence">One real audit. Start to finish.</h2>
            <p>This is a different run from the screen recording linked above, a second audit of {DEMO_SITE}. Its crawl took {site.speed_words(DEMO['seconds'])}.
            The video shows a score of {DEMO['score']}/100, then the fix list
            narrowed to one area and one finding opened with the markup to paste.</p>
            <p>Pro gives you every fix, in order, and lists the affected pages. Each fix comes with a time estimate.</p>
            <div class="actions">
              <a class="link" href="/learn/what-docket-checks/">See what the app checks</a>
              {buy("home-after-recording", "link buy")}
            </div>
          </div>
          <figure class="recording" id="hero-recording">
            <video controls muted playsinline preload="none" poster="/assets/demo-run-poster.jpg" width="1280" height="720" aria-label="Silent recording of Check Engine auditing {DEMO_SITE}" aria-describedby="recording-note">
              <source src="/assets/demo-run.webm" type="video/webm">
              <source src="/assets/demo-run.mp4" type="video/mp4">
            </video>
            <figcaption class="small" id="recording-note">We ran Check Engine on {DEMO_SITE} on {DEMO_DATE}. The finding is “{escape(DEMO['held'])}” in {escape(DEMO['area'])}. We sped up the crawl.</figcaption>
          </figure>
        </div>
      </section>

      <section class="entry" id="ai-check" aria-labelledby="ai-read">
        <h2 id="ai-read">Can ChatGPT, Claude and Perplexity read your site?</h2>
        <div class="columns">
          <div class="copy">
            <p>A free check of your robots.txt in the browser, before you download anything.</p>
            <p>If your robots.txt blocks their search crawlers, your pages can go missing from their answers.</p>
            <div class="actions">
              <a class="link" href="/tools/ai-crawler-checker/" data-ev="Free check" data-ev-button="home-ai-check">See every AI crawler.</a>
              {buy("home-after-robots", "link buy")}
            </div>
          </div>
          <div>
{ai_access_check()}
          </div>
        </div>
      </section>

      <section class="entry columns" aria-labelledby="decide">
        <h2 id="decide">Compare and decide</h2>
        <ul class="compare-links">
          {compare_links()}
        </ul>
      </section>

      {sample_section()}
      {ranking_section()}
      {crawler_sections()}
      {index_section()}
      {features_section()}

      <section class="entry" id="compare" aria-labelledby="elsewhere">
        <div class="columns">
          <div class="copy">
            <h2 id="elsewhere">What does an SEO audit cost elsewhere?</h2>
            <p>These tools charge by the month or the year. Check Engine is a one-time purchase, and the audit runs on your computer, so there are no crawl credits to ration.</p>
            <p>{comparisons.source_link("Screaming Frog", site.COMPETITORS["screaming-frog"]["price_source"])} is
            ${site.COMPETITORS["screaming-frog"]["annual_low"]} a year, read {site._human_date(site.COMPETITORS["screaming-frog"]["price_checked"])}.</p>
            <p>An agency’s fee covers the work itself. Check Engine gives you the fixes in order, so you or your developer can make them.</p>
          </div>
          <div>
          {price_table()}
          <p class="small price-notes">We read these prices on {PRICES_READ}: <a href="{SITEBULB_URL}" rel="nofollow noopener">Sitebulb</a>, <a href="{AHREFS_URL}" rel="nofollow noopener">Ahrefs</a>, <a href="{SEMRUSH_URL}" rel="nofollow noopener">Semrush</a> and <a href="{AGENCY_URL}" rel="nofollow noopener">{RETAINER['name']}</a>, updated <time datetime="{RETAINER['checked']}">{site._human_date(RETAINER['checked'])}</time>. The last column is 12 months at the lowest price in each row. The three tools cost less if you pay by the year. Semrush and Ahrefs plans also track keywords and rankings. Ahrefs has a ${ahrefs.STARTER_PRICE} Starter plan too, and free audits for sites you verify you own.</p>
          </div>
        </div>
          <details class="comparison">
            <summary>Compare what Check Engine, Sitebulb and Ahrefs do</summary>
            <table aria-label="What each SEO audit tool does">
              <thead><tr><th scope="col">Tool</th><th scope="col">Check Engine</th><th scope="col">Sitebulb</th><th scope="col">Ahrefs Site Audit</th></tr></thead>
              <tbody>
                <tr><th scope="row">Desktop</th><td>Mac or Windows</td><td>Yes</td><td>No</td></tr>
                <tr><th scope="row">Full cloud audit</th><td>No</td><td>Yes</td><td>Yes</td></tr>
                <tr><th scope="row">Report</th><td>A list of fixes, in order</td><td>Visual report</td><td>Errors, warnings and notices</td></tr>
                <tr><th scope="row">Priority</th><td>Impact and effort</td><td>Ranks issues</td><td>Severity</td></tr>
              </tbody>
            </table>
            <p class="small">Sitebulb sells desktop and cloud plans separately.</p>
          </details>
          <p class="small comparison-links">
            <span>Compare Check Engine with</span>
            <a href="/vs/screaming-frog-alternative/">Screaming Frog</a>
            <a href="/vs/sitebulb-alternative/">Sitebulb</a>
            <a href="/vs/semrush-site-audit-alternative/">Semrush</a>
            <a href="/vs/ahrefs-site-audit-alternative/">Ahrefs</a>
            <a href="/best/screaming-frog-alternatives/">List of alternatives</a>
          </p>
          {agency_comparison()}
      </section>

      <section class="entry" id="downloads" aria-labelledby="systems">
        <div class="columns">
          <div class="copy">
            <h2 id="systems">Will it run on my computer?</h2>
            <p>You need an internet connection to reach the site. Enter its address in the app and press <strong>Run audit</strong>. You can stop early and see the results for the pages it has read.</p>
            <p>Check Engine reads pages without submitting forms or editing the site. <strong>You or your developer make the changes.</strong></p>
            <p class="small">On Linux, the <a href="/download/">command line</a> runs on x86_64. There’s no Linux desktop app or JavaScript rendering on Linux.</p>
          </div>
          <div>
            <dl class="platform">
              <dt id="download-mac" tabindex="-1">Mac</dt>
              <dd>Apple silicon download for {MACOS} or later, {DMG_SIZE}. Choose the download for your chip.
                <div>
                  {installer('home-free-block', DMG, 'Apple silicon')}
                  {installer('home-free-block-intel', INTEL_DMG, 'Intel Mac')} ({site.INTEL_DMG_SIZE})
                </div>
                <p class="small">Apple has notarized the app.</p>
              </dd>
              <dt id="download-windows" tabindex="-1">Windows</dt>
              <dd>64-bit Windows, {WIN_SETUP_SIZE}. Signed by {escape(WIN_PUBLISHER)}.
                <div>
                  {installer('home-free-block-win', WIN_SETUP, 'Download for Windows')}
                  {store_link()}
                </div>
              </dd>
            </dl>
            <div class="phone">
              <label for="download-url">Open this link on your Mac or PC.</label>
              <input readonly id="download-url" type="text" value="{BASE}/download/">
              <button type="button" data-phone-copy hidden aria-live="polite">Copy the link</button>
            </div>
            <p class="scope" id="does-and-does-not">The app follows links to every page it can reach, except pages your robots.txt blocks. It runs JavaScript on a sample of pages. To run it on every page, choose “Read every page in a browser” in Crawl settings.</p>
          </div>
        </div>
      </section>

      <section class="entry" id="faq" aria-labelledby="help">
        <div class="columns">
          <div class="copy">
            <h2 id="help">What if it doesn’t work for me?</h2>
            <p>{REFUND_ANSWER}</p>
            <div class="actions">
              <a class="link" href="/legal/refunds/">Read the refund policy</a>
              {buy("home-after-faq", "link buy")}
            </div>
          </div>
          <div class="copy">
            <p>You can also write to {site.SUPPORT_EMAIL}.</p>
            <p>There is no subscription and nothing to cancel. <a href="#common">Common questions</a></p>
          </div>
        </div>
      </section>

      {limits_section()}

      <section class="entry" aria-labelledby="free">
        <div class="columns">
          <div class="copy">
            <h2 id="free">Not ready to buy? Try it free.</h2>
            <p><a href="#downloads">Download Check Engine</a> and audit any site, with no key and no account. See what to fix first on your website.</p>
            <h3>What can I see for free?</h3>
            <p>You can run the same full audit in the free app as in Pro.</p>
            <p>If you buy inside the app, the report you’re reading opens in full. You don’t need to run the audit again.</p>
          </div>
          <ol class="steps">
            <li>
              <h3>Free on the web</h3>
              <p>Enter your address <a href="#home-check">at the top of this page</a>. The web checker reads up to 25 pages in about 30 seconds.</p>
            </li>
            <li>
              <h3>Free in the app</h3>
              <p>{FREE_STRONG} {FREE_RESULT}</p>
            </li>
            <li>
              <h3>Pro</h3>
              <p>{PRO_RESULT}</p>
            </li>
          </ol>
        </div>
      </section>

      <section class="entry columns" aria-labelledby="common">
        <h2 id="common">Common questions</h2>
          <div class="questions">
{faq_items()}
          </div>
      </section>
    </div>
  </div>
  <section class="wrap close" aria-labelledby="start">
    <div class="copy">
      <h2 id="start">Audit your site.</h2>
      <p>Download it, type a domain, press Run audit. There is no onboarding because none is needed,
      and the crawl and the report stay on your computer.</p>
      <p class="small">I'm Matthew Kerr. I build Check Engine in {site.SELLER_CITY}, and I read the support inbox myself.
      <a href="/about/">About me, and what Check Engine cannot do</a>.</p>
    </div>
    <div data-kc-cta>
      {offer_line()}
      <p class="small">For {site.PLATFORMS}.</p>
      <div class="actions">
        {closing_actions()}
      </div>
      <p class="small"><a href="/legal/refunds/">{site.REFUND_DAYS} days, no conditions, no questions asked</a>.</p>
    </div>
  </section>
  <div class="wrap monthly">{brand.html(site.monthly_box("home"))}</div>
"""


GUIDES = (
    ("/tools/robots-txt-tester/", "robots.txt tester"),
    ("/how-to/find-broken-links-and-seo-problems/", "Find broken links"),
    ("/learn/seo-audit/", "What an SEO audit checks"),
    ("/learn/ai-search-visibility/", "Show up in AI search"),
    ("/how-to/outrank-a-bigger-competitor/", "Outrank a bigger competitor"),
    ("/best/free-seo-audit-tools/", "Free SEO audit tools"),
    ("/best/seo-audit-software-no-subscription/", "SEO audit software without a subscription"),
    ("/best/white-label-seo-audit-tools/", "White label SEO audit tools"),
    ("/best/seo-crawler-for-windows/", "SEO crawler for Windows"),
    ("/mac-seo-audit-tool/", "SEO audit tool for Mac"),
    ("/for/agencies/", "For agencies"),
    ("/for/developers/", "For developers"),
    ("/vs/se-ranking-vs-screaming-frog/", "SE Ranking vs Screaming Frog"),
)


def sale_bar() -> str:
    """The New Year sale line. Its script writes the price, and only before the sale ends."""
    number = hashlib.sha256((Path(__file__).resolve().parents[2] / "site/js/year-sale.js").read_bytes()).hexdigest()[:12]
    return f'''<div class="year-sale" id="year-sale" hidden></div>
<script src="/js/year-sale.js?v={number}"></script>
'''


def guide_row() -> str:
    links = "\n".join(f'        <a href="{path}">{name}</a>' for path, name in GUIDES)
    return f'''<nav class="guide-row wrap" aria-label="Guides and free tools">
      <span>Guides and free tools</span>
{links}
</nav>
'''


def footer() -> str:
    return f"""<footer class="foot">
  <div class="wrap">
    <a class="brand" href="/" aria-label="Check Engine SEO">
      {site.SHIELD}
      Check Engine <span>SEO</span>
    </a>
    <div>
      <p class="label">Check Engine</p>
      <a href="/download/">All downloads</a>
      <a href="/pricing/">Pricing</a>
      <a href="/vs/">Comparisons</a>
      <a href="/facts/">Product facts</a>
      <a href="/about/">About</a>
    </div>
    <div>
      <p class="label">Resources</p>
      <a href="/tools/" data-ev="Free check" data-ev-button="footer">Free SEO tools</a>
      <a href="/tools/ai-crawler-checker/" data-ev="Free check" data-ev-button="footer-checker">AI crawler checker</a>
      <a href="/learn/">All guides</a>
      <a href="/how-to/">How-to fixes</a>
      <a href="/index/">Check Engine Index</a>
      <a href="/best/">Best-of lists</a>
    </div>
    <div class="policies">
      <p class="label">Help</p>
      <a href="/help/">Help center</a>
      <a href="/contact/">Support</a>
      <a href="/faq/">FAQ</a>
      <a href="/legal/refunds/">Refunds</a>
      <a href="/legal/privacy/">Privacy</a>
      <a href="/legal/terms/">Terms</a>
    </div>
    <div class="footer-links small">
      <a href="/for/">Who it helps</a>
      <a href="/ai-assistants/">Check Engine for AI assistants</a>
      <a href="/bot/">Our crawler</a>
      <a href="https://github.com/mattkerr09/docket-site/issues">Issue tracker</a>
    </div>
    <div class="folio small">
      <span>© 2026 Check Engine SEO</span>
      <a href="https://kerrandcompanyholdings.com/">Made by Kerr &amp; Company</a>
    </div>
  </div>
</footer>
"""


PLATFORM_JS = """<script>
(function (n) {
  var ua = n.userAgent || '';
  var phone = /iPhone|iPad|iPod|Android|Mobi/i.test(ua) ||
    (/Macintosh/.test(ua) && n.maxTouchPoints > 1);
  document.documentElement.dataset.platform = phone ? 'phone' :
    /Windows NT/.test(ua) ? 'win' : /Macintosh/.test(ua) ? 'mac' : 'other';
})(navigator);
</script>"""

HOME_JS = """<script id="home-interactions">
const checker = document.getElementById('home-check');
checker.addEventListener('submit', event => {
  event.preventDefault();
  const input = checker.querySelector('input');
  const address = input.value.trim();
  if (!address) {
    input.focus();
    return;
  }
  try {
    window.plausible?.('Checker', {props: {tool: checker.id}});
  } catch {
    // Checking must work even when analytics fails.
  }
  // Fragments keep the audit address out of the navigation request.
  location.href = checker.action + '#site=' + encodeURIComponent(address);
});

const choosers = document.querySelectorAll('.choose');
function closeOtherChoosers(event) {
  for (const chooser of choosers) {
    if (!chooser.contains(event.target)) chooser.open = false;
  }
}
document.addEventListener('click', closeOtherChoosers);
document.addEventListener('focusin', closeOtherChoosers);
for (const chooser of choosers) {
  chooser.addEventListener('keydown', event => {
    if (event.key === 'Escape' && chooser.open) {
      chooser.open = false;
      chooser.querySelector('summary').focus();
    }
  });
  chooser.addEventListener('click', event => {
    if (event.target.closest('.mac-list a')) setTimeout(() => { chooser.open = false; }, 0);
  });
}

const downloadAddress = document.getElementById('download-url');
const copyDownload = document.querySelector('[data-phone-copy]');
const downloadUrl = new URL(downloadAddress.value);
const ref = new URLSearchParams(location.search).get('ref');
if (ref !== null) downloadUrl.searchParams.set('ref', ref);
downloadAddress.value = downloadUrl.href;
copyDownload.hidden = false;
</script>"""


def structured_data() -> str:
    # As a script, so the former name in alternateName is kept and only the current names follow the brand.
    entity = brand.html('<script type="application/ld+json">' + site._entity_schema(with_offer=True, with_free=True)
                        + "</script>")
    entity = json.loads(entity[entity.index(">") + 1:entity.rindex("</script>")])
    app = next(item for item in entity["@graph"] if item["@type"] == "SoftwareApplication")
    app["description"] = (
        f"Check Engine runs {N_CHECKS} checks on a website and gives you a ranked plan of repairs. "
        "The crawl and report stay on your computer."
    )
    app["featureList"] = (
        f"{N_CHECKS} checks, ranked fix plan, branded PDF reports, AI crawler access checks, "
        "scheduled re-audits, Pro accessibility checks"
    )
    free, paid = app["offers"][:2]
    free["description"] = FREE_RESULT
    paid["description"] = PRO_RESULT
    paid["price"] = f'{site.OFFER["cents"] / 100:.2f}'
    if site.OFFER["valid"]:
        paid["priceValidUntil"] = site.OFFER["valid"]
    else:
        paid.pop("priceValidUntil", None)
    app["offers"] = [free, paid]
    webpage = {
        "@context": "https://schema.org",
        "@type": "WebPage",
        "headline": HEADLINE,
        "description": DESCRIPTION,
        "datePublished": site._published_for("."),
        "dateModified": MODIFIED,
        "author": {"@type": "Person", "name": "Matthew Kerr"},
        "publisher": {"@id": f"{BASE}/#org"},
        "mainEntityOfPage": f"{BASE}/",
        "inLanguage": "en",
    }
    faq = {
        "@context": "https://schema.org",
        "@type": "FAQPage",
        "mainEntity": [
            {"@type": "Question", "name": question,
             "acceptedAnswer": {"@type": "Answer", "text": unescape(re.sub(r"<[^>]+>", "", answer))}}
            for question, answer in [
                ("What can I see for free?", f"{FREE_STRONG} {FREE_RESULT}"),
                ("What if it doesn’t work for me?", REFUND_ANSWER),
                *COMMON_QUESTIONS,
            ]
        ],
    }
    return "\n".join('<script type="application/ld+json">' + json.dumps(block).replace("<", r"\u003c")
                     + "</script>" for block in (entity, webpage, faq))


def build() -> Path:
    social = f"{BASE}/og.png?v={site.OG_VERSION}"
    html = f"""<!DOCTYPE html>
<html lang="en" class="check-engine-page">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
{site.BING_SITE_VERIFICATION}
<meta name="referrer" content="strict-origin-when-cross-origin">
<title>{TITLE}</title>
<meta name="description" content="{DESCRIPTION}">
<meta name="theme-color" content="#ffffff">
<meta name="color-scheme" content="light">
<meta name="build-id" content="__BUILD_ID__">
<link rel="canonical" href="{BASE}/">
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/favicon-192.png" type="image/png" sizes="192x192">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
{site.SITE_STYLE}
<noscript><style>.check-engine-page .send :is(.mail-label,svg){{display:none}}</style></noscript>
<meta property="og:type" content="website">
<meta property="og:title" content="{HEADLINE}">
<meta property="og:description" content="{DESCRIPTION}">
<meta property="og:url" content="{BASE}/">
<meta property="og:site_name" content="Check Engine SEO">
<meta property="og:image" content="{social}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{HEADLINE}">
<meta name="twitter:description" content="{DESCRIPTION}">
<meta name="twitter:image" content="{social}">
{PLATFORM_JS}
{structured_data()}
{checkout_tag(site.OFFER)}{site.WIDGETS}{site.EVENTS}{site.META_PIXEL}</head>
<body>
{sale_bar()}{site.NAV}{site.OFFER_GUARD}<main id="main">
{body()}</main>
{guide_row()}{footer()}{site.PHONE_DOWNLOAD_JS}
<script>
{site.PHONE_LINK_JS}
</script>
{HOME_JS}
<script>
{site.LANDING_SOURCE_JS}
</script>
{site.BUY_ATTRIBUTION_JS}
</body>
</html>
"""
    return site._write_page([], "index.html", html)


if __name__ == "__main__":
    print(build())
