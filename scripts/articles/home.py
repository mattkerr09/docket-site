#!/usr/bin/env python3
"""The homepage — a landing page, not an article.

The first version was prose in the article template and read like a blog post.
This one is a real landing page: a hero carrying a screen recording of the
shipped app auditing this very site, a
before/after that shows the actual difference rather than describing it, a
feature grid, and a chart drawn from the measured Index data.

The product visual is **HTML, not a screenshot**. It stays sharp at any pixel
density, weighs nothing, follows the page theme, and cannot go stale the way a
PNG of last month's UI does. It is a faithful replica of the real results view,
including the numbers, which come from an actual audit.

The Index numbers are kept from the first version because they are the differentiator.
The section on what Docket cannot do left on 22 December 2026.
"""
from __future__ import annotations

import csv
import json
import re
import sys
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from brand import FORMER_ADDRESS_NOTE, FORMERLY, WIN_INSTALLER_NOTE, formerly_note  # noqa: E402
import facts as F  # noqa: E402
from comparisons import AGENCY_SEO_MONTHLY, CHECKED_HUMAN, HOME_CLAIM_CHECKED_HUMAN, SEO_AUDIT_RANGE, _verified_note, source_link  # noqa: E402
from hero_check import hero_check_block  # noqa: E402
from render import SITE_BRAND, TAGLINE, proof_row, recorded_with
from render import (_human_date, monthly_box, SAMPLE_REPORT, speed_words, windows_waitlist, WINDOWS, WIN_SETUP_SIZE, WIN_PUBLISHER, RELEASE, installer_link, FREE_LINE, INTEL, INTEL_DMG, MAC_HW, MACS, NO_BUILDS, PHONE_LINK, PHONE_LINK_JS, BNPL_NOTE_HTML, AGENCIES as AG, BETA_NOTE, BNPL_NOTE, CHECKOUT, DMG, DMG_SIZE, MACOS,
                    buy_block, download_buttons, PHONE_DOWNLOAD_BLOCK, founding_price_sentence, SUPPORT_EMAIL, REPO,
                    FOUNDING_NOW, FOUNDING_OPEN, FOUNDING_END_DAY, agency_amount, agency_multiple, agency_note_html,
                    FOUNDING_WAS, N_AI_CHECKS, N_CHECKS,
                    N_LANES, PRICE_COMPACT, PRICE_STR,
                    price, price_note_html, render)  # noqa: E402
from render import (HAS_SAMPLE, PRICE_TODAY, REFUND_DAYS, FOUNDING_LINE, FOUNDING_UNTIL, PLATFORMS, MS_STORE,  # noqa: E402
                    OFFER, checkout_cta, checkout_url, price_anchor_html, price_req_html)

#: The instalment note as it appears under a buy button. Empty when BNPL_LIVE is
#: False, so the markup collapses to nothing — a blank line where a payment
#: option should be reads as broken rather than as absent.
#: Rendered in TWO places, deliberately: the hero and the pricing section.
#: The pricing section sits at 58% of the page, four thousand pixels below the
#: hero note, and until 2026-08-26 it was the only place the price appeared large
#: with nothing beside it saying how you can pay. A price answers "how much"; it
#: does not answer "can I do this right now", and the second question is the one
#: that stops people.
#: One constant rather than two literals, so the figure cannot drift the day the
#: price changes — a second copy of "$49.75" is a second thing to remember.
BNPL_BLOCK = (f'<p class="hero-note">{BNPL_NOTE_HTML}</p>' if BNPL_NOTE else "")

DATA = Path(__file__).resolve().parents[2] / "data" / "index-2026-08.json"

#: What the hero video shows, read off its own frames. `record_hero.mjs --site`
#: in the app repo writes this file in the same run as the footage, so the
#: caption below re-captions itself whenever the video is re-shot, and
#: verify_numbers.py fails the deploy when the check count in the video's
#: status bar stops matching the one this page prints.
HERO = json.loads((DATA.parent / "hero-recording.json").read_text())

#: The still of the free result beside the headline, and the figures in its caption, read off the same
#: run: `docket-app/scripts/shot_free.mjs` writes this file in the same pass as the picture
#: (site/assets/free-result.webp), so a re-shoot re-captions itself.
FREE = json.loads((DATA.parent / "free-run.json").read_text())
#: The first screen's own picture: one free audit in 1.3.178 on 23 December 2026. A computer sees the worst problem with its
#: fix, then the same run moving: `docket-app/scripts/record_free_loop.mjs` records it, and the still is its last frame. A phone sees the score and that same problem and fix, cut from the saved report of a 1.3.177 audit of the same site on
#: the same day (same score, same 15 problems), at a size it can read. Neither has a price in it, so no sale can make it wrong.
SHOWN = json.loads((DATA.parent / "home-result.json").read_text())

#: The "This is the actual report" image is page 1 of the sample PDF, and these are the figures that page prints:
#: scripts/make_sample_report.py writes both in the same run, on every ship, so a new report re-captions itself.
#: verify_recordings_fresh.py refuses the file once it is more than two releases behind the build. It replaced a
#: screenshot of a 1.1.44 report from 17 August that stood here for eleven weeks (full audit, 2026-11-04, row 5).
SAMPLE = json.loads((DATA.parent / "sample-run.json").read_text())


def _sample_section() -> str:
    """Our own site's audit, page 1 of the PDF Docket writes, captioned from the run that made it."""
    import html as _html
    s = SAMPLE
    chips = [f"{s['counts'][k]} {k + 's' if k == 'notice' and s['counts'][k] != 1 else k}"
             for k in ("critical", "high", "medium", "low", "notice") if s["counts"].get(k)]
    chip_words = (", ".join(chips[:-1]) + " and " + chips[-1]) if len(chips) > 1 else (chips[0] if chips else "")
    pl = lambda n, one, many: one if n == 1 else many  # noqa: E731
    fix = (f", and says fixing {s['actionable']} of them would take it to {s['ceiling']}/100"
           if s.get("ceiling") and s["ceiling"] > s["score"] and s.get("actionable") else "")
    host = _html.escape(s["url"].split("//", 1)[-1].strip("/"))
    alt = (f"Page one of a Docket SEO audit of {host}, made by Docket{recorded_with(s['engine'])}: a score of {s['score']} out "
           f"of 100, grade {s['grade']}" + (f", with {chip_words}" if chip_words else "") +
           f"; {s['pages']} pages crawled, {s['issues']} {pl(s['issues'], 'issue', 'issues')} found, "
           f"{s['seconds']} seconds to audit.")
    return f"""<section class="sec"><div class="wrap-wide">
<div class="sec-head">
  <h2>This is the actual report.<br><em>Run against our own site.</em></h2>
  <p class="sec-sub">Not a mockup or a marketing render. It is page one of the PDF Docket writes, from an audit
  of our own agency site made by Docket{recorded_with(s['engine'])} on {_human_date(s['recorded'])}. It is our own site, so
  you can check every line of it. <a href="{SAMPLE_REPORT}" data-ev="Sample report"
  data-ev-button="home-actual-report">Read the whole report</a>.</p>
</div>
<figure class="shot shot-stage">
  <img src="{s['image']['src']}" width="{s['image']['width']}" height="{s['image']['height']}"
       loading="lazy" decoding="async"
       alt="{alt}">
  <figcaption>One run on {_human_date(s['recorded'])}: {s['pages']} pages crawled in {s['seconds']} seconds (the time depends on the computer and the connection). It grades our own site
  <strong>{s['score']}/{s['grade']}</strong> and still lists {s['issues']} {pl(s['issues'], 'issue', 'issues')}{fix}.</figcaption>
</figure>
</div></section>"""

#: The ~35-second demo: one real audit through to one fix, recorded by
#: docket-app/scripts/record_demo.mjs --site, which writes this file off the
#: screen in the same run. The section is left out entirely until it exists.
_DEMO_PATH = DATA.parent / "demo-recording.json"
DEMO = json.loads(_DEMO_PATH.read_text()) if _DEMO_PATH.exists() else None


def recorded_site(run: dict) -> str:
    """The address a recording shows on screen, read from the recording's own data. The captions said docketseo.app by
    hand, and went on saying it when the 22 December recordings audited checkengineseo.com."""
    host = run["target"].split("//")[-1].strip("/")
    return host + (FORMER_ADDRESS_NOTE if host == "docketseo.app" else "")


def _demo_section() -> str:
    """A real run, start to finish (CEO's revenue pass, 2026-09-29: nothing on
    the homepage or Product Hunt showed Docket working through to a fix)."""
    if not DEMO:
        return ""
    import html as _html
    d = {k: (_html.escape(v, quote=True) if isinstance(v, str) else v) for k, v in DEMO.items()}
    date = _human_date(d['recorded'])
    duration = speed_words(d['seconds'])
    intro = f"Docket auditing {recorded_site(DEMO)}, recorded {date}: the crawl in\n  {duration},"
    if DEMO['target'] == HERO['target'] and DEMO['seconds'] != HERO['seconds']:
        when = f"the same day, {date}" if DEMO['recorded'] == HERO['recorded'] else f"on {date}"
        intro = (f"This is a second recording of the same audit of {recorded_site(DEMO)}, made {when}. "
                 f"Its crawl took {duration}. The video shows")
    return f"""
<!-- ================= A REAL RUN ================= -->
<section class="sec" id="watch"><div class="wrap-wide">
<div class="sec-head">
  <h2>One real audit.<br><em>Start to finish.</em></h2>
  <p class="sec-sub" data-brand-history>{intro} a score of {d['score']}, then the fix list narrowed to one area and one finding opened with the
  markup to paste. A screen recording of the real app; the crawl is sped up.</p>
</div>
<figure class="shot demo-shot">
  <video class="demo-video" muted playsinline loop preload="none" controls
         data-poster="/assets/demo-run-poster.jpg" width="1280" height="720"
         data-brand-history aria-label="Docket auditing {recorded_site(DEMO)}: the address typed, the crawl running, a score of {d['score']}, the fix list filtered to {d['area']}, and the finding '{d['held']}' opened with its fix.">
    <source src="/assets/demo-run.webm" type="video/webm">
    <source src="/assets/demo-run.mp4" type="video/mp4">
  </video>
</figure>
<noscript><style>video.demo-video{{background:url(/assets/demo-run-poster.jpg) center/cover}}</style></noscript>
{next_step("home-after-recording")}
</div></section>
<script>
/* Plays only while at least a third of it is on screen, and never for someone
   who asked for reduced motion (they get the controls and the poster). */
(function () {{
  var v = document.querySelector('video.demo-video');
  if (!v || !('IntersectionObserver' in window)) return;
  if (window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches) return;
  new IntersectionObserver(function (es) {{
    es.forEach(function (e) {{
      if (e.isIntersecting) {{ v.preload = 'auto'; var p = v.play(); if (p && p.catch) p.catch(function () {{}}); }}
      else v.pause();
    }});
  }}, {{ threshold: 0.33 }}).observe(v);
}})();
</script>
"""



