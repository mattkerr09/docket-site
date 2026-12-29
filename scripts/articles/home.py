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
modified = "2026-12-28"  # the name verify_datelines.py looks for
MODIFIED = modified
HERO = json.loads((DATA / "hero-recording.json").read_text(encoding="utf-8"))
DEMO = json.loads((DATA / "demo-recording.json").read_text(encoding="utf-8"))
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
SITEBULB_URL = "https://sitebulb.com/pricing/"
AHREFS_URL = "https://ahrefs.com/pricing"
SEMRUSH_URL = "https://www.semrush.com/pricing/"
AGENCY_URL = "https://ahrefs.com/blog/seo-pricing/"
# name, what it is, price, cheapest dollars a month
RIVAL_PRICES = (
    ("Sitebulb", "Desktop app", "$18 or $42 a month", 18),
    ("Ahrefs", "Lite to Advanced, with Site Audit", "$129 to $449 a month", 129),
    ("Semrush", "SEO to Advanced, with Site Audit", "$139 to $549 a month", 139),
    ("SEO agency", "Average of the agencies Ahrefs polled", "$3,209 a month", 3209),
)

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


def faq_items() -> str:
    rename = ("Is Check Engine the same product as Docket SEO?", "Yes. Same product, new name.")
    return "\n".join(f"            <details><summary>{question}</summary><p>{answer}</p></details>"
                     for question, answer in [*FAQ, rename])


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
    '<a class="button send" data-ev="Send Mac Link" data-ev-button="phone-card" data-phone-send href="/download/">'
    '<svg width="19" height="19" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.6" '
    'aria-hidden="true"><rect x="1.5" y="3.5" width="17" height="13" rx="1.5"/><path d="m2 5 8 6 8-6"/></svg>'
    '<span class="mail-label">Send me the link</span><noscript>Get the app link</noscript></a>'
)
SHARE = (
    '<a class="button send" data-send-mac-link href="/download/">'
    '<span class="mail-label">Send me the link</span><noscript>Get the app link</noscript></a>'
)


def installer(source: str, target: str, label: str, *, button: bool = False) -> str:
    if not target:
        return ""
    platforms = {DMG: "Mac (Apple silicon)", INTEL_DMG: "Intel Mac", WIN_SETUP: "Windows"}
    url = escape(site.download_url(source, to=target), quote=True)
    classes = ' class="button windows"' if button else ""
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
            <summary class="button">{DOWNLOAD_ICON}Download for Mac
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
    return "\n          ".join((
        desktop_downloads("home-try-free", "home-try-free-intel", "home-hero-win"),
        SEND,
        buy("home-phone-line", "link buy buy-btn mobile-buy"),
        buy("home-hero", "link buy buy-btn desktop-buy"),
    ))


def closing_actions() -> str:
    return "\n        ".join((
        desktop_downloads("home-after-faq", "home-after-faq-intel", "home-after-faq-win"),
        SHARE,
        buy("home-closer", "link buy buy-btn"),
    ))


def body() -> str:
    return rf"""<div class="hero-background">
  <section class="wrap hero" aria-labelledby="home-title">
    <div class="intro">
      <h1 id="home-title">See what to fix first<br> on your website.</h1>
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
          <div class="actions">
            {hero_actions()}
          </div>
          {offer_line(countdown=True)}
          <p class="small license-line">One payment covers every fix on all your sites.</p>
        </div>
      </div>
    </div>

    <figure class="ticket">
      <svg class="gauge" viewBox="0 0 200 200" aria-hidden="true"><circle class="dial" cx="100" cy="100" r="94"/><path class="low" d="M37.3 136.2A72.4 72.4 0 0 1 63.8 37.3"/><path class="mid" d="M63.8 37.3A72.4 72.4 0 0 1 136.2 37.3"/><path class="high" d="M136.2 37.3A72.4 72.4 0 0 1 162.7 136.2"/><g class="ticks"><path d="M100 14v20" transform="rotate(-120 100 100)"/><path d="M100 14v12" transform="rotate(-108 100 100)"/><path d="M100 14v12" transform="rotate(-96 100 100)"/><path d="M100 14v12" transform="rotate(-84 100 100)"/><path d="M100 14v12" transform="rotate(-72 100 100)"/><path d="M100 14v20" transform="rotate(-60 100 100)"/><path d="M100 14v12" transform="rotate(-48 100 100)"/><path d="M100 14v12" transform="rotate(-36 100 100)"/><path d="M100 14v12" transform="rotate(-24 100 100)"/><path d="M100 14v12" transform="rotate(-12 100 100)"/><path d="M100 14v20" transform="rotate(0 100 100)"/><path d="M100 14v12" transform="rotate(12 100 100)"/><path d="M100 14v12" transform="rotate(24 100 100)"/><path d="M100 14v12" transform="rotate(36 100 100)"/><path d="M100 14v12" transform="rotate(48 100 100)"/><path d="M100 14v20" transform="rotate(60 100 100)"/><path d="M100 14v12" transform="rotate(72 100 100)"/><path d="M100 14v12" transform="rotate(84 100 100)"/><path d="M100 14v12" transform="rotate(96 100 100)"/><path d="M100 14v12" transform="rotate(108 100 100)"/><path d="M100 14v20" transform="rotate(120 100 100)"/></g><path class="needle" d="M97 104 100 34l3 70Z"/><circle class="hub" cx="100" cy="100" r="9"/><text x="100" y="152">FIX FIRST</text></svg>
      <figcaption class="ticket-head">
        <span class="label tag">Top problem</span>
        <strong>Our company site</strong>
        <span class="label">From the free app</span>
      </figcaption>
      <picture class="finding">
        <source media="(max-width:1160px)" srcset="/assets/home-result-phone.webp" width="1074" height="1314">
        <img src="/assets/home-result-fix.webp" width="1144" height="724" fetchpriority="high"
          decoding="async" alt="Check Engine found no phone number on our site. High priority, estimated effort of minutes. Put the phone number in the header as a tappable tel: link and repeat it on the contact page.">
      </picture>
      <div class="tear">
        <a class="link" href="/assets/docket-sample-report.pdf" data-ev="Sample report" data-ev-button="home-hero">See a client report (PDF)
          <svg width="18" height="18" viewBox="0 0 20 20" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true"><path d="M4 16 16 4M4 4h12v12"/></svg>
        </a>
        <span class="small">You can charge clients for audits.</span>
      </div>
    </figure>
  </section>
</div>
<div class="lights">
  <ul class="wrap">
    <li><strong>25 pages</strong> checked here, free</li>
    <li><strong>1 payment</strong> every fix, on all your sites</li>
    <li><strong>30 days</strong> to change your mind</li>
  </ul>
</div>

  <div class="sheet">
    <div class="wrap">
      <section class="entry" id="watch" aria-labelledby="evidence">
        <div class="columns">
          <div class="copy">
            <h2 id="evidence">Why fix the phone number first?</h2>
            <p>Our company site earned a high score. But the app found no phone number anywhere on it.</p>
            <p>Check Engine weighs the impact of each problem against the work it takes to fix. A missing phone number can cost a business calls. Adding a tap-to-call link takes minutes.</p>
            <p>The free app showed us how to fix it. Pro gives you every other fix, in order, and lists the affected pages. Each fix comes with a time estimate.</p>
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
            <figcaption class="small" id="recording-note">We ran Check Engine on {DEMO_SITE} on {DEMO_DATE}. Watch the app read the pages, give the site a score and open a fix with code to paste. We sped up the crawl.</figcaption>
          </figure>
        </div>
      </section>

      <section class="entry" id="compare" aria-labelledby="elsewhere">
        <div class="columns">
          <div class="copy">
            <h2 id="elsewhere">What does an SEO audit cost elsewhere?</h2>
            <p>These tools charge by the month or the year. You pay for Check Engine once and use it on all your sites.</p>
            <p>An agency’s fee covers the work itself. Check Engine gives you the fixes in order, so you or your developer can make them.</p>
          </div>
          <div>
          {price_table()}
          <p class="small price-notes">We read these prices on {PRICES_READ}: <a href="{SITEBULB_URL}" rel="nofollow noopener">Sitebulb</a>, <a href="{AHREFS_URL}" rel="nofollow noopener">Ahrefs</a>, <a href="{SEMRUSH_URL}" rel="nofollow noopener">Semrush</a> and <a href="{AGENCY_URL}" rel="nofollow noopener">Ahrefs’ poll of 439 people on SEO prices</a>, updated <time datetime="2024-08-15">August 15, 2024</time>. The last column is 12 months at the lowest price in each row. The three tools cost less if you pay by the year. Semrush and Ahrefs plans also track keywords and rankings. Ahrefs has a $29 Starter plan too, and free audits for sites you verify you own.</p>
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
            <p class="small">Screaming Frog also lets you switch agent and follow that agent’s robots.txt directives. Checked against the <a href="https://www.screamingfrog.co.uk/seo-spider/user-guide/configuration/#robots-txt" rel="nofollow noopener">Screaming Frog user guide</a> on 21 November 2026.</p>
          </details>
          <p class="small comparison-links">
            <span>Compare Check Engine with</span>
            <a href="/vs/screaming-frog-alternative/">Screaming Frog</a>
            <a href="/vs/sitebulb-alternative/">Sitebulb</a>
            <a href="/vs/semrush-site-audit-alternative/">Semrush</a>
            <a href="/vs/ahrefs-site-audit-alternative/">Ahrefs</a>
            <a href="/best/screaming-frog-alternatives/">List of alternatives</a>
          </p>
      </section>

      <section class="entry" id="ai-check" aria-labelledby="ai-read">
        <div class="columns">
          <div class="copy">
            <h2 id="ai-read">Can ChatGPT, Claude and Perplexity read your site?</h2>
            <p>If your robots.txt blocks their search crawlers, your pages can go missing from their answers. Check your site here, free.</p>
            <p>We measured 98 major sites on August 6, 2026. <a href="/index/">26% block at least one AI search crawler.</a></p>
          </div>
          <div>
{hero_check_block()}
          </div>
        </div>
        <div class="columns more-checks">
          <div class="copy">
            <h3 id="more-checks">What else can I check?</h3>
            <p>Check Engine runs <a href="/checks/">{N_CHECKS} checks</a> across SEO, content, speed and more.</p>
          </div>
          <div class="pro-features">
            <p><strong>AI crawler access.</strong> The app also checks what your server returns to crawlers from ChatGPT Search, Claude and Perplexity. A firewall can block a crawler that your robots.txt allows. <a href="/tools/ai-crawler-checker/" data-ev="Free check" data-ev-button="home-ai-check">See every AI crawler.</a></p>
            <p><a href="/ai-assistants/">Also inside ChatGPT: check any page from a chat.</a></p>
            <p>A free Check Engine SEO connector for Claude and ChatGPT checks one page at a time, with nothing to install.</p>
            <p><strong>Scheduled re-audits.</strong> Run them while Check Engine is open and your computer is awake.</p>
            <p><strong>Accessibility checks with Pro.</strong> It finds common accessibility faults on a website and saves them as a PDF report. It finds faults, it does not certify that a site meets a law.</p>
            {buy("home-after-robots", "link buy")}
          </div>
        </div>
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
              <dt>Mac</dt>
              <dd>{MACOS} or later, {DMG_SIZE}. Choose the download for your chip.
                <div>
                  {installer('home-free-block', DMG, 'Apple silicon')}
                  {installer('home-free-block-intel', INTEL_DMG, 'Intel Mac')}
                </div>
                <p class="small">Apple has notarized the app.</p>
              </dd>
              <dt>Windows</dt>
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

      <section class="entry" aria-labelledby="free">
        <div class="columns">
          <div class="copy">
            <h2 id="free">What can I see for free?</h2>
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

      <section class="entry" id="client-reports" aria-labelledby="cost">
        <div>
          <div class="columns">
            <div class="copy">
              <h2 id="cost">One license for all your sites</h2>
              <p>Pay once for Pro. Audit any number of sites, any time. There’s no subscription or fee per page.</p>
              <p>{LICENSE_TERMS}</p>
            </div>
            <div class="price" id="buy" data-kc-cta>
              {offer_line()}
              {buy("home-after-compare", "button")}
              <p class="small">Prices are in US dollars. Dodo Payments shows your currency and any local tax at checkout. Your key arrives with your email receipt, usually in about a minute.</p>
              <p class="small owner-note">Already own one of our apps? 25% off your second: its thank-you page shows your code, good for 60 days. During a sale you pay whichever price is lower.</p>
            </div>
          </div>
          <div class="proof">
            <div>
              <h3>What you can send a client</h3>
              <p>You can charge for audits. The PDF includes the score, the ordered fixes and a page explaining what the audit covered and what it couldn’t measure. Here’s the report from our agency site, builtbykerr.com, on December 24, 2026.</p>
              <a class="link" href="/assets/docket-sample-report.pdf" data-ev="Sample report" data-ev-button="home-actual-report">Read the whole report (PDF)</a>
            </div>
            <img src="/assets/sample-report-cover.webp" width="1280" height="998" loading="lazy" decoding="async" alt="First page of our agency report with the Kerr &amp; Company name above the score and the findings grouped by severity.">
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
          <div class="questions">
{faq_items()}
          </div>
        </div>
      </section>
    </div>
  </div>
  <section class="wrap close" aria-labelledby="start">
    <h2 id="start">Try the free audit on your own site.</h2>
    <div data-kc-cta>
      {offer_line()}
      <p class="small">For {site.PLATFORMS}.</p>
      <div class="actions">
        {closing_actions()}
      </div>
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
                *FAQ,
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