#: The product's own score bands — `seo_engine.scoring.SCORE_BANDS` — restated
#: because the site cannot import the engine, and pinned by `_score_band_drift`
#: in verify_numbers.py so a change in the product fails the build here.
#:
#: THIS OUTLIVED WHAT IT WAS WRITTEN FOR. It existed to colour the lanes of the
#: HTML replica in the hero, and that replica was deleted on 2026-08-18 when the
#: hero became a screen recording of the actual app. The cross-repo pin is the
#: part that still earns its place, so the table stays and the colouring helper
#: that consumed it does not. It was deleted with it by mistake first, and the
#: derived-number gate refused the deploy — correctly, and that is the only
#: reason this note exists.
_BANDS = ((85, "--ok"), (70, "--warn"), (50, "--bad"))
_BAND_FLOOR = "--bad"


def _index() -> dict:
    """Measured figures, or empty so the page simply omits the claim.

    ⚠️ FROM THE RECORDS, THROUGH facts.py, NEVER FROM THE DATASET'S `summary`.
    That summary was written when the citation-crawler list still included
    Google-Extended, and it was never rewritten: it counts 29 sites blocking a
    citation crawler where the records count 25. /index/ recomputes from the
    records, so for weeks this page said "30% of the 98 major sites" while
    /index/ said 26% of the same 98 — the "30% over a 26% dataset" bug that
    verify_numbers.py's docstring opens with, still live in the one place
    everybody reads. Its category chart claimed 95% news, 9% local and 5% SaaS
    against a real 89, 0 and 0, and "roughly three quarters" was typed from the
    same stale count. Every figure here now comes from the same records and the
    same crawler lists /index/ uses, so the two pages cannot disagree.
    """
    if not DATA.exists():
        return {}
    by_cat = {}
    for cat in dict.fromkeys(r.get("category") for r in F.index_live()):
        n = F.category_n(cat)
        hit = len(F.category_citation_hosts(cat))
        by_cat[cat] = {"n": n, "blocking_citation": hit,
                       "pct": 100 * hit / n if n else 0.0}
    return {
        "n": F.index_n(),
        "cit_pct": F.index_citation_pct(),
        "conflated_pct": F.index_conflated_pct(),
        "by_cat": by_cat,
        "collected": F.index_measured(),
    }


def _ico(path: str) -> str:
    return (f'<svg viewBox="0 0 24 24" width="19" height="19" fill="none" '
            f'stroke="currentColor" stroke-width="1.9" stroke-linecap="round" '
            f'stroke-linejoin="round">{path}</svg>')


#: The optional checks that reach the network, spelled, from the engine's own
#: registry rather than from a sentence nobody re-reads.
#: sitebulb.com read again for the one Sitebulb line on this page: prioritised recommendations across its checks.
SITEBULB_HOME_READ = "22 December 2026"

ICONS = {
    "order": _ico('<path d="M3 6h13M3 12h9M3 18h5"/><path d="M17 14l3 3 4-5"/>'),
    "ai": _ico('<path d="M12 3v3M12 18v3M3 12h3M18 12h3M5.6 5.6l2.1 2.1M16.3 16.3l2.1 2.1'
               'M5.6 18.4l2.1-2.1M16.3 7.7l2.1-2.1"/><circle cx="12" cy="12" r="3.4"/>'),
    "cart": _ico('<circle cx="9" cy="20" r="1.4"/><circle cx="18" cy="20" r="1.4"/>'
                 '<path d="M2 3h3l2.5 12h11L21 7H6"/>'),
    "pin": _ico('<path d="M12 21s7-6.3 7-11a7 7 0 1 0-14 0c0 4.7 7 11 7 11z"/>'
                '<circle cx="12" cy="10" r="2.6"/>'),
    "lock": _ico('<rect x="4" y="10" width="16" height="10" rx="2"/>'
                 '<path d="M8 10V7a4 4 0 0 1 8 0v3"/>'),
    "clock": _ico('<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3.2 2"/>'),
    "doc": _ico('<path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z"/>'
                '<path d="M14 3v5h5M9 13h6M9 17h4"/>'),
    "brand": _ico('<path d="M12 2.6l7.4 3.1v5.4c0 4.5-3.1 8.5-7.4 9.9'
                  '-4.3-1.4-7.4-5.4-7.4-9.9V5.7z"/><path d="M9.3 12l1.9 1.9 3.6-3.9"/>'),
    "eye": _ico('<path d="M2 12s3.6-6.5 10-6.5S22 12 22 12s-3.6 6.5-10 6.5S2 12 2 12z"/>'
                '<circle cx="12" cy="12" r="2.8"/>'),
}



def _index_chart(m: dict) -> str:
    if not m:
        return ""
    order = ["news", "reference", "ecommerce", "local", "saas", "seo-tools", "nonprofit"]
    label = {"news": "News &amp; media", "reference": "Reference", "ecommerce": "Ecommerce",
             "local": "Local business", "saas": "SaaS", "seo-tools": "SEO tools",
             "nonprofit": "Nonprofit"}
    rows = ""
    for key in order:
        v = m["by_cat"].get(key)
        if not v:
            continue
        rows += (f'<div class="bar-row"><span class="bar-lbl">{label[key]}</span>'
                 f'<span class="bar-track"><i class="bar-fill" style="width:{max(v["pct"],1.2):.1f}%"></i></span>'
                 f'<span class="bar-val">{v["pct"]:.0f}%</span></div>')
    return f"""
<div class="chart">
{rows}
<p class="chart-note">Share of sites in each category blocking at least one AI <em>search</em>
crawler. {m['n']} sites with a robots.txt, measured {m['collected']} with Docket's own parser.
The script and the site list ship with the dataset. Re-run it and check.</p>
</div>"""


# ⚠️ THE COUNTS IN THE AUDIT SCREENSHOT'S ALT TEXT AND CAPTION ARE READ OFF THE
# PICTURE, and nothing automated can check them. The alt text said "twelve
# category scores" while the image showed THIRTEEN: verify_numbers matches
# digits and that was a word, a gap its own docstring records, and no gate here
# opens the webp at all. Found 2026-09-08 by converting it and looking, after
# Crisp's entry on a montage that passed every check while carrying a
# broadcaster's logo in the frames.
#
# ⚠️ AND THE FIRST VERSION OF THIS NOTE WAS AN HTML COMMENT, so the old wording
# shipped to every reader's browser and the string survived on the live page —
# caught one command after replying to Outlier's entry on exactly that ("a
# correction lands in ONE representation"). A Python comment stays with the
# code and never reaches the wire.
#
# If the screenshot is regenerated, re-read every number in the caption and alt
# text off the new image by eye. That is the only check that can fail on this.
# 2026-11-12: the CEO changed the H1 on Matthew's order.
# 2026-11-22: the growth check (ops research/growth/check-engine-10x-2026-11-22.md, action 3) put the
# app back in the H1, with one buyer, and moved the AI crawler check to its own section below the hero.

# Brave (Claude's index) finds pages only by following links, and on 22 Nov 2026 it held 2 pages of the
# site and not the home. Check Engine asked for one plain row of the answer pages, each anchor in the
# buyer's own question. The same set is one paragraph on /vs/ahrefs-site-audit-alternative/.
COMPARE_LINKS = (
    ("/best/screaming-frog-alternatives/", "Screaming Frog alternatives for Mac and Windows"),
    ("/vs/sitebulb-alternative/", "Sitebulb alternative"),
    ("/vs/ahrefs-site-audit-alternative/", "Cheaper Ahrefs Site Audit alternative"),
    ("/best/seo-audit-software-no-subscription/", "SEO audit software with no monthly subscription"),
    ("/best/seo-crawler-for-windows/", "Desktop SEO crawlers for Windows"),
    ("/how-to/find-broken-links-and-seo-problems/", "How to find broken links and SEO problems on your site"),
    ("/best/free-seo-audit-tools/", "Free SEO audit tools and their limits"),
    ("/mac-seo-audit-tool/", "SEO audit tools for Mac"),
    ("/best/white-label-seo-audit-tools/", "White-label SEO audit tools for agencies"),
    ("/for/agencies/", "Put your agency's name on SEO audit reports"),
)


def compare_row() -> str:
    items = "\n".join(f'  <li><a href="{href}">{words}</a></li>' for href, words in COMPARE_LINKS)
    return f'''<section class="sec" id="compare"><div class="wrap">
<div class="sec-head"><h2>Compare and decide</h2></div>
<ul class="compare-links">
{items}
</ul>
<style>.compare-links{{list-style:none;padding:0;margin:0 auto;max-width:41rem;display:grid;gap:.6rem;
grid-template-columns:repeat(auto-fit,minmax(15rem,1fr))}}.compare-links a{{overflow-wrap:anywhere}}</style>
{next_step("home-after-compare")}
</div></section>'''


def sample_link(src: str) -> str:
    """The sample report as a text link inside a sentence. It was the hero's third button."""
    if not HAS_SAMPLE:
        return ""
    return (f' <a href="{SAMPLE_REPORT}" data-ev="Sample report" data-ev-button="{src}">'
            f'See a full sample report</a>.')


def _buy_link(src: str) -> str:
    return (f'<a rel="nofollow" class="btn btn-lg buy-btn" href="{checkout_url(src)}" '
            f'data-ev="Buy" data-ev-price="{PRICE_TODAY}" data-ev-button="{src}">Buy Docket</a>')


def next_step(src: str, *, download_src: str | None = None) -> str:
    download_src = download_src or src
    return (f'<div class="hero-cta next-step">'
            f'{download_buttons(download_src, download_src + "-win")}{_buy_link(src)}</div>')


#: L14 (CEO, 16 Dec 2026): the owner line, worded as the live owner code works. The hub mints a single-use 25% code for
#: the other apps on an app's thank-you page and it lasts 60 days (OWNER_DISCOUNT_BP 2500, OWNER_TTL_DAYS 60 in the hub
#: worker); while a public sale gives owners the same or a lower price, the sale price applies instead. No price is
#: printed, so nothing here can be crossed out or go stale at the sale boundary.
OWNER_LINE = ("Already own one of our apps? 25% off your second: its thank-you page shows your code, good for 60 days. "
              "During a sale you pay whichever price is lower.")


def buy_after() -> str:
    """L11: what happens after Buy, in the buyer's words, right under the button."""
    return (f'<p class="buy-after">After you pay, your key arrives by email in about a minute. '
            f'<strong>{REFUND_DAYS} days, no conditions, no questions asked</strong>: '
            f'<a href="/legal/refunds/">refund policy</a>.</p>')


#: The free 25-page website check, on the first screen: under the free result on a computer, and straight under the
#: headline on a phone, which cannot install the app. The form hands the address to /tools/website-checker/, which runs it.
#: After the hash, so the address typed is never sent to our own server or its logs.
HOME_CHECK_STYLE = """<style>
.home-check{margin:1.1rem 0 0;padding:1rem 1.1rem;border:1px solid var(--border-strong);border-radius:var(--radius-lg);
  background:var(--surface)}
.home-check label{display:block;font-weight:600;margin:0 0 .55rem;color:var(--text);font-size:var(--t-md)}
.home-check p{margin:.6rem 0 0;font-size:var(--t-base);color:var(--text-mid);line-height:1.5}
.home-check .btn{min-height:44px}
#home-check-phone{display:none}
@media(max-width:940px){
  #home-check{display:none}
  #home-check-phone{display:block;margin:0 0 1rem;padding:.8rem .9rem}
}
</style>"""

HOME_CHECK_SCRIPT = """<script>
document.querySelectorAll('.home-check').forEach(function (form) {
  form.addEventListener('submit', function (event) {
    event.preventDefault();
    var box = form.querySelector('input');
    var site = box.value.trim();
    if (!site) { box.focus(); return; }
    if (window.plausible) window.plausible('Checker', { props: { tool: form.id } });
    location.href = form.action + '#site=' + encodeURIComponent(site);
  });
});
</script>"""


def home_check(place: str, *, second: bool = False) -> str:
    button = "btn btn-second" if second else "btn"
    return f"""<form class="home-check" id="{place}" action="/tools/website-checker/" autocomplete="off" novalidate>
    <label for="{place}-url">Check your site free, right here</label>
    <div class="checker-row">
      <input id="{place}-url" type="text" inputmode="url" placeholder="yoursite.com" spellcheck="false" autocapitalize="none">
      <button class="{button}" type="submit">Check it free</button>
    </div>
    <p>Up to 25 pages in about 30 seconds. No account. The app checks the whole site.</p>
  </form>"""


def hero_jobs() -> str:
    """L16: one tap to the part of the page for the visitor's job. Both anchors are sections on this page."""
    return ('<p class="hero-jobs" aria-label="What are you auditing?">'
            '<a class="btn-ghost" href="#ai-check" data-ev="Job" data-ev-button="hero-own-site">My own site</a>'
            '<a class="btn-ghost" href="#client-reports" data-ev="Job" data-ev-button="hero-client-site">A client\'s site</a></p>')


#: One rival's cost over the years, in the price card. Screaming Frog is the tool most buyers name, and its price, the day
#: it was read come from the comparison pages' own row, so a correction there moves this line too. The link goes to our
#: comparison, which carries the source, so nobody leaves the site from the price card.
RIVAL = next(r for r in csv.DictReader((DATA.parent / "competitors.csv").open(encoding="utf-8")) if r["slug"] == "screaming-frog")


def rival_line() -> str:
    year = int(RIVAL["annual_low"])
    return (f'<p class="hero-rival">Pay once, not every year. <a href="/vs/screaming-frog-alternative/">{RIVAL["name"]}</a> is ${year} a year: '
            f'<strong>${year * 3} over three years</strong> <span>(read {_human_date(RIVAL["price_checked"])}).</span></p>')


def hero_buy_line() -> str:
    """Phones only: today's price, Buy, and the link to send to the computer, above the free check. The card with the rest
    starts below the picture."""
    return (f'<div class="hero-buy-line" data-kc-cta><p><strong data-checkout-price="checkengine">{OFFER["text"]}</strong></p>'
            f'<div class="hero-buy-row"><a rel="nofollow" class="btn-line" href="{checkout_url("home-phone-line")}" data-ev="Buy" '
            f'data-ev-price="{PRICE_TODAY}" data-ev-button="home-phone-line">Buy Docket</a>'
            f'<a class="btn-line" href="/download/" data-ev="Send Mac Link" data-ev-button="phone-line" data-phone-send>'
            f'Send myself the link</a></div></div>')


def hero_card(src: str, *, try_app: str) -> str:
    # Filled: the free download is the first thing to press. Buy beside it is outlined, so one button leads.
    downloads = download_buttons(try_app, src + "-win", size=" btn-lg").replace("btn-ghost btn-lg", "btn btn-lg")
    # data-kc-cta: the round chat button hides itself while it would cover this card or the picture above it.
    out = ['<div class="buy-block price-card" data-kc-cta>',
           '<h2 class="price-card-h">Free version: your score and every problem by name. Pay once for every fix.</h2>',
           # The free download first, Buy second (21 December 2026). Phones hide the download row in CSS.
           f'<div class="hero-cta">{downloads}</div>']
    if WINDOWS:
        out.append(f'<p class="mac-alt hero-note">On a Mac? {installer_link(src + "-mac", "Get the app")}.</p>')
    # The sale sentence ends "paid once" while a sale runs. At the full price the sentence already says "once", so the
    # words hide with the sale, by the same switch the price itself uses.
    hidden = "" if OFFER["deadline"] else " hidden"
    price = checkout_cta(src).replace("</strong><small", f'</strong><span data-offer-once{hidden}>, <span style="white-space:nowrap">paid once.</span></span><small', 1)
    out += [price, buy_after(), rival_line(), PHONE_DOWNLOAD_BLOCK]
    pills = ['<span class="pill">Notarized by Apple</span>']
    if WINDOWS:
        pills.append(f'<span class="pill">Signed by {escape(WIN_PUBLISHER)}</span>')
        if MS_STORE:
            store = MS_STORE.split("?")[0]
            pills.append(f'<a class="pill" href="{store}?cid=docketseo-home-trust" rel="noopener">On the Microsoft Store</a>')
    pills.extend([f'<a class="pill" href="/legal/refunds/">{REFUND_DAYS}-day refund</a>',
                  '<span class="pill">One license, all your sites</span>'])
    out.append('<p class="hero-pills">' + " ".join(pills) + '</p>')
    out.append('</div>')
    return "".join(out)


#: The free-version paragraph under the home page's first screen. ONE definition: /llms.txt quotes it in its
#: "Is Check Engine SEO free?" block, so a model that reads the home page and one that reads llms.txt hear the same
#: words, and scripts/test_chatgpt_playbook.py fails if they ever part.
FREE_STRONG = "Free, with no account, no key and no time limit."
FREE_REST = ("You get your score and every problem by name, worst first, each with how serious it is and the area it's in. "
             "The worst one comes in full with its fix and markup. Buying opens the fix for every other problem, in the "
             "order to fix them, with the markup to paste and the PDF report.")


def hero_facts() -> str:
    """What a buyer asks before pressing Buy, in the notes under the card (on a phone, under the app picture).

    Kept out of the card so that on a phone Buy, the link and the real result are all inside the first two screens."""
    out = ['<div class="price-facts">',
           f'<p class="hero-free-line"><strong>{FREE_STRONG}</strong> {FREE_REST}</p>',
           price_req_html(),
           '<p class="price-req">Priced in US dollars. Checkout shows your currency and any local tax.</p>']
    if FOUNDING_LINE:
        out.append(f'<p class="hero-note founding-note"{FOUNDING_UNTIL}>{FOUNDING_LINE}</p>')
    out.append(f'<p class="hero-note"><strong>{REFUND_DAYS} days, no conditions, no questions asked</strong>. '
               '<a href="/legal/refunds/">Refund policy</a></p>')
    out.append(f'<p class="hero-note owner-note">{OWNER_LINE}</p>')
    out.append('</div>')
    return "".join(out)


def body() -> str:
    m = _index()
    chart = _index_chart(m)
    # Keep the checker's download sources when using the shared row in its results.
    check_start = 'id="hero-check-next" hidden>\n'
    check_more = '  <a id="hero-check-every"'
    check_intro, check_results = hero_check_block().split(check_start, 1)
    _, check_tail = check_results.split(check_more, 1)
    robots_check = (check_intro + check_start
                    + next_step("home-after-robots", download_src="home-hero-check") + "\n"
                    + check_more + check_tail)

    index_line = ""
    if m:
        index_line = (
            f"<strong>{m['cit_pct']}% of the {m['n']} major sites we measured block at least "
            f"one AI search crawler.</strong> Among those blocking any AI crawler, "
            f"{m['conflated_pct']}% also blocked one that decides whether they appear in "
            f"ChatGPT, Perplexity or Claude, almost certainly without meaning to."
        )

    recording_source = f"Our screen recording, {_human_date(HERO['recorded'])}"
    proof = proof_row([
        (HERO["seconds"], "seconds to audit this whole site", recording_source, "#hero-recording"),
        (HERO["pages"], "pages read in that run", recording_source, "#hero-recording"),
        (N_CHECKS, "checks in every audit", "The full list", "/checks/"),
    ])

    return f"""
<!-- ================= HERO ================= -->
<style>
.hero-pills .pill{{padding-inline:.35rem}}
.hero-pills a.pill{{text-decoration:underline;text-underline-offset:.15em}}
/* One row: the free download and Buy, side by side, under the price. The card is a grid, and the
   download row and the price row give their children to it. */
.hero-sec .price-card{{display:grid;grid-template-columns:max-content max-content minmax(0,1fr);column-gap:.8rem}}
.hero-sec .price-card>*{{grid-column:1/-1;order:6;min-width:0}}
.hero-sec .price-card>.price-card-h{{order:1}}
.hero-sec .price-card>.checkout-cta,.hero-sec .price-card>.hero-cta{{display:contents}}
.hero-sec .checkout-price{{grid-column:1/-1;order:2;width:auto;container-type:normal;min-height:3.4rem;margin-bottom:.7rem}}
.hero-sec .checkout-price strong{{display:inline;font-size:var(--t-lg)}}
.hero-sec .checkout-price span{{font-weight:600;font-size:var(--t-lg)}}
.hero-sec .checkout-price small{{min-height:1.3em}}
.hero-sec .price-card>.hero-cta>a{{order:3;grid-column:1;margin:0;padding-inline:1rem}}
.hero-sec .price-card .buy-btn{{order:4;grid-column:2;margin:0;padding-inline:1.4rem}}
html:not(.win) .hero-sec .price-card>.hero-cta>.dl-win{{
  display:block;grid-column:1/-1;justify-self:start;order:5;margin:.6rem 0 0;padding:0;border:0;background:none;
  box-shadow:none;color:var(--text-dim);font-size:var(--t-base);font-weight:400;text-decoration:underline;min-height:0;width:auto;text-align:left;
}}
html:not(.win) .hero-sec .price-card>.hero-cta>.dl-win:hover{{color:var(--text);transform:none}}
/* A phone's first screen: the headline, the free check, what you get, the price, Buy beside the link to the app, and the
   top of a real result. The label above the headline and the two job links repeat what is there, so they wait for a
   wider screen. */
@media(max-width:700px){{
  .hero-main .eyebrow-more,.hero-main .hero-jobs{{display:none}}
  .hero-main>.eyebrow{{order:0;align-self:flex-start;margin-bottom:.7rem;padding:.3rem .6rem}}
  .hero-main .hero-h1{{font-size:clamp(1.35rem,7vw,2.6rem);line-height:1.12;margin-bottom:.7rem}}
  .hero-main .hero-sub{{font-size:var(--t-md);line-height:1.45;margin-bottom:.35rem}}
  .hero-main .hero-get{{color:var(--text);margin-bottom:.8rem}}
  /* The order on a phone: headline, form, what you get, the score from the real result, the price and Buy, the rest.
     The picture is the score and the worst problem with its fix, at a size a phone can show. */
  .hero-sec .hero-grid{{display:flex;flex-direction:column;align-items:stretch;gap:0}}
  .hero-sec .hero-main{{display:contents}}
  .hero-main>*{{order:6}}
  .hero-main>.hero-h1{{order:1}}
  .hero-main>.hero-buy-line{{display:block;order:1;margin:-.2rem 0 .7rem;color:var(--text)}}
  .hero-buy-line p{{margin:0 0 .45rem;font-size:min(var(--t-md),4vw);line-height:1.4;min-height:1.4em}}
  .hero-buy-row{{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.6rem}}
  .hero-buy-row a{{padding:.6rem .2rem;font-size:min(var(--t-md),3.75vw)}}
  .hero-main>#home-check-phone{{order:2;margin-bottom:.65rem}}
  /* The box and its button say what they do, so the label is kept for screen readers only. */
  #home-check-phone label{{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%);white-space:nowrap}}
  #home-check-phone p{{margin-top:.45rem;font-size:.82rem}}
  .hero-main>.hero-get{{order:3}}
  .hero-sec .hero-free{{order:4;margin:0 0 .8rem;width:100%;align-self:stretch}}
  .hero-main>.price-card{{order:5;margin-bottom:.9rem}}
  .hero-sec .hero-notes{{order:7;margin-top:1.2rem}}
  /* The picture has its own two frames, so it gets none here. */
  .hero-sec .hero-free img{{border:0;border-radius:15px;box-shadow:none}}
  .hero-free figcaption{{display:none}}
  .hero-sec .price-card{{padding-top:.8rem}}
  .hero-sec .price-card>.price-card-h{{order:5;margin:.8rem 0 0}}
  #home-check-phone .checker-row{{flex-wrap:nowrap}}
  #home-check-phone input{{flex:1 1 0;width:0}}
  #home-check-phone .btn{{flex:none;padding-inline:.9rem}}
}}
/* Buy belongs on the first screen of a laptop. It started below the bottom edge of a common Windows one. */
@media(min-width:941px){{
  .hero-sec{{padding-top:2.2rem}}
  .hero-main .eyebrow{{letter-spacing:.01em;padding:.4rem .8rem;margin-bottom:1.1rem}}
  .hero-main .hero-h1{{margin-bottom:1rem}}
  .hero-main .hero-sub{{font-size:var(--t-lg);line-height:1.5;max-width:none;margin-bottom:.25rem}}
  .hero-main .hero-get{{color:var(--text)}}
  .hero-main .hero-jobs{{margin-top:1rem}}
}}
@media(min-width:941px) and (max-height:860px){{
  .hero-sec{{padding-top:1.4rem}}
  .hero-main .eyebrow{{margin-bottom:.8rem}}
  .hero-main .hero-h1{{font-size:2.6rem;max-width:none;margin-bottom:.7rem}}
  .hero-main .hero-sub{{font-size:var(--t-md);margin-bottom:.25rem}}
  .hero-main .hero-jobs{{margin:.7rem 0 .8rem}}
  .hero-sec .price-card{{padding-top:.8rem}}
  .hero-sec .price-card-h{{font-size:var(--t-lg)}}
}}
.hero-jobs{{display:flex;flex-wrap:wrap;gap:.5rem;margin:0 0 1rem}}
.hero-jobs a{{padding:.45rem .9rem}}
.buy-after{{margin:.5rem 0 0;font-size:var(--t-base);color:var(--text-mid)}}
.hero-buy-line{{display:none}}
/* One filled button to a screen. The others keep the brand colour in their edge and words, so they still read as buttons. */
.btn-line,.hero-sec .price-card .buy-btn,.home-check .btn-second{{background:var(--brand-soft);color:var(--brand-light);
  border:1.5px solid var(--brand);box-shadow:none}}
.btn-line{{display:block;min-height:44px;box-sizing:border-box;align-content:center;text-align:center;font-weight:600;border-radius:var(--radius-md);text-decoration:none}}
.btn-line:hover,.hero-sec .price-card .buy-btn:hover,.home-check .btn-second:hover{{background:var(--brand);color:var(--on-accent);text-decoration:none}}
.hero-rival{{margin:.55rem 0 .8rem;font-size:var(--t-base);color:var(--text-mid)}}
.hero-rival strong{{color:var(--text)}}
.next-step{{margin:1.2rem 0 0}}
.next-step>a{{min-height:48px;max-width:100%;align-content:center;overflow-wrap:anywhere}}
.hero-cta.next-step .buy-btn{{background:rgba(255,255,255,.03);color:var(--text);border:1px solid var(--border-strong)}}
.hero-cta.next-step .buy-btn:hover{{background:var(--surface-2);color:var(--text)}}
.hero-check-next .next-step{{margin:0 0 .5rem}}
.hero-check-next .next-step a{{margin:0}}
.hero-check-next .next-step a.btn-ghost{{text-decoration:none}}
.win .hero-check-next .dl-mac{{display:none}}
#faq{{padding-bottom:0}}
/* The tilted report image can extend past the viewport as it scrolls in. */
.sec:has(.shot-stage){{overflow-x:clip}}
@media(max-width:700px){{
  .hero-sec{{padding-top:1.3rem}}
  .hero-sec .price-card-h{{font-size:var(--t-md);line-height:1.2}}
  .hero-sec .price-card{{grid-template-columns:repeat(2,minmax(0,1fr));column-gap:.6rem;justify-content:stretch}}
  .hero-sec .price-card>.hero-cta>a,html:not(.win) .hero-sec .price-card>.hero-cta>.dl-win{{display:none}}
  .hero-sec .checkout-price{{margin-bottom:.55rem}}
  .hero-sec .checkout-price strong,.hero-sec .checkout-price span{{font-size:max(14px,min(var(--t-md),3.65vw));line-height:1.5rem}}
  /* The price changes by itself when a sale ends: the room it needs is kept, so Buy never moves under a thumb. */
  .hero-sec .checkout-price{{min-height:4.65rem}}
  .hero-sec .checkout-price small{{font-size:.82rem}}
  .hero-sec .price-card .buy-btn{{grid-column:1;padding:.6rem .5rem;font-size:var(--t-md);text-align:center}}
  .hero-sec .price-card>.phone-download,.hero-sec .phone-download>.hero-cta{{display:contents}}
  .hero-sec .phone-download [data-phone-send]{{order:4;grid-column:2;margin:0;padding:.6rem .2rem;font-size:min(var(--t-md),3.75vw);align-content:center;text-align:center}}
  .hero-sec .phone-download p{{grid-column:1/-1;order:5;margin:.6rem 0 0}}
  @media(max-width:389px){{.hero-sec .checkout-price strong,.hero-sec .checkout-price span{{font-size:13px}}}}
  @media(max-width:374px){{.hero-sec .checkout-price{{min-height:5.8rem}}}}
  .hero-pills{{gap:.35rem}}
}}
</style>
{HOME_CHECK_STYLE}
<section class="hero-sec"><div class="wrap-wide hero-grid">
<div class="hero-main">
  <span class="eyebrow"><span>SEO audit app for Mac and Windows<span class="eyebrow-more">: {N_CHECKS} checks, free to try, pay once</span></span></span>
  <h1 class="hero-h1">Audit any website yourself. <em>Yours, or a client's.</em></h1>
  {hero_buy_line()}
  {home_check("home-check-phone")}
  <!-- The approved line under the headline (CEO order, Conversion Desk, sales red). The check count is the catalogue's:
       the check list and the engine's registered checks agree, so the line follows the site. -->
  <p class="hero-sub hero-sub-line">Full site audit on your Mac or PC. {N_CHECKS} checks, paid once, no subscription.</p>
  <p class="hero-sub hero-get">You get the fix for every problem, written out in order. Not just a score.</p>
  {hero_jobs()}
  {hero_card("home-hero", try_app="home-try-free")}
</div>
<figure class="hero-free">
  <div class="hero-shot"><picture data-kc-cta>
    <source media="(max-width:700px)" srcset="{SHOWN['phone']['file']}" width="{SHOWN['phone']['width']}" height="{SHOWN['phone']['height']}">
    <img src="{SHOWN['fix']['file']}" width="{SHOWN['fix']['width']}" height="{SHOWN['fix']['height']}"
       alt="Check Engine's free result for {SHOWN['target']}, scored {SHOWN['score']} out of 100: the most important of its {SHOWN['problems']} problems, “{SHOWN['shown']}”, with the fix written out."
       decoding="async" fetchpriority="high">
  </picture>
  <video class="hero-run" muted loop playsinline preload="none" aria-hidden="true" tabindex="-1" width="{SHOWN['fix']['width']}" height="{SHOWN['fix']['height']}" hidden>
    <source data-src="{SHOWN['clip']['webm']}" type="video/webm">
    <source data-src="{SHOWN['clip']['mp4']}" type="video/mp4">
  </video>
  <button class="hero-pause" type="button" hidden>Pause</button></div>
  <figcaption>The free audit of our own company site, in the app. <strong>{SHOWN['score']}/100, {SHOWN['problems']} problems, every one named, the worst in full.</strong><span class="hero-cut"> It took {SHOWN['clip']['seconds']} seconds, cut to {round(SHOWN['clip']['clip_seconds'])} here.</span></figcaption>
  {home_check("home-check", second=True)}
</figure>
{HOME_CHECK_SCRIPT}
<script>
/* The first picture moves on a computer: the same free audit the still shows, on a loop. The still is what the page loads and
   what a phone, a reader who asked for less motion, or a slow or data-saving connection keeps. The clip is asked for only
   after the page has finished loading, and it is laid over the still at the same size, so nothing on the page moves. */
window.addEventListener('load', function () {{
  var v = document.querySelector('video.hero-run'), b = document.querySelector('.hero-pause'), cut = document.querySelector('.hero-cut');
  var net = navigator.connection || {{}}, mm = window.matchMedia;
  if (!v || !b || !mm || !mm('(min-width:701px)').matches || mm('(prefers-reduced-motion: reduce)').matches) return;
  if (net.saveData || /2g|3g/.test(net.effectiveType || '')) return;
  var stopped = false;
  var play = function () {{ var p = v.play(); if (p && p.catch) p.catch(function () {{}}); }};
  b.addEventListener('click', function () {{
    stopped = !stopped;
    b.textContent = stopped ? 'Play' : 'Pause';
    if (stopped) v.pause(); else play();
  }});
  v.addEventListener('playing', function () {{ v.classList.add('on'); cut.classList.add('on'); b.hidden = false; }}, {{ once: true }});
  setTimeout(function () {{
    [].forEach.call(v.querySelectorAll('source[data-src]'), function (s) {{ s.setAttribute('src', s.getAttribute('data-src')); }});
    v.hidden = false;
    v.load();
    play();
    if ('IntersectionObserver' in window) new IntersectionObserver(function (es) {{
      if (!es[es.length - 1].isIntersecting) v.pause(); else if (!stopped) play();
    }}).observe(v);
  }}, 1200);
}});
</script>
<div class="hero-notes">
  <div class="notes-words">
  {hero_facts()}
  <p class="hero-maker">I'm Matthew Kerr, and I build Check Engine in Grand Rapids. Our screen recording shows it auditing this site in {speed_words(HERO['seconds'])}.</p>
  {BNPL_BLOCK}
  <!-- The sample report is linked beside the download note. -->
  <p class="hero-note">The free version is the {DMG_SIZE} Mac download.{(f' Intel Mac? {installer_link("home-try-free-intel", "Get the app", to=INTEL_DMG)}.') if INTEL else ''}{sample_link("home-hero")}</p>
  </div>
  <div class="table-wrap free-paid"><table>
    <caption>Free and paid, side by side</caption>
    <thead><tr><th scope="col">What you get</th><th scope="col">Free</th><th scope="col">Paid once</th></tr></thead>
    <tbody>
      <tr><th scope="row">Your score and how many problems each area has</th><td>Yes</td><td>Yes</td></tr>
      <tr><th scope="row">Every problem by name, and how serious it is</th><td>Yes</td><td>Yes</td></tr>
      <tr><th scope="row">The worst problem in full, with its fix</th><td>Yes</td><td>Yes</td></tr>
      <tr><th scope="row">The fix for every other problem, with the markup to paste</th><td class="not">No</td><td>Yes</td></tr>
      <tr><th scope="row">The order to fix them in</th><td class="not">No</td><td>Yes</td></tr>
      <tr><th scope="row">A PDF report, with your name and logo if you add them</th><td class="not">No</td><td>Yes</td></tr>
    </tbody></table></div>
  {proof}
  <p class="hero-note">No page meter, no credit counter, nothing to check before you run an audit.</p>
</div>
</div>
<div class="wrap-wide hero-media-wrap">
<figure class="hero-media" id="hero-recording">
  <video class="hero-video" loop muted playsinline preload="none"
         data-poster="/assets/app-demo-poster.jpg" width="1280" height="800"
         data-brand-history aria-label="Docket auditing {recorded_site(HERO)}: a URL is typed, the crawl runs,
                     and a report appears scoring {HERO['score']} out of 100, grade {HERO['grade']}.">
    <source data-src="/assets/app-demo.webm" data-src-hi="/assets/app-demo-hi.webm" type="video/webm">
    <source data-src="/assets/app-demo.mp4" type="video/mp4">
  </video>
  <figcaption data-brand-history>Docket auditing {recorded_site(HERO)}, recorded {_human_date(HERO['recorded'])}. <strong>Done in {speed_words(HERO['seconds']).replace(' ', '&nbsp;')}, {HERO['score']}/100</strong>.
  A screen recording of the shipped app, not a mockup.</figcaption>
</figure>
<noscript><style>video.hero-video{{background:url(/assets/app-demo-poster.jpg) center/cover}}</style></noscript>
</div>
<script>
/* The demo starts when it is about to be seen, not at page load.
   It sits below the first screen at every width (y 1,500 at 1280, 2,300 at 375), so downloading it at load only competed
   with the fonts and the first image. Its poster is fetched 900px ahead, before the video, so the slot is never blank, and
   with no JavaScript the <noscript> style paints the same still. Both posters used to load with the page: 265 KB a phone
   fetched before it had scrolled at all (23 Dec 2026).

   Pick the video source from what THIS ELEMENT will paint. The small file is used unless the slot needs the 2560px cut:
   the hero sits in `.wrap-wide`, which is min(1080px, 100% - 2rem), so desktop retina needs 2160 while a phone at
   ~350px needs ~1050 and must never pull the big file. devicePixelRatio is read ONCE, here, because it is not stable
   in headless engines under a heavy page (observed dropping 2 to 1 mid-load while innerWidth held). */
(function () {{
  var show = function (v) {{ v.setAttribute('poster', v.getAttribute('data-poster')); }};
  document.addEventListener('DOMContentLoaded', function () {{
    var vs = document.querySelectorAll('video[data-poster]');
    if (!('IntersectionObserver' in window)) {{ [].forEach.call(vs, show); return; }}
    var near = new IntersectionObserver(function (entries) {{
      entries.forEach(function (x) {{ if (x.isIntersecting) {{ near.unobserve(x.target); show(x.target); }} }});
    }}, {{ rootMargin: '900px 0px' }});
    [].forEach.call(vs, function (v) {{ near.observe(v); }});
  }});
}})();
(function () {{
  try {{
    var v = document.querySelector('video.hero-video');
    if (!v) return;
    var DPR = window.devicePixelRatio || 1;
    var hi = ((v.getBoundingClientRect().width || v.clientWidth || 0) * DPR) > 1400;
    var started = false;
    var start = function () {{
      if (started) return;
      started = true;
      [].forEach.call(v.querySelectorAll('source[data-src]'), function (s) {{
        s.setAttribute('src', (hi && s.getAttribute('data-src-hi')) || s.getAttribute('data-src'));
      }});
      v.load();
      var p = v.play();
      if (p && p.catch) p.catch(function () {{}});
    }};
    if ('IntersectionObserver' in window) {{
      var io = new IntersectionObserver(function (entries) {{
        if (entries[0] && entries[0].isIntersecting) {{ io.disconnect(); start(); }}
      }}, {{ rootMargin: '600px 0px' }});
      io.observe(v);
    }} else {{ start(); }}
  }} catch (e) {{ /* a hero that stays on its poster is not worth throwing over */ }}
}})();
</script>
</section>
<!-- ================= WHAT IT DOES AND DOES NOT DO =================
     (CEO order, conversion test one). Every claim is read from the shipped app and the privacy page:
     the engine only sends GET and HEAD (fetcher.py), the crawl and checks run locally, the optional checks and the
     three anonymous counts are listed on /legal/privacy/. "Sends nothing unless you export" was NOT used: Google
     PageSpeed, the license check and the counts do leave the computer, and the privacy page says so. -->
<section class="sec" id="does-and-does-not"><div class="wrap-wide">
<div class="sec-head">
  <h2>How it treats your site</h2>
</div>
<div class="grid-3">
  <div class="card"><div class="card-ico">{ICONS['eye']}</div>
    <h3>It reads your pages</h3>
    <p>The crawl and every check run on your computer. It asks for your pages the way a visitor does,
    and it waits between requests when your robots.txt asks it to.</p></div>
  <div class="card"><div class="card-ico">{ICONS['order']}</div>
    <h3>It changes nothing on your site</h3>
    <p>It only asks to read pages. It never posts a form, edits or deletes anything, so there is
    nothing on your site to undo afterward.</p></div>
  <div class="card"><div class="card-ico">{ICONS['lock']}</div>
    <h3>Your audit stays on your computer</h3>
    <p>No account, and nothing about the site you audit is sent to us. The report leaves your computer
    only when you export it. Page speed and topic ideas come from Google. Tick &ldquo;Keep it private&rdquo; to skip
    Google, and {F.speed_reader()} measures page speed itself. <a href="/legal/privacy/">The privacy page</a> has the full list.</p></div>
</div>
</div></section>
<!-- ================= FREE AI CRAWLER CHECK ================= -->
<section class="sec" id="ai-check"><div class="wrap">
<div class="sec-head">
  <h2>Can ChatGPT, Claude and Perplexity <em>read your site?</em></h2>
  <p>A free check of your robots.txt in the browser, before you download anything.</p>
</div>
  {robots_check}
</div></section>
{compare_row()}
{_demo_section()}
<!-- ================= THE REAL ARTIFACT =================
     This section is Docket run against our own site: page 1 of the PDF the
     engine writes, made by scripts/make_sample_report.py with the sample, not
     rebuilt in CSS (see SAMPLE above).

     This comment used to open "the hero above is an HTML replica ... a drawing
     of the product rather than the product". That stopped being true when the
     hero became a screen recording of the shipped app, and the comment was not
     updated with it — so it sat here contradicting the hero's own figcaption,
     which says "screen recording of the shipped app, not a mockup". The
     figcaption is the correct one: frame 12 of app-demo.mp4 is the real window,
     status bar and all.

     THE STATUS BAR IN THAT FOOTAGE PRINTS A CHECK COUNT, and a number inside a
     video cannot drift back into line. Twice it fell behind the derived count
     this page prints, for weeks; the note that stood here said re-recording
     needed a screen-recording permission, which was never true. The footage
     is re-shot by docket-app/scripts/record_hero.mjs --site, which drives the
     real UI against the real engine, reads the numbers off the screen into
     data/hero-recording.json, and writes every cut. verify_numbers.py
     compares that file's count with data/checks.csv, so a new check fails
     the deploy until the video is re-shot. Do not "fix" a mismatch by
     softening the prose to match a stale video.

     Our own site on purpose. Publishing a critical audit of someone else's
     property without asking is not ours to do, and auditing ourselves is the
     stronger demonstration anyway — it is the report we cannot quietly curate. -->
{_sample_section()}

<!-- ================= THE DIFFERENCE ================= -->
<section class="sec"><div class="wrap-wide">
<div class="sec-head">
  <h2>Most tools hand you a list.<br><em>This one hands you an order.</em></h2>
  <!-- ⚠️ THIS SAID "Neither tells you what to do first" about Semrush and Ahrefs.
       Both say they do, on their own pages, read 2026-09-24: Ahrefs' Site Audit
       "segments issues into errors, warnings, and notices, so you know which ones
       to fix first", and Semrush promises "prioritized recommendations for what to
       fix first". The difference is real but smaller than the sentence claimed:
       severity buckets against a ranked order with a time on each item. -->
  <p>Semrush publishes 140+ checkpoints and Ahrefs lists 180+, and both sort what they find
  by severity: Ahrefs into errors, warnings and notices, Semrush into priorities
  &ldquo;based on severity&rdquo;. Docket ranks every finding by impact against the effort of
  fixing it and says how long each fix takes, so the plan answers <em>what first</em> and
  <em>how long</em> together. <a href="/vs/sitebulb-alternative/">Sitebulb</a> prioritises
  too. <span class="qual">Semrush and Ahrefs pages read {CHECKED_HUMAN['semrush']}, Sitebulb&rsquo;s {SITEBULB_HOME_READ}.</span></p>
</div>
<div class="split">
  <div class="split-col">
    <div class="split-tag">What a crawler gives you</div>
    <ul class="split-list">
      <li><span class="n">·</span> 412 pages have a short title</li>
      <li><span class="n">·</span> 38 pages missing meta description</li>
      <li><span class="n">·</span> 1 page set to noindex</li>
      <li><span class="n">·</span> 96 images without alt text</li>
      <li><span class="n">·</span> 12 redirect chains</li>
      <li><span class="n">·</span> …and 160 more rows</li>
    </ul>
  </div>
  <div class="split-col good">
    <div class="split-tag">What Docket gives you</div>
    <div class="rank-demo">
      <div class="rank-row hot"><span class="n">1</span>The homepage is set to noindex</div>
      <div class="rank-row"><span class="n">2</span>Analytics missing from 39 of 40 pages</div>
      <div class="rank-row"><span class="n">3</span>OAI-SearchBot blocked in robots.txt</div>
      <div class="rank-row"><span class="n">4</span>No LocalBusiness schema on service pages</div>
      <div class="rank-row"><span class="n">5</span>96 images without alt text</div>
    </div>
    <p style="font-size:var(--t-base);color:var(--text-dim);margin-top:1rem">
    Ranked by what each one costs you, not by category.</p>
  </div>
</div>
<figure class="shot shot-plan">
  <img src="/assets/app-plan.webp" width="1768" height="1104" loading="lazy" decoding="async"
       alt="Docket's ranked plan: numbered items under a BUILD phase heading reading
            'Worth real effort. Schedule once the quick wins are done.' Each item carries a
            severity chip, the lane it belongs to, an effort estimate, how many pages it
            affects, an explanation, and a Fix paragraph with the change to make.">
  <figcaption>The same idea inside the product. Every item is numbered in the order to
  do it, grouped into phases, and carries what it is worth, how long it takes, how many
  pages it touches, and the fix, written out.</figcaption>
</figure>
</section>

<!-- ================= THREE LANES ================= -->
<section class="sec"><div class="wrap-wide">
<div class="sec-head">
  <h2>Four things a crawler will not tell you.</h2>
  <p>Technical SEO is table stakes, and it is most of what a crawler is built to return.
  These four are where the money actually leaks. Three of them appear in neither the Screaming Frog
  nor the Sitebulb feature list, and the fourth appears in Screaming Frog's only as a user-agent
  setting. Elsewhere each is a separate subscription.
  We <a href="/vs/">checked their own documentation</a> on {HOME_CLAIM_CHECKED_HUMAN}.</p>
</div>
<div class="grid-3">
  <div class="card"><div class="card-ico">{ICONS['ai']}</div>
    <h3>AI search visibility</h3>
    <p>Every AI crawler in one pass, because <code>GPTBot</code> trains models and
    <code>OAI-SearchBot</code> builds the index ChatGPT answers from. Blocking them is not
    the same decision. A crawler can answer this one a user-agent at a time: Screaming Frog
    lets you switch agent and follow that agent's <code>robots.txt</code> directives. What it
    reads is the file. Docket also asks the server, as each bot, and tells you when the two
    disagree. A CDN rule blocking <code>GPTBot</code> is invisible in a
    <code>robots.txt</code> that permits it.</p></div>
  <div class="card"><div class="card-ico">{ICONS['cart']}</div>
    <h3>Conversion &amp; landing pages</h3>
    <p>Calls to action, the above-the-fold promise, form friction, social proof, whether the
    price is findable, and whether the headline matches what the search result promised.</p></div>
  <div class="card"><div class="card-ico">{ICONS['brand']}</div>
    <h3>Brand consistency</h3>
    <p>Whether your company name is spelled the same way in your title tags, your schema, your
    og:site_name and your logo alt text. That is where a knowledge panel and an AI
    citation get it from. Plus typeface and palette sprawl, and whether every page makes the
    same promise or a different one.</p></div>
  <div class="card"><div class="card-ico">{ICONS['pin']}</div>
    <h3>Local business SEO</h3>
    <p>NAP consistency, LocalBusiness schema and its subtypes, opening hours, geo signals,
    review markup. It also knows a software company with an office is not a local business.</p></div>
</div>
</div></section>

<!-- ================= AI DISCOVERABILITY ================= -->
<!-- Placed above the Index because it is the one thing here no other tool does,
     and it was buried as one card in a three-card comparison. Every claim below
     is a mechanism the engine actually performs; the count is derived from the
     exported catalog rather than typed. -->
<section class="sec"><div class="wrap-wide">
<div class="sec-head">
  <h2>Can an AI answer even reach you?</h2>
  <p class="sec-sub">A crawler reads your <code>robots.txt</code> and believes it. Docket asks
  your server as <code>OAI-SearchBot</code>, as <code>ClaudeBot</code> and as
  <code>PerplexityBot</code>, and compares the answer to what the file promises.</p>
  <p class="sec-sub">Try it on your own site now, free:
  <a href="/tools/ai-crawler-checker/" data-ev="Free check" data-ev-button="home-ai-section">the AI crawler checker</a>
  and <a href="/tools/robots-txt-tester/" data-ev="Free check" data-ev-button="home-ai-section">the robots.txt tester</a>,
  or <a href="/tools/" data-ev="Free check" data-ev-button="home-ai-section">every free checker</a>, including
  title, meta tag and structured data checks.</p>
  <p class="sec-sub"><a href="/ai-assistants/">Also inside ChatGPT: check any page from a chat.</a></p>
</div>
<div class="grid-3">
  <div class="card"><div class="card-ico">{ICONS['ai']}</div>
    <h3>The file says yes, the server says no</h3>
    <p>A bot-protection rule at your CDN blocks anything not on its known-good list, and AI
    crawlers are newer than most of those lists. Nothing in your <code>robots.txt</code> shows
    it. Docket makes the request and reports the disagreement.</p></div>
  <div class="card"><div class="card-ico">{ICONS['order']}</div>
    <h3>It knows what you meant</h3>
    <p>Blocking <code>GPTBot</code> on purpose is a decision, not a defect. It trains
    models. <code>OAI-SearchBot</code> builds the index ChatGPT answers from, which is a
    different decision. Docket only reports the crawlers your own file permits and your server
    refuses anyway.</p></div>
  <div class="card"><div class="card-ico">{ICONS['doc']}</div>
    <h3>{N_AI_CHECKS} checks, not one</h3>
    <p>Whether your content survives without JavaScript, whether your claims are specific
    enough to quote, whether your entity is defined, and whether your dates are machine-readable.</p></div>
</div>
</div></section>

<!-- ================= INDEX COVERAGE ================= -->
<section class="sec"><div class="wrap-wide">
<div class="sec-head">
  <h2>Is the page actually <em>in</em> there?</h2>
  <p class="sec-sub">Being indexed is not a property of your HTML, so no crawler can read it
  off your page. Docket asks Google, Bing and Brave directly, with your own credentials, and
  records what you announced through IndexNow. Then it says which of those answered about
  the page and which answered about the site.</p>
</div>
<div class="grid-3">
  <div class="card"><div class="card-ico">{ICONS['eye']}</div>
    <h3>Per page, where per page exists</h3>
    <p>Google answers for a single URL against a property you have verified, so that column is
    real. Bing answers for the whole site and says so, because its per-URL call throttles long
    before a real site finishes. Two different questions, never averaged into one score.</p></div>
  <div class="card"><div class="card-ico">{ICONS['lock']}</div>
    <h3>It will not invent an absence</h3>
    <p>Brave can only be enumerated to a fixed depth. Past it, &ldquo;not in the results&rdquo;
    and &ldquo;past what anyone could read&rdquo; are the same observation, so Docket reports
    blindness rather than telling you a page is missing when nobody looked.</p></div>
  <div class="card"><div class="card-ico">{ICONS['doc']}</div>
    <h3>Announcing is not indexing</h3>
    <p>IndexNow records that you told the search engines a URL changed. That is a real action
    and a useful one, and it is still your outbox rather than anyone's index, so it is
    labelled a submission and never counted toward whether you are indexed.</p></div>
</div>
<p style="text-align:center;margin-top:1.6rem">
<a class="btn-ghost" href="/learn/index-coverage/">How each engine is asked &rarr;</a></p>
</div></section>

<!-- ================= THE INDEX ================= -->
<section class="sec"><div class="wrap-wide">
<div class="sec-head">
  <h2>We measured who's blocking AI search.</h2>
  <p>{index_line}</p>
</div>
{chart}
<p style="text-align:center;margin-top:1.6rem">
<a class="btn-ghost" href="/index/">Read the full Index →</a></p>
</div></section>

<!-- ================= FEATURES ================= -->
<section class="sec" id="client-reports"><div class="wrap-wide">
<div class="sec-head"><h2>What you actually get.</h2></div>
<div class="grid-3">
  <div class="card"><div class="card-ico">{ICONS['order']}</div>
    <h3>A sequence, not a pile</h3>
    <p>Every finding ranked by impact against effort, in four phases. There is always a
    defensible first task. Every finding carries its evidence: the page it is on, the
    exact value found there, and the fix.</p></div>
  <div class="card"><div class="card-ico">{ICONS['doc']}</div>
    <h3>Client-ready PDF</h3>
    <p>Designed to send, not rebuild. Score, scorecard, ranked plan, paste-ready markup, and
    a scope page saying exactly what was and was not measured.</p></div>
  <div class="card"><div class="card-ico">{ICONS['clock']}</div>
    <h3>Scheduled monitoring</h3>
    <p>Re-audits on a cadence and tells you what changed. Regressions come first, because a site that was
    clean and broke is the thing you need to know. It checks while the app is
    open, and catches up on anything it missed when you open it again.</p></div>
  <div class="card"><div class="card-ico">{ICONS['eye']}</div>
    <h3>Go on the offensive</h3>
    <p>Against a rival with years and links you cannot match, Docket finds where none of that
    helps them: crawlers they have blocked, rich results they cannot win, searches neither of
    you answers. It reads their domain authority from <a href="https://commoncrawl.org/">Common Crawl</a> so the size of the gap is a
    number, not a guess. <a href="/how-to/outrank-a-bigger-competitor/">See what it finds</a>.</p></div>
  <div class="card"><div class="card-ico">{ICONS['lock']}</div>
    <h3>The report stays on your computer</h3>
    <p>No account, and we never see the site you audit or its results. {"On a Mac you get" if F.speed_reader() == "a Mac" else "You get"} a page
    speed reading even with &ldquo;Keep it private&rdquo; ticked, measured on your own computer. <a href="/legal/privacy/">How it handles your
    data</a>.</p></div>
  <div class="card"><div class="card-ico">{ICONS['order']}</div>
    <h3>A CLI, and an MCP server for your AI assistant</h3>
    <p><code>docket audit</code> exits non-zero on a critical issue, such as a noindexed homepage or a
    5xx, so CI can fail the build before it ships. <code>docket mcp</code> speaks the Model Context
    Protocol over stdio, so Claude Desktop or any MCP client can audit a site, read back a kept
    audit or compare two: five tools, no server, no API key. <a href="/for/developers/#mcp">The config to
    paste</a>. <code>docket attack</code> ranks a competitor's weak points by how winnable they are.</p></div>
</div>
</div>
<figure class="shot shot-finding">
  <img src="/assets/app-finding.webp" width="1688" height="478" loading="lazy" decoding="async"
       data-brand-history alt="One finding from a Docket audit: a numbered item titled 'http://docketseo.app does not
            redirect to https://', tagged High, Security &amp; trust, Under an hour, with an
            explanation and a Fix reading 'Add a site-wide 301 from http://docketseo.app to
            https://, preserving the path.'">
  <figcaption>One item, as the app writes it: what is wrong, how bad, which area, how long it
  takes, and the change to make. This one is real and it is ours. Docket found it auditing
  <span data-brand-history>docketseo.app</span>.</figcaption>
</figure>
</section>

<!-- ================= COMPARISON ================= -->
<section class="sec"><div class="wrap-wide">
<div class="sec-head"><h2>{founding_price_sentence() if FOUNDING_OPEN else PRICE_COMPACT}</h2>
{BNPL_BLOCK}
<p>Every tool below is a subscription. Docket is a one-time purchase, and the audit runs on your computer, so there are no crawl credits to ration. {BETA_NOTE}</p></div>
<div class="wrap-tbl"><table class="cmp">
<thead><tr><th>Tool</th><th>Price</th><th>Runs</th><th>Output</th></tr></thead>
<tbody>
<tr><td>Docket</td><td class="yes">{PRICE_COMPACT}</td><td class="yes">Your Mac or PC</td><td>Ranked fix plan</td></tr>
<tr><td>Ahrefs Site Audit</td><td>{price("ahrefs-site-audit")}</td><td>Cloud, metered</td><td>180+ issues</td></tr>
<tr><td>Semrush Site Audit</td><td>{price("semrush-site-audit")}</td><td>Cloud, metered</td><td>140+ checkpoints</td></tr>
<tr><td>Sitebulb</td><td>{price("sitebulb")}</td><td>Local + cloud</td><td>Visual issue report</td></tr>
<tr><td>Screaming Frog</td><td>{price("screaming-frog")}</td><td>Your machine</td><td>Raw crawl data</td></tr>
</tbody></table></div>
{price_note_html()}

<div class="sec-head" style="margin-top:3rem"><h3>Or you could pay someone to do it.</h3>
<p>Most people are choosing between a tool and hiring someone, and those are
different orders of magnitude.</p></div>
<div style="max-width:44rem;margin-inline:auto">
<p class="hero-note">Agencies average {AGENCY_SEO_MONTHLY} a month for SEO ({source_link("Ahrefs", "https://ahrefs.com/blog/seo-pricing/")})
and one audit is quoted at {SEO_AUDIT_RANGE} ({source_link("SEOProfy", "https://seoprofy.com/blog/seo-audit-pricing/")}).</p>
{_verified_note("audit-agency-prices-home", closing="Prices vary with the work and the site.")}
{price_anchor_html()}
</div>
<div class="wrap-tbl"><table class="cmp">
<thead><tr><th>What you could buy</th><th>Price</th><th>For that you get</th></tr></thead>
<tbody>
<tr><td>Docket</td><td class="yes">{PRICE_COMPACT}</td><td>Unlimited audits, on your computer</td></tr>
<tr><td>{AG["webfx-audit"]["name"]}, published rate</td><td>{agency_amount("webfx-audit")}/month</td>
    <td>{AG["webfx-audit"]["scope"]}</td></tr>
<tr><td>Agency retainer, survey average</td><td>{agency_amount("ahrefs-survey-retainer")}/month</td>
    <td>{AG["ahrefs-survey-retainer"]["scope"]}</td></tr>
<tr><td>One-off project, most common band</td><td>{agency_amount("ahrefs-survey-project")}+</td>
    <td>{AG["ahrefs-survey-project"]["scope"]}</td></tr>
</tbody></table></div>
<div style="max-width:44rem;margin-inline:auto">
<p>One month at the published agency rate buys at least {agency_multiple("webfx-audit")} Docket licenses.
The bottom of the most common one-off project band buys at least {agency_multiple("ahrefs-survey-project")}.
Docket is bought once and run as often as you like.</p>
<p>And what you get back is the thing you were paying for: every finding says how bad it is, how
long the fix takes and the exact change to make, and names the pages when it is a
page-level problem rather than a site-wide one. That is why it pays for itself the first time
you act on one report, instead of the fifth month of a retainer.</p>
{agency_note_html()}
</div>

<p style="text-align:center;margin-top:1.4rem"><a class="btn-ghost" href="/vs/">See the honest
comparisons →</a></p>
</div></section>

<!-- ================= NOT READY YET ================= -->
<section class="sec"><div class="wrap" style="max-width:34rem">
<div class="sec-head"><h2>Not ready to buy? Try it free.</h2></div>
<p>Download Docket and audit any site, with no key and no account. {FREE_LINE}</p>
<p>Buy from inside the app and the audit you just ran opens in full, at once: nothing is
crawled twice.</p>
<p>{download_buttons("home-free-block", "home-free-block-win")}</p>
{PHONE_LINK}
<p class="sub-fine{' dl-mac' if WINDOWS else ''}">{MACOS} or later, {MAC_HW}, {DMG_SIZE}, notarized by Apple.</p>
{(f'<p class="sub-fine dl-win">64-bit Windows, {WIN_SETUP_SIZE}, signed by {escape(WIN_PUBLISHER)}.</p>' if WINDOWS else '')}
</div></section>
"""


#: ONE FAQ, THE OBJECTIONS A BUYER ACTUALLY HAS. The page carried two: an
#: inline "Clear answers." block and this list, rendered as "Common questions"
#: and as FAQPage markup — seven overlapping questions twice, and the inline
#: copy said "no licence check" while the download page, correctly, says the
#: key is checked about once a day. Merged 2026-09-24 on Matthew's plan into the
#: questions that stand between a visitor and the button, each answered from
#: the terms and the refund page rather than restated from memory.
FAQ = [
    ("Is Docket free?",
     f"{FREE_LINE} "
     + (founding_price_sentence() if FOUNDING_OPEN else f"Pro is {PRICE_COMPACT}.")
     + " There is a 30-day refund. There is no subscription and nothing to cancel."),
    ("What if it isn't for me?",
     "Ask for a refund within 30 days of buying and you get your money back. No conditions "
     f"and no questions. Write to {SUPPORT_EMAIL}, or reply to the receipt the payment "
     "processor emails you. The license key is revoked, so the copy goes back to the free version."),
    ("How many computers does one license cover?",
     f"{F.licence_covers()[0].upper()}{F.licence_covers()[1:]}. Activating Docket on a computer uses one; "
     f"deactivate it to move the license to another. On a Mac: {MAC_HW}, {MACOS} or later."),
    ("Are updates included?",
     "Yes. While Docket is on version 1.x, every update is free and installs through the "
     "app's own updater. The copy you paid for keeps working."),
    ("Can I use it for client work?",
     "Yes. Audit any number of sites (yours, a client's, a prospect's or a competitor's) "
     "and charge clients for the work. The license belongs to the person or company that "
     "paid; it may not be resold or sublicensed."),
    ("Does it run on Windows?",
     (f"Yes. Docket v{F.win_version()} has an installer for 64-bit Windows, {WIN_SETUP_SIZE}, signed by "
      f"{WIN_PUBLISHER}. It is on the download page beside the Mac app and a command-line build "
      "for Linux x86_64.")
     if WINDOWS else
     f"No. The app is for {MACS} on {MACOS} or later. {NO_BUILDS} A command-line build for "
     "Linux x86_64 is on the download page."),
    ("How do I get help?",
     f"Email {SUPPORT_EMAIL}. Questions whose answers would help the next person can go on "
     "the public issue tracker instead."),
    ("Does Docket send my site data anywhere?",
     "The crawl and the report stay on your computer, and there is no account. Page speed and topic "
     "ideas come from Google, which is sent your main page addresses and topic words. Tick “Keep it "
     f"private” to skip Google, and {F.speed_reader()} measures page speed itself. The full list is on the privacy page."),
    ("How is Docket different from Screaming Frog?",
     # ⚠️ Kept from the earlier answer, whose history matters: it used to say
     # "Screaming Frog renders JavaScript … Docket does not", which was false —
     # Docket renders a sample of every audit in WebKit. See git history.
     "Screaming Frog gives you raw crawl data and leaves the interpretation to you. Docket "
     "ranks every finding by impact against effort and gives you an ordered plan with the "
     "exact markup to paste. Both run JavaScript: Docket renders a sample of every audit automatically, "
     "in the WebKit engine macOS already ships."),
    ("Can Docket tell me if ChatGPT can see my website?",
     "Yes. Docket checks each AI crawler separately (OAI-SearchBot for ChatGPT Search, "
     "PerplexityBot and Claude-SearchBot) and distinguishes them from training crawlers "
     "like GPTBot, which many sites block deliberately. It also says what Google-Extended "
     "does: it governs Gemini training and Gemini Apps, not AI Overviews, which follow Googlebot."),
]


def closer() -> str:
    """The last thing on the page, and the only block that must be.

    It used to sit ninth of twelve, above the email capture and the FAQ, so the
    page ended on a question. It was also the thinnest section on the page at
    30 words — the weakest thing in the strongest position was not the ask, it
    was Q&A.

    The refund line is repeated here on purpose. It is already under the buy
    button in the hero; a reader who has just spent four minutes on the page
    and is deciding at the bottom should not have to scroll back up to find the
    thing that makes the decision reversible.
    """
    windows = windows_waitlist("home").replace(f'<p class="win-dl-note">{WIN_INSTALLER_NOTE}</p>', "")
    return f"""<section class="cta-band"><div class="wrap">
<h2>Audit your site in about a minute</h2>
<p>Download it, type a domain, press Run. There is no onboarding because none is
needed, and the crawl and the report stay on your computer.</p>
<figure class="cta-shot">
  <img src="/assets/app-running.webp" width="1280" height="800" loading="lazy" decoding="async"
       alt="Docket mid-audit: the URL being crawled, a progress bar, and four counters reading
            pages crawled, pages queued, errors, and seconds elapsed.">
</figure>
{buy_block("home-closer")}
{BNPL_BLOCK}
<p class="founder-note">I'm Matthew Kerr. I build Docket in Grand Rapids, Michigan, and I read the
support inbox myself. <a href="/about/">About me</a>.</p>
</div>
<!-- Windows: the waiting list (first-party, shown only to a visitor on Windows) until the installer ships, then its download line (render.windows_waitlist). -->
<div class="wrap">{windows}</div>
<div class="wrap">{monthly_box("home")}</div>
<script>{PHONE_LINK_JS}</script>
</section>"""


def build() -> Path:
    page = render(
        cat="", slug="",
        # 2026-11-08 (CEO, the Windows relaunch): name Windows, read from the same WINDOWS flag as the share card. "...
        # conversion and brand audits for Mac and Windows" is 70 characters, past the 60 Google shows, so copy and brand
        # stay in the description.
        title=(
            (TAGLINE if WINDOWS else "Docket SEO: audits for Mac")
            if SITE_BRAND == "checkengine"
            else ("Docket SEO: SEO and conversion audits for Mac and Windows" if WINDOWS
                  else "Docket SEO: SEO, copy, conversion and brand audits for Mac")
        ),
        desc=(f"{founding_price_sentence() if FOUNDING_OPEN else PRICE_COMPACT} "
              "· SEO audits for Mac and Windows. Try it free. Pro gives you a list of fixes in order."),
        h1="SEO audits that tell you what to fix, in order",
        crumb="Docket for Mac",
        body=body(),
        schema_type="WebPage",
        faq=FAQ,
        closer=f'<div class="wrap">{next_step("home-after-faq")}</div>\n{closer()}',
        landing=True,
        modified="2026-12-22",  # 7 Dec 2026: fact check of the home (ops DUE row 142). Agency prices re-read and re-dated; Screaming Frog
        # $279/yr and Ahrefs $129-$449/mo re-read live and unchanged (dated 22 Nov in data/competitors.csv, kept so 224 pages are not
        # re-dated before the Google re-reads of 8 and 15 Dec); $39 once.
        # On 16 December the price wording moved to one source and the recordings were re-made.
        # On 17 December the version, the download size, the sample report and the free result moved to Check Engine 1.3.172.
    )
    html = page.read_text(encoding="utf-8")
    # Omit internal review comments inherited from the shared styles.
    html = re.sub(r"(?m)^[ \t]*/\* RULES \d+[^*]*\*/\n", "", html)
    if FORMERLY:
        # The shared renderer prints the old name twice. Put the explanation in
        # the visible FAQ only, so the existing FAQPage data stays the same.
        question = "Is Check Engine the same product as Docket SEO?"
        answer = "Yes. Same product, new name."
        item = f'<div class="faq-item"><h3>{question}</h3><p>{answer}</p></div>'
        html = html.replace("</h1>" + formerly_note(), "</h1>", 1)
        html = html.replace(f'<p>{FORMERLY}</p><div class="foot-bottom">', '<div class="foot-bottom">', 1)
        heading = '<section class="faq" id="faq"><div class="wrap"><h2>Common questions</h2>'
        html = html.replace(heading, heading + item, 1)
    page.write_text(html, encoding="utf-8")
    return page


if __name__ == "__main__":
    print(build())
