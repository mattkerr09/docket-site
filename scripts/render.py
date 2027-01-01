#!/usr/bin/env python3
"""Render a Docket page into the site shell.

Same split as Crisp: this file owns the *chrome* (head, styles, nav, footer,
schema), and never generates prose. Every article's body is authored by hand in
`scripts/articles/*.py`. Sharing chrome across pages is fine and expected;
sharing phrasing is what trips the duplicate gate and what actually reads as
spam, so the body always comes from the caller.

Ships `Organization` + `SoftwareApplication` + `sameAs` on every page. Crisp's
own strategy audit recorded "no entity schema" as its single highest-ROI gap,
found months after launch: no reason to repeat that here.
"""
from __future__ import annotations
from read_next import read_next

from html import escape
import hashlib
from pathlib import Path
import math
import datetime as _dt
import re
import json
import pathlib
import sys
import zlib


def _json_text(value) -> str:
    """The inside of a JSON string for a JSON-LD block. HTML escaping is wrong here: a script block is not decoded, so
    esc() printed &quot; and &amp; as those letters in the structured data (the alt-text page's description has alt="")."""
    return json.dumps(str(value), ensure_ascii=False)[1:-1].replace("</", "<\\/")

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from offer_clock import offer_case, checkout_runtime, checkout_tag, dated_prices, snapshot
import facts as _facts  # noqa: E402

SITE = Path(__file__).resolve().parent.parent / "site"
#: Build INPUT, deliberately OUTSIDE `site/`. Everything under `site/` is
#: pushed to gh-pages and served, so a dataset stored there is published by
#: accident of location rather than by decision — 22 files were, including 113
#: email addresses no page renders. Keep measurements here; publish the pages
#: that quote them.
DATA = Path(__file__).resolve().parent.parent / "data"
from brand import BASE, HOST, NAME, SHORT, TAGLINE, SITE_BRAND, FORMERLY, LEGACY_BASE, formerly_note, WIN_INSTALLER_NOTE
from brand import html as brand_html
from urllib.parse import quote


def _check_counts() -> tuple:
    """`(checks, lanes)` read from the exported dataset.

    The count was hardcoded in nine places and went stale the moment the engine
    gained a lane. It is a fact about the product, so it is read from the
    product's own exported data and interpolated everywhere.
    """
    import csv
    path = pathlib.Path(__file__).resolve().parent.parent / "data" / "checks.csv"
    with path.open() as fh:
        rows = list(csv.DictReader(fh))
    ai = sum(1 for r in rows if r["lane"] == "ai")
    return len(rows), len({r["lane"] for r in rows}), ai


#: The AI-visibility lane is counted separately because the homepage leads on it.
#: Same reason as the total: it is a fact about the product, read from the
#: product's own exported catalogue rather than typed into prose that goes stale
#: the next time a check is added.
N_CHECKS, N_LANES, N_AI_CHECKS = _check_counts()


def speed_words(seconds: float) -> str:
    """How long an audit of this site took, in the one form the site uses everywhere (CEO, 19 October 2026). The
    site cites several real runs of the same site (53 to 57 s on 17 October; 53.8 s on the installed 1.3.111 on 19
    October), so quoting each run's own seconds put two numbers in front of one reader. "Under a minute" is true of
    every one of them; a run of a minute or more says its real seconds instead of claiming it."""
    return "under a minute" if seconds < 60 else f"{round(seconds)} seconds"


def size_article(size: str) -> str:
    """The article before a download size, from its first spoken number."""
    first = int(size.split()[0].split(".")[0].replace(",", ""))
    while first >= 1000:
        first //= 1000
    return "an" if first in (8, 11, 18) or 80 <= first < 90 or 800 <= first < 900 else "a"


def _competitors() -> dict:
    """Every competitor row, keyed by slug.

    Same reason as the check count. Competitor prices were written into the
    prose of six pages, and an August 2026 check found four of them stale: one
    quoting a tier that no longer exists. A price is a fact about someone
    else's product, so it lives in one file and is interpolated.
    """
    import csv
    path = pathlib.Path(__file__).resolve().parent.parent / "data" / "competitors.csv"
    with path.open() as fh:
        return {r["slug"]: r for r in csv.DictReader(fh)}


COMPETITORS = _competitors()


def _agencies() -> dict:
    """Published agency prices, keyed by slug: the OTHER thing a buyer compares against.

    The competitor table answers "which tool?". It cannot answer the question
    most people actually arrive with, which is "should I buy a tool at all, or
    pay somebody to do this?" Those are different orders of magnitude and the
    site was silent on the second one.

    Two kinds of row live here and they are not interchangeable, which is why
    `kind` exists rather than one undifferentiated price column:

      * `published_price`: a named company's own price for its own service. A
        hard fact with a URL.
      * `survey_average` / `survey_mode`. What a third party reports about a
        market. Softer, older, and quoted as somebody else's finding.

    ⚠️ THE DATE COLUMN MEANS TWO DIFFERENT THINGS AND BOTH ARE HONEST. For a
    published price it is the day WE read their page. For a survey it is the
    day THEY published, because a two-year-old survey re-read today is still a
    two-year-old survey, and stamping it with today's date would be the exact
    freshness lie `price_note_html` was written to prevent.
    """
    import csv
    path = pathlib.Path(__file__).resolve().parent.parent / "data" / "agencies.csv"
    with path.open() as fh:
        return {r["slug"]: r for r in csv.DictReader(fh)}


AGENCIES = _agencies()


def agency_amount(slug: str) -> str:
    """The agency figure as money: "$8,600", not "$8600".

    The CSV stores a bare integer so it can be divided; every page that prints
    it needs the separator, and a template that formats it by hand is a
    template that will one day forget.
    """
    return "${:,}".format(int(AGENCIES[slug]["amount"]))


def agency_multiple(slug: str) -> int:
    """How many Docket licenses fit inside one agency charge, rounded DOWN.

    Down, always: the figure is an argument in our own favor, so it rounds the
    way that understates it. $8,600/mo against $349 is 24.6, published as 24.
    """
    return int(int(AGENCIES[slug]["amount"]) // LATER_PRICE)


def agency_note_html() -> str:
    """The provenance line that must appear wherever an agency figure does.

    Same rule as competitor prices, with one addition: a survey is labelled as a
    survey and dated to ITS publication, so a reader can see that the $3,209 is
    somebody else's 2024 finding and the $8,600 is a price on a page today.
    """
    published = [a for a in AGENCIES.values() if a["kind"] == "published_price"]
    surveys = [a for a in AGENCIES.values() if a["kind"].startswith("survey")]
    parts = []
    for a in published:
        parts.append(f'<a href="{a["source"]}" rel="nofollow noopener">{a["name"]}</a>\u2019s '
                     f'own published price, read {a["checked"]}')
    seen = set()
    for a in surveys:
        if a["source"] in seen:
            continue
        seen.add(a["source"])
        parts.append(f'<a href="{a["source"]}" rel="nofollow noopener">{a["name"]}</a>, '
                     f'published {a["checked"]}')
    return ('<p class="note"><strong>Where these come from:</strong> '
            + "; ".join(parts) + '. Docket gives you the audit and the fixes '
            'written out; you or your developer make the changes.</p>')


def price(slug: str) -> str:
    """The published price for a competitor, with en dashes for ranges.

    ⚠️ THIS REPLACED EVERY HYPHEN, NOT JUST THE ONE IN A RANGE. The docstring
    has always said "for ranges" and the code said `.replace("-", "–")`, which
    is a different thing. It just had nothing to bite on, because every note in
    the dataset happened to be digits either side of a dash. The first note
    containing a hyphenated word rendered "one-time" as "one–time" on a live
    page.

    A range is a hyphen with a digit before it and a digit or a currency symbol
    after it. These notes are written "$18-$42", so the character after the
    dash is usually "$" rather than a digit. The first attempt at this fix
    required digits on both sides and silently un-dashed ten of the fourteen
    rows; it was caught by diffing every rendered price against the previous
    output rather than spot-checking one.
    """
    return re.sub(r"(?<=\d)-(?=[$\d])", "–", COMPETITORS[slug]["price_note"])


def rival_monthly_range(slug: str) -> tuple:
    """(low, high) monthly dollars from a row's price note, as strings, so prose
    quoting a rival's plan range interpolates it instead of typing it."""
    m = re.match(r"\$(\d+)-\$(\d+)/mo", COMPETITORS[slug]["price_note"])
    return (m.group(1), m.group(2)) if m else ("", "")


def price_anchor_html() -> str:
    """One line beside a buy button: what the alternatives cost, and when read.

    Matthew's plan, 2026-09-24: "Price beside the button". Built from
    competitors.csv so it cannot say a number the comparison table does not,
    and dated because a rival price without a date reads as current forever
    (`verify_competitive_claims.py`). Screaming Frog is its one annual tier;
    Ahrefs is the range of plans that include Site Audit, low end first. The
    less flattering way to state it, per the file's standing rule.
    """
    sf = COMPETITORS["screaming-frog"]
    ah = COMPETITORS["ahrefs-site-audit"]
    lo, hi = rival_monthly_range("ahrefs-site-audit")
    # Each price with its own reading date. This took max() of the two and printed one date, so a price read on
    # 8 October was labelled "read 28 October" (Matthew's full audit, 2026-11-04, row 19).
    import datetime as _dt

    def _day(iso):
        d = _dt.date.fromisoformat(iso)
        return f"{d.day} {d:%B %Y}"
    if sf["price_checked"] == ah["price_checked"]:
        when = f"Their prices read {_day(sf['price_checked'])}."
    else:
        when = (f"Screaming Frog&rsquo;s price read {_day(sf['price_checked'])}, "
                f"Ahrefs&rsquo; {_day(ah['price_checked'])}.")
    # The shared buy block already gives our price above the comparison.
    return ('<p class="hero-note price-anchor">'
            f'Screaming Frog is ${sf["annual_low"]} a year. '
            f'Ahrefs plans with Site Audit run ${lo}&ndash;${hi} a month. '
            f'<span class="qual">{when}</span></p>')


#: A real report, exported from a real audit by the shipped app's own PDF
#: writer. The hero's second button used to be "Download for Mac", which hands
#: a first-time visitor a 22 MB app that will not audit anything without a key.
SAMPLE_REPORT = "/assets/docket-sample-report.pdf"
SAMPLE_REPORT_URL = BASE + SAMPLE_REPORT
# Installed apps accept only the original host. Keep this separate from reader links.
APP_SAMPLE_REPORT_URL = LEGACY_BASE + SAMPLE_REPORT
#: Every sample link is drawn only when the file is actually in site/assets —
#: a button to a 404 is worse than no button, and the PDF is published in its
#: own commit once it has been read end to end.
HAS_SAMPLE = (SITE / SAMPLE_REPORT.lstrip("/")).exists()


#: Our link server (the CEO's kerr-affiliate-hub Worker).
HUB = "https://kerr-affiliate-hub.kerrco.workers.dev"


def checkout_url(src: str) -> str:
    """The buy link, tagged with where it was clicked.

    The site's /buy/ page forwards to our hub. The hub makes a Dodo checkout
    with the founding code applied while Dodo honors it, passes affiliate ids through,
    records `via_buy=1` and `src` with the payment, and falls back to the plain
    payment link (CHECKOUT) if the code is refused or Dodo is unreachable, so it
    never dead-ends. Before this the button went straight to CHECKOUT with
    `metadata_src`, and a founding buyer had to find and type the code.
    """
    return f"/buy/?src={src}"



def _bundle() -> dict:
    import json as _json
    b = _json.loads((DATA / "bundle.json").read_text(encoding="utf-8"))
    assert b["separate_total"] == sum(b["list_prices"].values())
    assert set(b["apps"]) == set(b["list_prices"]) == set(b["sale_prices"])
    return b


def _usd(x: float) -> str:
    return f"${x:,.2f}" if x != int(x) else f"${int(x):,}"


def founding_open() -> bool:
    """The founding (Black Friday) prices hold until bundle.json's founding_ends_at; a rebuild after it drops them."""
    import datetime as _dt
    ends = _dt.datetime.fromisoformat(_bundle()["founding_ends_at"].replace("Z", "+00:00"))
    return _dt.datetime.now(_dt.timezone.utc) < ends


def founding_last_day() -> str:
    """The last day of the sale as a person in the US reads it: founding_ends_at less eight hours (Pacific)."""
    import datetime as _dt
    ends = _dt.datetime.fromisoformat(_bundle()["founding_ends_at"].replace("Z", "+00:00")) - _dt.timedelta(hours=8)
    return f"{ends.day} {ends:%B}"


def app_price(app: str) -> str:
    """Use the shared app offer, retaining the historical launch replay."""
    if founding_open():
        b = _bundle()
        lp = b["list_prices"][app]
        return f"{_usd(b['sale_prices'][app])} through {FOUNDING_END_DAY_US}, then {_usd(lp)}"
    return OFFER["labels"]["checkengine" if app == "Docket SEO" else app.lower()].rstrip(".")


def bundle_link(src: str, button: str, *, lead: str = f"All three apps, {NAME}, Crisp and Outlier,",
                sale_price: bool = False) -> str:
    """One line offering the three-app bundle through the hub, with nofollow (a sister product)."""
    b = _bundle()
    opened = founding_open()
    price = (f"for {_usd(b['founding_price'])} once through {FOUNDING_END_DAY_US}. Then {_usd(b['standard_price'])}"
             if opened else OFFER["labels"]["bundle"])
    if sale_price and not opened:
        price = ('<span class="offer-slot bundle-slot" data-kc-cta><span data-checkout-price="bundle" '
                 f'data-list-cents="{round(b["standard_price"] * 100)}">{price}</span></span>')
    return (f'<a href="{b["url"]}?src={src}" rel="nofollow" data-ev="Buy" data-ev-button="{button}">'
            f'{lead} {price}</a>')

# Filled by the page builders for the /dl/ forwarder's allow-list.
DOWNLOAD_TARGETS: set[str] = set()


def download_url(src: str, to: str = "") -> str:
    """Link to our download page, which starts the file through the hub."""
    target = to or DMG
    DOWNLOAD_TARGETS.add(target)
    return f"/dl/?src={src}&to={target}"


def price_req_html() -> str:
    """What the app runs on, directly under the price.

    The Product Hunt rehearsal of 2026-09-30 found the requirement 1,007px
    down the homepage at 1280x800 and 1,340px down at 375, both below the
    fold, and absent from the AI crawler checker. A Windows or Intel visitor
    could reach Buy without ever reading it. The price is where the decision
    is made, so the requirement sits there, wherever a price is shown.
    """
    return f'<p class="price-req">For {PLATFORMS}</p>'


def download_buttons(mac_src: str, win_src: str, *, size: str = "", both: bool = False) -> str:
    """Shared free Mac and Windows buttons, with the existing installer routes."""
    # The normal CTA follows the visitor's OS. The welcome strip shows both.
    mac_class = "" if both else (" dl-mac" if WINDOWS else "")
    win_class = "" if both else " dl-win"
    mac = installer_link(mac_src, css=f"btn-ghost{size}{mac_class}")
    win = installer_link(win_src, to=WIN_SETUP, css=f"btn{size}{win_class}") if WINDOWS else ""
    return mac + win


def installer_link(src: str, action: str = "Download", *, to: str = "", css: str = "",
                   strong: bool = False) -> str:
    """Keep the visible and accessible system labels tied to the installer."""
    target = to or DMG
    system = {DMG: "Mac (Apple silicon)", INTEL_DMG: "Mac (Intel)", WIN_SETUP: "Windows"}[target]
    label = escape(action.replace("{system}", system) if "{system}" in action else f"{action} for {system}")
    classes = f' class="{css}"' if css else ""
    text = f"<strong>{label}</strong>" if strong else label
    return (f'<a{classes} href="{download_url(src, to=target)}" aria-label="{label}" '
            f'data-ev="Download" data-ev-button="{src}">{text}</a>')


#: One plain line on what the free version gives, set beside a Download button (CEO, 18 Dec 2026, Matthew: "more downloads
#: and clicks and people using it"). The words follow FREE_STRONG and FREE_REST on the home page: no account, no time limit,
#: the score and every problem by name, the worst one in full.
def free_dl_line() -> str:
    return ('<p class="free-dl-line"><strong>Free, with no account and no time limit.</strong> '
            'You get your score and every problem by name, and the worst one in full with its fix.</p>')


def free_download_row(src: str) -> str:
    """The free Download button for the visitor's system with the line on what it gives, for a first screen.
    The tags are the page's own, so the hub counts each placement apart."""
    mac_src, win_src = tag(src, "-free"), tag(src, "-free-win")
    # Both are filled buttons: this is the one thing the first screen asks for. The system classes are the ones
    # download_buttons uses, so a Windows visitor sees the Windows button first and an unknown system sees both.
    mac = installer_link(mac_src, css="btn btn-lg" + (" dl-mac" if WINDOWS else ""))
    win = installer_link(win_src, to=WIN_SETUP, css="btn btn-lg dl-win") if WINDOWS else ""
    return f'<div class="free-dl" data-kc-cta><div class="hero-cta">{mac}{win}</div>{free_dl_line()}</div>'


PRO_VALUE = "Pro shows how to fix every problem, gives you code to paste, and lets you export a PDF report."

#: The offer line of a price box: today's price and, while a sale runs, the price that follows it (Matthew, 2026-12-23).
#: One box holds both sentences and keeps the room of the longest pair, so a sale change moves neither Buy nor Download.
def _then(tag: str = "span") -> str:
    return (f'<wbr><{tag} data-sale-then{"" if OFFER["then"] else " hidden"}>'
            f'{" " + OFFER["then"] if OFFER["then"] else ""}</{tag}>')


def sister_then(slug: str) -> str:
    """Reuse the shared label only when the whole price schedule agrees."""
    if FOUNDING_OPEN:
        return ""
    if all(o["sisterThen"][slug] == o["then"] for o in OFFER["offers"]):
        return _then()
    later = OFFER["sisterThen"][slug]
    return (f'<wbr><span data-sister-then="{slug}"{"" if later else " hidden"}>'
            f'{" " + later if later else ""}</span>')


def price_line() -> str:
    return ('<p class="price-line"><span class="offer-slot offer-then" data-kc-cta><span>'
            f'<span data-offer-copy="sentence">{price_sentence()}</span>{_then()}</span></span></p>')


def checkout_line(tag: str = "span") -> str:
    """The clock replaces the label, sale-only period and following price independently."""
    text = price_sentence() if FOUNDING_OPEN else OFFER["text"]
    hidden = "" if OFFER["sale"] else " hidden"
    return (f'<{tag} data-checkout-price="checkengine">{text}</{tag}>'
            f'<{tag} data-offer-once{hidden}>.</{tag}>{_then(tag)}')


def checkout_cta(src: str, *, label: str = "Buy Docket", big: bool = True, details: bool = True) -> str:
    size = " btn-lg" if big else ""
    # A relative count would grow stale on a static page with scripts blocked.
    clock = OFFER["deadline"]
    hidden = "" if clock else " hidden"
    time = f'<small data-checkout-time{hidden}>{clock}</small>' if details else ""
    price = f'<span class="offer-slot offer-then"><span>{checkout_line("strong")}</span></span>'
    return (f'<div class="checkout-cta" data-kc-cta><div class="checkout-price">{price}{time}</div>'
            f'<a rel="nofollow" class="btn{size} buy-btn" href="{checkout_url(src)}" data-ev="Buy" '
            f'data-ev-price="{PRICE_TODAY}" data-ev-button="{src}">{label}</a></div>')


def buy_block(src: str, *, sample: bool = True, big: bool = True,
              anchor: bool = True, refund: bool = True, refund_link: bool = True,
              try_free: bool = False, try_app: str = "", phone: bool = True,
              sale_first: bool = False, free_line: bool = False) -> str:
    """Buy button, founding offer, what the alternatives cost, the refund.

    One definition, because the buy path is now on every kind of page and a
    copy per page is how the founding code, the price and the refund window
    would drift apart. `src` names the placement for the checkout's metadata
    and the analytics event.
    """
    size = " btn-lg" if big else ""
    requirements = (price_req_html() +
                    '<p class="price-req">Priced in US dollars. Checkout shows your currency and any local tax.</p>')
    # data-kc-cta: the round chat button hides itself while it would cover any part of this box.
    out = [f'<div class="buy-block{"" if big else " compact"}" data-kc-cta>']
    if sale_first:
        out.append(checkout_cta(src, big=big))
    else:
        out.append(f'{price_line()}{requirements}')
    actions = []
    if not sale_first:
        actions.append(f'<a class="btn{size} buy-btn" href="{checkout_url(src)}" data-ev="Buy" '
                       f'data-ev-price="{PRICE_TODAY}" data-ev-button="{src}">Buy Docket</a>')
    if try_app:
        # Since 1.3.96 the app itself is free to try (from 1.3.102: the score, the
        # per-area counts and the top problem in full), so that is the free thing beside Buy now.
        # `try_app` is the download's tag. CEO, 2026-10-01: Monday's visitors
        # should see the free path above the fold.
        actions.append(download_buttons(try_app, src + "-win", size=size))
    elif try_free:
        # The one thing a visitor can try without paying, beside the button
        # that asks them to pay (CEO's revenue pass, 2026-09-29).
        actions.append(f'<a class="btn-ghost{size}" href="/tools/ai-crawler-checker/" data-ev="Free check" '
                   f'data-ev-button="{src}">Free: can ChatGPT read your site?</a>')
    if sample and HAS_SAMPLE:
        actions.append(f'<a class="btn-ghost{size}" href="{SAMPLE_REPORT}" data-ev="Sample report" '
                   f'data-ev-button="{src}">See a full sample report</a>')
    if actions:
        out.append('<div class="hero-cta">' + ''.join(actions) + '</div>')
        if try_app and free_line:
            out.append(free_dl_line())
    if sale_first:
        out.append(requirements)
    if try_app and WINDOWS:
        out.append(f'<p class="mac-alt hero-note">On a Mac? {installer_link(src + "-mac", "Get the app")}.</p>')
    if try_app and phone:
        out.append(PHONE_LINK)
    if FOUNDING_LINE:
        out.append(f'<p class="hero-note founding-note"{FOUNDING_UNTIL}>{FOUNDING_LINE}</p>')
    if anchor:
        out.append(price_anchor_html())
    if refund:
        # `refund_link=False` for a page inside a registered link experiment,
        # where a new internal link would change the thing being measured.
        tail = ('. <a href="/legal/refunds/">Refund policy</a>' if refund_link else "")
        out.append(f'<p class="hero-note"><strong>{REFUND_DAYS} days, no conditions, no questions '
                   f'asked</strong>{tail}</p>')
    out.append('</div>')
    return "".join(out)


def tag(base: str, suffix: str = "") -> str:
    """A /buy/ or /dl/ tag of at most 60 characters (both pages keep only the first 60). Cuts the page part,
    never the ending, so a long page's Mac, Intel and Windows tags stay apart. Tags that already fit are
    unchanged."""
    return base[:60 - len(suffix)] + suffix


def buy_strip(src: str) -> str:
    """The quiet ending for a guide: one line. Matthew's plan, 2026-09-24:
    how-to and learn pages end with Buy and a sample report.

    CEO, 2026-10-05: the free download comes first. Someone who searched "free
    SEO audit tools" read to the end of that page and found one way to pay and
    no way to try. The content standard says the next step is the free
    download with Buy beside it, so the strip leads with a download through
    the hub's counted /dl link (src = the page's tag + "-try-free"), names the
    Intel build when there is one, and keeps the price, pay-in-four and the
    refund next to Buy."""
    try_src = tag(src, "-try-free")
    intel_src = tag(src, "-try-free-intel")
    intel = (f'<span class="dl-mac"> &middot; {installer_link(intel_src, to=INTEL_DMG)}</span>'
             if INTEL else "")
    win_src = tag(src, "-try-free-win")
    win = ('<span class="dl-win"><span class="dl-mac"> &middot; </span>'
           f'{installer_link(win_src, to=WIN_SETUP, css="dl-win", strong=True)}</span>'
           if WINDOWS else "")
    sample = (f' &middot; <a href="{SAMPLE_REPORT}" data-ev="Sample report" data-ev-button="{src}">'
              f'See a sample report</a>' if HAS_SAMPLE else "")
    # The founding part carries its own separator, so the page's switch can remove it whole at FOUNDING_ENDS_AT.
    founding = (f'<span{FOUNDING_UNTIL}> &middot; {founding_price_sentence()} '
                f'{CHECKOUT_HELP}</span>'
                if FOUNDING_OPEN else "")
    strip = (f'<aside class="buy-strip"><p>{installer_link(try_src, css="dl-mac", strong=True)}{intel}{win}: your score and '
            f'every problem by name, worst first, with the worst one in full &middot; '
            f'<a href="{checkout_url(src)}" data-ev="Buy" data-ev-price="{PRICE_TODAY}" '
            f'data-ev-button="{src}">Buy Docket</a>, {REFUND_DAYS}-day refund'
            f'{sample}{founding if FOUNDING_OPEN else " &middot; " + price_sentence()}</p></aside>')
    return offer_fragment(strip) if SITE_BRAND == "checkengine" and not FOUNDING_OPEN else strip


#: Pages that also say what the free version gives, in one short line just above their answer box (CEO, 18 Dec 2026).
#: The box itself is held under 30 words and immediately before the first section (scripts/test_answer_box_1205.py), and
#: it has room for only four more, so the line comes before it and the other words belong to the answer.
FREE_SHORT_LINE = ('<p class="free-dl-line"><strong>Check Engine SEO is free to try, no account:</strong> '
                   'your score and every problem by name.</p>')
FREE_LINE_PAGES = {("best", "screaming-frog-alternatives"), ("learn", "what-is-claudebot")}


def answer_box(src: str) -> str:
    """The short try and buy box after an article's opening answer."""
    src = src[:60 - len("-answer-try-free-win")] + "-answer"
    return (f'<aside class="callout compact answer-box"><div class="hero-cta">'
            f'{download_buttons(src + "-try-free", src + "-try-free-win")}'
            f'<a class="btn buy-btn" href="{checkout_url(src)}" data-ev="Buy" data-ev-price="{PRICE_TODAY}" '
            f'data-ev-button="{src}">Buy Docket</a></div>'
            f'<p>{price_sentence()} {REFUND_DAYS}-day refund.</p></aside>')


#: The AI crawlers whose robots.txt access the app reports by name. test_top_buy.py holds this to the app's own list.
APP_CRAWLERS = frozenset("""GPTBot OAI-SearchBot ChatGPT-User ClaudeBot Claude-SearchBot Claude-User PerplexityBot
    Perplexity-User Google-Extended Applebot-Extended Amazonbot Bytespider meta-externalagent CCBot Meta-ExternalFetcher
    Meta-WebIndexer MistralAI-Index MistralAI-Training GoogleOther Google-CloudVertexBot ShapBot Shap-User""".split())

def two_app_crawlers(slug: str) -> tuple[str, str]:
    """Two crawlers the app does report, for a page about one it does not: the line must not promise a result for that
    one. They differ from page to page, so 151 pages do not carry one sentence."""
    known = ("GPTBot", "ClaudeBot", "PerplexityBot", "Google-Extended", "Amazonbot", "Bytespider", "CCBot", "OAI-SearchBot")
    assert APP_CRAWLERS.issuperset(known)
    first, step = divmod(zlib.crc32(slug.encode()) % (len(known) * (len(known) - 1)), len(known) - 1)
    return known[first], known[(first + step + 1) % len(known)]


def top_buy_line(cat: str, slug: str, h1: str) -> str:
    """What the app does about the page's own question, or "" for a page that already has Buy near its top."""
    if cat == "ai-crawlers":
        return (f"Docket reads your site\u2019s robots.txt and shows whether it blocks {h1}." if h1 in APP_CRAWLERS else
                f"Docket shows whether your site blocks {' or '.join(two_app_crawlers(slug))}.")
    return {
        "ai-crawlers/hosts": "Docket asks your site for its homepage the way AI crawlers do and shows any your host turns away.",
        "checks": f"Docket runs {'this and ' + str(N_CHECKS - 1) + ' other' if slug else 'all ' + str(N_CHECKS)} checks on your "
                  "site, then gives you the fix for each problem, worst first.",
        "index/ai-crawler-blocking-2026-10": "Docket reads your site\u2019s robots.txt and shows which AI crawlers it blocks.",
        "index/ai-directives": "Docket reads your site\u2019s robots.txt and shows any AI rule in it that does nothing.",
        "index/llms-txt-adoption-2026-10": f"Docket checks your site for an llms.txt file, along with {N_CHECKS - 1} other checks.",
        "tools/": "Need more than 25 pages? Docket checks your whole site and gives you the fix for each problem, worst first.",
        "tools/title-ii-date": f"Docket shows how your website does in search: {N_CHECKS} checks, then the fix for each problem, "
                               "worst first.",
    }.get(cat if cat in ("checks", "ai-crawlers/hosts") else f"{cat}/{slug}", "")


def with_top_buy(body: str, cat: str, slug: str, h1: str) -> str:
    """`body` with one line and a priced Buy button straight after its opening answer (22 December 2026)."""
    line = top_buy_line(cat, slug, h1)
    if not line:
        return body
    src = tag("-".join(p for p in (cat.replace("/", "-"), slug.replace("/", "-")) if p), "-top-buy")
    # This is the only Buy button without a separate price line in its panel.
    price = f'<span class="offer-slot offer-then"><span>{checkout_line()}</span></span>'
    block = (f'<div class="top-buy" data-kc-cta><p>{line}</p>'
             f'<a class="btn buy-btn" href="{checkout_url(src)}" data-ev="Buy" data-ev-price="{PRICE_TODAY}" '
             f'data-ev-button="{src}">Buy Docket{price}</a></div>')
    end = body.find("</p>", max(body.find('<p class="lede"'), 0))
    if end < 0:
        raise SystemExit(f"/{cat}/{slug}/ has no opening paragraph to put Buy after")
    return body[:end + 4] + block + body[end + 4:]


def next_step_block(src: str, *, short: bool = False) -> str:
    """The next step for a page that has none: Download, Buy beside it, and the
    price, the pay-in-four line, the refund and the Macs it runs on at the button.

    CEO, 2026-10-09 (CONTENT-STANDARD rule 2): /vs/, /how-to/, /learn/, /best/
    and /for/ each had 0 hub /dl and 0 /buy links. Every article page ends in this
    block (buy_strip), and the section hubs, which are where a visitor lands to
    choose, ended in nothing. `src` is the page's tag ("hub-vs"); the free
    download is counted as `<src>-try-free`, and `<src>-try-free-intel` for Intel."""
    intel = (f'<p class="intel-dl dl-mac">Intel Mac? {installer_link(src + "-try-free-intel", "Get the app", to=INTEL_DMG)}</p>'
             if INTEL and not short else "")
    # `short` is for the small support pages (/help/, /support/, /faq/): the whole block is most of such a page, and the
    # lint's near-duplicate check (28% shared 8-word shingles) failed them against 50 pages on 24 Nov 2026. It keeps the
    # price, both buttons and the refund (CONTENT-STANDARD rule 3) and drops the rival-price anchor, the sample-report
    # button, the phone link and the Intel line, which every other page already carries.
    extra = {"anchor": False, "sample": False, "phone": False} if short else {}
    return f"""
<div class="callout compact" id="try">
{buy_block(src, big=False, try_app=src + "-try-free", **extra)}
{intel}
</div>"""


def with_next_step(body: str, src: str, *, short: bool = False) -> str:
    """`body` with the next-step block after its opening paragraph, so it is in the
    first screen of a hub and not at the end of a long list."""
    i = body.find("</p>")
    block = next_step_block(src, short=short)
    return body if "id=\"try\"" in body else (body[:i + 4] + block + body[i + 4:] if i != -1 else block + body)


def price_note_html() -> str:
    """The dated caveat that must appear wherever competitor prices are shown.

    Ten competitor prices fed the homepage, the download page's three-year cost
    table and every comparison page, and not one carried a date. An undated
    price sits next to Docket's own price and reads as current forever.

    Only what was actually read from a vendor's page on a given day is dated
    here. Sitebulb's desktop pricing defeated every HTTP fetch (the prices are
    written in by script, so the markup carries placeholders), and it was
    listed as unread rather than quietly stamped, because a fetch that returns
    nothing is blindness, not a price. It was read on 2026-08-10 through
    `docket-render`, the WebKit helper Docket ships for JavaScript crawling:
    the tool built to see client-rendered pages can see this one.

    All ten are dated now, which is why the shared-date branch below exists.
    Ten separate "checked on" stamps of the same date is a paragraph nobody
    finishes reading.

    **One figure here is derived, not read.** Sitebulb's yearly totals are not
    in the DOM at all; a billing toggle rewrites them client-side and the
    pre-toggle markup holds only the monthly rates. The annual pair is their
    monthly price less the 15% their own page advertises for yearly plans, and
    the note says so in the same breath rather than presenting arithmetic as a
    quotation.
    """
    checked = [(c["name"], c["price_checked"], c["price_source"])
               for c in COMPETITORS.values() if c.get("price_checked")]
    unchecked = [c["name"] for c in COMPETITORS.values() if not c.get("price_checked")]
    dates = {when for _, when, _ in checked}
    if checked and len(dates) == 1:
        links = "; ".join(f'<a href="{url}" rel="nofollow noopener">{name}</a>'
                          for name, _, url in sorted(checked))
        head = (f'<strong>Read from each vendor\'s own pricing page on '
                f'{dates.pop()}:</strong> {links}.')
    else:
        parts = [f'{name} checked {when} '
                 f'(<a href="{url}" rel="nofollow noopener">source</a>)'
                 for name, when, url in sorted(checked)]
        body = "; ".join(parts) if parts else "none checked recently"
        head = (f'<strong>Checked against the vendor\'s own pricing page:'
                f'</strong> {body}.')
    tail = ""
    if unchecked:
        # A count, not a list of names. The names are the wrong words to put
        # beside a price table, and the honest content is the number and the
        # instruction — the reader needs to know how much of this to trust and
        # what to do about it, not which vendors we ran out of time on.
        #
        # Singular is not decoration here. At len == 1 the plural read "The
        # other 1 were last confirmed earlier", which is the same defect as the
        # "Only 0%" this codebase already fixed once: a template that nobody
        # ran with the awkward number in it. It is unreachable at ten of ten
        # checked, and reachable the day an eleventh competitor is added —
        # which is exactly when nobody will be reading this line.
        tail = (' One other was last confirmed earlier and may have moved.'
                if len(unchecked) == 1 else
                f' The other {len(unchecked)} were last confirmed earlier and '
                f'may have moved.')
    return (f'<p class="price-caveat">{head}{tail} '
            f'Prices change; check before you buy, and tell us if one here is '
            f'wrong.</p>')

#: The current build. One place, because a download link that 404s is the
#: single worst bug a product site can have.
RELEASE = _facts.release_tag()


def recorded_with(engine: str) -> str:
    """" 1.3.160" for a caption, but only once the recorded build IS the release. A page may not name a build nobody can
    download (verify_version_strings), so a recording made from the build about to ship says no number until it ships; the
    number then appears by itself."""
    return f" {engine}" if engine == RELEASE.lstrip("v") else ""


#: Releases with a known issue in the AI-crawler server check, and the note the
#: pages about that check show while one of them is the current release.
#: ⚠️ THE NOTE NAMES NO LATER VERSION and switches itself off: the version gate
#: refuses any version string but the current one, and a note that outlived the
#: fix would tell readers the fixed release has the bug. When the fix ships,
#: RELEASE moves on, the note goes, and the corrections page takes the entry.
EDGE_CLOUDFLARE_ISSUE_IN = ("v1.3.111",)


def known_issue_edge_cloudflare() -> str:
    """Docket 1.3.111's server check can call AI crawlers refused on a Cloudflare
    site that is only verifying where the request comes from (measured 19 October
    2026; fixed in the next release)."""
    if RELEASE not in EDGE_CLOUDFLARE_ISSUE_IN:
        return ""
    v = RELEASE.lstrip("v")
    return (
        '<div class="callout">\n<div class="callout-title">Known issue in Docket ' + v + '</div>\n'
        "<p>On some Cloudflare sites, Docket " + v + " can report AI crawlers as refused when Cloudflare "
        "is only checking where the request comes from. Cloudflare checks real crawlers by their network "
        "address, so Docket's test request, sent from your own computer, can be challenged or turned away "
        "while the real crawler is served. The fix is in the next release. Until then, if Docket says AI "
        "crawlers are refused on a Cloudflare site, and Googlebot was refused too or the answers were "
        "challenges, look at Cloudflare's security events before you change anything.</p>\n</div>\n"
    )
REPO = "https://github.com/mattkerr09/docket-site"
#: The two store listings (CEO job 4, live by 2026-11-07): the Windows app in the Microsoft Store (free, the licence
#: bought in the app) and the free Chrome add-on that checks the page you are on.
MS_STORE = "https://apps.microsoft.com/detail/xpdf21r6w95n99?cid=docketseo-download"
CHROME_ADDON = ("https://chromewebstore.google.com/detail/docket-seo-check-for-this/pbmopklklnjhoefinjmjhhemjmefcppm"
                "?utm_source=docketseo&utm_medium=tools")
#: The contact channel, and the only one verified to receive anything. The
#: footer advertised hello@docketseo.app on all 25 pages; the domain has no MX
#: record and its address record is GitHub Pages, port 25 closed, so every
#: message bounced to a sender we never heard from. lint.py now resolves the
#: domain of any mailto: on the site and fails when it cannot accept mail.
ISSUES = f"{REPO}/issues"
DMG_NAME = _facts.dmg_name()
DMG = f"{REPO}/releases/download/{RELEASE}/{DMG_NAME}"
#: THE INTEL MACS BUILD (from 1.3.98). Empty until a release publishes it and
#: collect_updater.py records it, which happens only after the DMG has run on
#: a real Intel Mac (docket-app intel-dmg-check.yml). Every sentence about
#: which Macs Docket runs on reads INTEL, so they all change together, in the
#: same deploy as the Intel download link, and never before it.
INTEL_DMG_NAME = _facts.intel_dmg_name()
INTEL = bool(INTEL_DMG_NAME)
INTEL_DMG = f"{REPO}/releases/download/{RELEASE}/{INTEL_DMG_NAME}" if INTEL else ""
INTEL_DMG_SIZE = _facts.intel_dmg_size_str()
#: "{MACOS}+ · {MAC_HW}"
MAC_HW = "Apple silicon or Intel" if INTEL else "Apple Silicon"
#: "For {MACS}, {MACOS} or later"
MACS = "Macs with Apple silicon or Intel" if INTEL else "Apple Silicon Macs"
#: THE WINDOWS INSTALLER. Empty until a release publishes one and collect_updater.py records it,
#: which happens only when docket-app's windows_release.py took it from a run that was SIGNED
#: (every executable Valid, signer CN exactly Kerr & Company LLC) and passed the customer path on a
#: clean Windows machine (install, free audit, a bad key answered by the licence server,
#: uninstall). Every sentence about Windows reads WINDOWS, so they all change together, in the same
#: deploy as the download link, and never before it. What the gate proved is all the pages say:
#: 64-bit Windows and the signature. Not a Windows version floor, not ARM, not SmartScreen.
WIN_SETUP_NAME = _facts.win_setup_name()
WINDOWS = bool(WIN_SETUP_NAME)
WIN_TAG = _facts.win_tag()
WIN_OWN_TAG = "win_tag" in _facts.download()
WIN_RELEASE = f"{REPO}/releases/download/{WIN_TAG}"
WIN_SETUP = f"{WIN_RELEASE}/{WIN_SETUP_NAME}" if WINDOWS else ""
WIN_SETUP_SIZE = _facts.win_setup_size_str()
WIN_PUBLISHER = "Kerr & Company LLC"
#: What there is no build of.
NO_BUILDS = ("" if WINDOWS else
             "There is no Windows build." if INTEL else "There is no Windows or Intel build.")


#: Marks a Windows desktop `win` on <html>, before the page paints, so the buy block leads with the Windows installer. A phone or
#: tablet is never `win` (an iPad reports a Mac, so a "Mac" with a touch screen is a tablet). Nothing is sent anywhere.
WIN_HEAD_JS = ("<script>(function(n){var u=n.userAgent||'';if(/iPhone|iPad|iPod|Android|Mobi/i.test(u)||"
               "(/Macintosh/.test(u)&&n.maxTouchPoints>1))return;if(/Windows NT/.test(u))"
               "document.documentElement.classList.add('win');else if(/Macintosh/.test(u))"
               "document.documentElement.classList.add('mac')})(navigator)</script>") if WINDOWS else ""


def windows_download(src: str, *, lead: str = "On Windows?") -> str:
    """One line offering the Windows installer, through the counted /dl link. "" before WINDOWS."""
    if not WINDOWS:
        return ""
    paragraph = (f'<p class="win-dl">{lead} {installer_link(src + "-windows", "Download Docket", to=WIN_SETUP)} '
            f'({WIN_SETUP_SIZE}, 64-bit, signed by {WIN_PUBLISHER}). Or '
            # The Store is the second option, never instead of the direct link: the direct link is the counted path
            # (hub /dl). Store installs are rated there, which the listing needs (CEO, 2026-11-08). cid tags the placement
            # for Partner Center's own acquisition report.
            f'<a href="{MS_STORE.split("?")[0]}?cid=docketseo-{src}" rel="noopener" data-ev="Download" '
            f'data-ev-button="{src}-msstore">get it from Microsoft</a>, the same app through the Microsoft Store.</p>')
    note = f'<p class="win-dl-note">{WIN_INSTALLER_NOTE}</p>' if SITE_BRAND == "checkengine" else ""
    return paragraph + note

#: Where a Windows waiting-list sign-up is posted and under which source. The source is the one the shared
#: widget this replaces used (host + "-windows"), so earlier sign-ups and new ones are ONE list, kept apart from
#: every other list on that server. See subscribe-worker/README.md.
WIN_WAIT_ENDPOINT = "https://kerr-subscribe.kerrco.workers.dev"
WIN_WAIT_SOURCE = "docketseo.app-windows"
WIN_WAIT_LINE = "Docket for Windows is on the way. Leave your email and we\u2019ll write once, the day it\u2019s ready."
WIN_WAIT_DONE = "Done. We\u2019ll write once, the day it\u2019s ready, and send nothing else."

_WIN_WAIT_JS = """(function () {
  var forms = document.querySelectorAll('form[data-win-wait]');
  if (!forms.length) return;
  // Only a visitor on Windows is shown it: everyone else gets no form, no request and no layout change.
  var uad = navigator.userAgentData, plat = (uad && uad.platform) || navigator.platform || '';
  if (!(/^win/i.test(plat) || /Windows NT/.test(navigator.userAgent || ''))) return;
  Array.prototype.forEach.call(forms, function (f) {
    var input = f.querySelector('input[type="email"]'), go = f.querySelector('button'),
        msg = f.querySelector('.win-wait-msg'), trap = f.querySelector('.win-wait-hp input');
    function say(t, bad) { msg.textContent = t; msg.className = 'win-wait-msg' + (bad ? ' is-bad' : ' is-ok'); }
    f.hidden = false;
    f.addEventListener('submit', function (e) {
      e.preventDefault();
      var email = (input.value || '').trim();
      if (!email || email.indexOf('@') < 1) { say('That address looks incomplete.', true); input.focus(); return; }
      if (trap && trap.value) { say(f.getAttribute('data-done'), false); return; }
      go.disabled = true; say('Saving\u2026', false);
      fetch(f.getAttribute('data-endpoint'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: email, source: f.getAttribute('data-source') })
      }).then(function (r) {
        return r.json().catch(function () { return {}; }).then(function (d) { return r.ok && !!d && d.ok === true; });
      }).then(function (ok) {
        if (!ok) { say('That did not save. Try again in a moment.', true); go.disabled = false; return; }
        f.querySelector('.win-wait-row').hidden = true;
        say(f.getAttribute('data-done'), false);
      }).catch(function () {
        say('Could not reach us just now. Check your connection and try again.', true);
        go.disabled = false;
      });
    });
  });
})();"""


def windows_waitlist(placement: str) -> str:
    """The Windows waiting-list form, for the home, download and pricing pages. Hidden until the script has
    seen a Windows visitor; posts only when the button is pressed, to the subscribe worker, with the
    address and the source and nothing else. `placement` only makes the field ids unique.
    Once WINDOWS, there is nothing to wait for: the same spot offers the installer instead."""
    if WINDOWS:
        return windows_download(placement)
    return f"""<form class="win-wait" data-win-wait data-endpoint="{WIN_WAIT_ENDPOINT}" data-source="{WIN_WAIT_SOURCE}"
  data-done="{WIN_WAIT_DONE}" novalidate hidden>
  <label class="win-wait-ask" for="win-wait-{placement}">{WIN_WAIT_LINE}</label>
  <div class="win-wait-row">
    <input id="win-wait-{placement}" name="email" type="email" inputmode="email" autocomplete="email"
      placeholder="you@example.com" required>
    <button type="submit" class="btn btn-ghost btn-sm">Tell me</button>
  </div>
  <div class="win-wait-hp" aria-hidden="true"><input name="website" type="text" tabindex="-1" autocomplete="off"></div>
  <p class="win-wait-msg" role="status" aria-live="polite"></p>
</form>
<script>{_WIN_WAIT_JS}</script>"""
#: The agency batch-edition interest list (CEO, 24 Nov 2026: a text-only page test before anything is built). The same
#: server and the same plain-address form as the Windows list, but shown to every visitor, because the question is not
#: which computer you use. Its own source keeps it apart from every other list. Nothing fires on page load.
AGENCY_WAIT_SOURCE = "checkengine-agency"

_INTEREST_JS = """(function () {
  var forms = document.querySelectorAll('form[data-interest]');
  Array.prototype.forEach.call(forms, function (f) {
    var input = f.querySelector('input[type="email"]'), go = f.querySelector('button'),
        msg = f.querySelector('.win-wait-msg'), trap = f.querySelector('.win-wait-hp input');
    function say(t, bad) { msg.textContent = t; msg.className = 'win-wait-msg' + (bad ? ' is-bad' : ' is-ok'); }
    f.addEventListener('submit', function (e) {
      e.preventDefault();
      var email = (input.value || '').trim();
      if (!email || email.indexOf('@') < 1) { say('That address looks incomplete.', true); input.focus(); return; }
      if (trap && trap.value) { say(f.getAttribute('data-done'), false); return; }
      go.disabled = true; say('Saving\\u2026', false);
      fetch(f.getAttribute('data-endpoint'), {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email: email, source: f.getAttribute('data-source') })
      }).then(function (r) {
        return r.json().catch(function () { return {}; }).then(function (d) { return r.ok && !!d && d.ok === true; });
      }).then(function (ok) {
        if (!ok) { say('That did not save. Try again in a moment.', true); go.disabled = false; return; }
        f.querySelector('.win-wait-row').hidden = true;
        say(f.getAttribute('data-done'), false);
      }).catch(function () {
        say('Could not reach us just now. Check your connection and try again.', true);
        go.disabled = false;
      });
    });
  });
})();"""


def interest_form(source: str, placement: str, ask: str, button: str, done: str) -> str:
    """A one-field interest list, shown to everyone. Posts only when the button is pressed, to the subscribe server,
    with the address and `source` and nothing else; with no script the plain form post still works (the server
    answers JSON). `placement` only makes the field id unique."""
    return f"""<form class="win-wait" data-interest method="post" action="{WIN_WAIT_ENDPOINT}"
  data-endpoint="{WIN_WAIT_ENDPOINT}" data-source="{source}" data-done="{done}" novalidate>
  <input type="hidden" name="source" value="{source}">
  <label class="win-wait-ask" for="interest-{placement}">{ask}</label>
  <div class="win-wait-row">
    <input id="interest-{placement}" name="email" type="email" inputmode="email" autocomplete="email"
      placeholder="you@example.com" required>
    <button type="submit" class="btn btn-ghost btn-sm">{button}</button>
  </div>
  <div class="win-wait-hp" aria-hidden="true"><input name="website" type="text" tabindex="-1" autocomplete="off"></div>
  <p class="win-wait-msg" role="status" aria-live="polite"></p>
  <p class="hero-note">How this is used: <a href="/legal/privacy/">see the privacy page</a>.</p>
</form>
<script>{_INTEREST_JS}</script>"""


#: The monthly update list: its own consent, kept apart from every older list. The server reads the site from the Origin
#: header, so the page sends the address and an empty trap field, nothing else. Wording approved with the list itself.
MONTHLY_ENDPOINT = f"{WIN_WAIT_ENDPOINT}/monthly"

_MONTHLY_JS = """(function () {
  Array.prototype.forEach.call(document.querySelectorAll('form[data-monthly]'), function (f) {
    var input = f.querySelector('input[type="email"]'), go = f.querySelector('button'),
        msg = f.querySelector('.win-wait-msg');
    function say(t, bad) { msg.textContent = t; msg.className = 'win-wait-msg' + (bad ? ' is-bad' : ' is-ok'); }
    f.addEventListener('submit', function (e) {
      e.preventDefault();
      if (!input.checkValidity()) { say('That address looks incomplete.', true); input.focus(); return; }
      go.disabled = true; say('Saving\u2026', false);
      fetch(f.action, { method: 'POST', body: new URLSearchParams(new FormData(f)) }).then(function (r) {
        return r.json().catch(function () { return {}; }).then(function (d) {
          if (r.ok && d && d.ok === true) {
            f.querySelector('.win-wait-row').hidden = true;
            say(f.getAttribute('data-done'), false);
            return;
          }
          say(r.status === 429 && d && typeof d.error === 'string' ? d.error
              : 'That did not save. Please try again in a moment.', true);
          go.disabled = false;
        });
      }).catch(function () {
        say('Could not reach us just now. Check your connection and try again.', true);
        go.disabled = false;
      });
    });
  });
})();"""


def monthly_box(placement: str) -> str:
    """One email a month. Posts only when the button is pressed; without a script the plain form post still works."""
    return f"""<form class="win-wait" data-monthly method="post" action="{MONTHLY_ENDPOINT}" novalidate
  data-done="Thanks. Before the first update we\u2019ll email you once to confirm. Nothing else comes until you click it.">
  <label class="win-wait-ask" for="monthly-{placement}"><strong>Get one short update a month.</strong> What changed in Docket
  that month, and what\u2019s next. One email a month, nothing else.</label>
  <div class="win-wait-row">
    <input id="monthly-{placement}" name="email" type="email" inputmode="email" autocomplete="email"
      autocapitalize="off" spellcheck="false" placeholder="you@example.com" required>
    <button type="submit" class="btn btn-ghost btn-sm">Sign me up</button>
  </div>
  <div class="win-wait-hp" aria-hidden="true"><input name="website" type="text" tabindex="-1" autocomplete="off"></div>
  <p class="win-wait-msg" role="status" aria-live="polite"></p>
  <p class="sub-fine">We email you once to confirm first. Every update has a one-click unsubscribe.
  <a href="/legal/privacy/">Privacy</a>.</p>
</form>
<script>{_MONTHLY_JS}</script>"""


#: The Linux CLI. Empty when the release carries none, so a page can ask
#: rather than promise — the download page described a Linux tarball in
#: detail for seven releases during which none was published.
LINUX_NAME = _facts.linux_name()
LINUX = f"{REPO}/releases/download/{RELEASE}/{LINUX_NAME}" if LINUX_NAME else ""
LINUX_SIZE = _facts.linux_size_str()
#: Checksums for every artifact on the release, published so a Linux reader
#: has something to check. The Mac build has Apple's notarisation; this is
#: weaker and the page says so rather than implying parity.
SUMS = f"{REPO}/releases/download/{RELEASE}/SHA256SUMS"
WIN_SUMS = f"{WIN_RELEASE}/SHA256SUMS"
#: What the DMG actually mounts as. From 1.3.167 build_docket.sh creates it with
#: `hdiutil create -volname "Check Engine SEO"` (1.3.166 and earlier used "Docket ${VER}"), and the about page documented
#: a bare /Volumes/Docket — so the codesign command it told every reader to
#: run returned "No such file or directory", on the page whose whole point
#: is that you should not have to take the signature on faith.
VOLUME = "Check Engine SEO"
#: Rounded DOWN from the real 17,432,048 bytes of the notarised DMG, measured
#: 2026-08-07. Rounding down is deliberate: a download is allowed to be smaller
#: than promised and never larger, and "18 MB" was already overstating it.
# Measured from the published artifact by collect_updater.py, not typed.
# It was "17 MB" against an 18.3 MB download.
DMG_SIZE = _facts.dmg_size_str()

#: "macOS <N>" — the floor the shipped bundle declares, read from it by
#: collect_updater.py. It was typed in nine sentences; now none.
MACOS = f"macOS {_facts.macos_floor()}"
#: "For {PLATFORMS}" under every price: the requirement where the decision is made.
PLATFORMS = (f"{MACS}, {MACOS} or later, and 64-bit Windows" if WINDOWS
             else f"{MACS}, {MACOS} or later")

#: One-time price, in USD. Declared once so the schema, the comparison table and
#: the download page cannot drift apart — which is exactly what happened to the
#: check count and the download size before they were centralised.
# Raised from 79 on 2026-08-14. Docket does what Screaming Frog (~$279/YEAR) and
# Sitebulb ($162-$2,940/year) do, and was charging $79 ONCE for it. That was not
# undercutting, it was a different order of pricing.
#
# The evidence is in this product's own code rather than in an opinion:
# backend/seo_engine/monitor.py exists, server.py starts and stops a scheduler,
# store.py keeps one snapshot per audit under history/<site_id>/<ts>.json and
# sizes retention with the comment "at weekly cadence that is ~4 years of
# history", and this site advertises "scheduled monitoring" in its own
# featureList. A one-shot audit tool would not need any of that.
#
# That sentence was true at $199 and is FALSE at $349, so it is recorded here
# rather than quietly deleted: the cheapest paid annual tier we track is Sitebulb
# Lite at $180/yr (purchase page read 2026-09-08), and $349 is 1.9 years of it.
#
# What is true at $349, from purchase pages read the same day: it is exactly one
# year of SEO PowerSuite Professional ($349/yr), and fifteen months of Screaming
# Frog ($279/yr = $23.25/mo; 15 x 23.25 = $348.75), so Docket is cheaper than
# Screaming Frog from month 16 onwards. The prose on /download/ says that now.
#
# CEO's Dodo read-back, 2026-11-13 at 05:30:58Z: product 3900 USD cents,
# FOUNDINGDOCKET flat 1901 cents off, restricted to this product.
# PRICE remains the checkout list price while the launch code is active.
# Displayed launch copy uses FOUNDING_NOW. Comparison arithmetic uses LATER_PRICE.
OFFER = snapshot()
PRICE = OFFER["list"] / 100 if OFFER["list"] % 100 else OFFER["list"] // 100
#: The price after the launch code expires is the current list price.
LATER_PRICE = PRICE
LATER_STR = f"${LATER_PRICE}"

#: No price transition is open. `verify_checkout.py` reads this and, when it is
#: None, requires the live checkout to charge exactly PRICE.
#:
#: It held 199 from 06:05Z to 06:35Z on 2026-09-08 while the site said $349 and
#: Dodo still said $199 — the agreed order, so that a buyer in the window paid
#: less than the page showed and never more. Dodo now reads 34900, so the window
#: is CLOSED. A transition window left open is a gate that has stopped checking.
PRICE_PREVIOUS = None

#: The flat code from the CEO's 2026-11-13 read-back. Derive the sale price
#: from cents so the page, bar and app offer all agree with the checkout.
FOUNDING_OFF_CENTS = 1901
#: Retained only for the unchanged founding.js mount until the CEO updates it.
NOVEMBER_OFF_CENTS = 950
NOVEMBER_PRICE_CENTS = PRICE * 100 - NOVEMBER_OFF_CENTS
NOVEMBER_PRICE_STR = f"${NOVEMBER_PRICE_CENTS / 100:.2f}"
FOUNDING_WAS = f"${PRICE}"
FOUNDING_NOW = f"${(PRICE * 100 - FOUNDING_OFF_CENTS) / 100:.2f}"
PRICE_STR = OFFER["price"]
#: Product-restricted flat code. Keep the name for installed apps.
FOUNDING_CODE = "FOUNDINGDOCKET"
#: No cap since 2026-11-02 ("Everyone, all of November"), so no page says "first N buyers" any more.
FOUNDING_SEATS = None
#: The sale name used in the shared price sentence.
SALE_NAME = "Black Friday sale"
#: The flat code's expiry from the CEO's 2026-11-13 read-back.
#: Every founding-price line, the auto-applied code and the ads switch off by
#: that moment. So every founding line this site writes (the note under each Buy button, the guide strips, the FAQ
#: answers, llms.txt, prices.json and the bar's mount) is built only while FOUNDING_OPEN. A deployed page cannot
#: rebuild itself, so the note and the strip also carry data-founding-until and remove themselves in the browser at
#: the moment; the first build after it drops the rest. Since 3 Dec 2026 verify_founding_offer.py is an offline
#: closed-state gate: any deploy whose built pages still show the founding or sale offer fails.
#: Dodo has a 100000-use cap; no buyer-facing countdown or remaining-use claim.
FOUNDING_ENDS_AT = "2026-12-03T07:59:59Z"
FOUNDING_SOLD_OUT = False


def founding_open(now: "_dt.datetime | None" = None) -> bool:
    """True while the founding offer may be shown: before FOUNDING_ENDS_AT and not sold out."""
    now = now or _dt.datetime.now(_dt.timezone.utc)
    ends = _dt.datetime.fromisoformat(FOUNDING_ENDS_AT.replace("Z", "+00:00"))
    return not FOUNDING_SOLD_OUT and now < ends


FOUNDING_OPEN = founding_open()
#: On an element that holds founding text and nothing else: the page's switch removes it at FOUNDING_ENDS_AT.
FOUNDING_UNTIL = f' data-founding-until="{FOUNDING_ENDS_AT}"'


def founding_end_day() -> str:
    """The last day of the founding offer as a buyer anywhere in the US would put it: the date it still is in
    Hawaii (UTC-10) when the code expires. The expiry is in the evening on the preceding US day; this date
    can only be earlier than a buyer's own, never later. The page's switch replaces it with the visitor's own
    date and time."""
    ends = _dt.datetime.fromisoformat(FOUNDING_ENDS_AT.replace("Z", "+00:00"))
    day = ends - _dt.timedelta(hours=10)
    return f"{day.day} {day.strftime('%B')}"


#: CEO, 2026-11-02, from Matthew's order on turning visitors into sales: the founding line said "first 25 buyers"
#: and no end date, while FOUNDINGDOCKET ends at FOUNDING_ENDS_AT. A true end date beside the price is honest
#: urgency. FOUNDING_ENDS_AT is the end date printed beside the sale price while FOUNDING_OPEN.
FOUNDING_END_DAY = founding_end_day()
FOUNDING_END_DAY_US = (lambda d: f"{d:%B} {d.day}")(
    _dt.datetime.fromisoformat(FOUNDING_ENDS_AT.replace("Z", "+00:00")) - _dt.timedelta(hours=10))
FOUNDING_END_HTML = (f'<span class="founding-end" data-founding-end="{FOUNDING_ENDS_AT}">'
                     f'through {FOUNDING_END_DAY_US}</span>')
#: The first day at LATER_PRICE, as the launch line says it.
FOUNDING_AFTER_DAY = (lambda d: f"{d.day} {d.strftime('%B')}")(
    _dt.datetime.fromisoformat(FOUNDING_ENDS_AT.replace("Z", "+00:00")) - _dt.timedelta(hours=10) + _dt.timedelta(days=1))


def founding_price_sentence() -> str:
    """The sale in prose and FAQs, dropped when the offer closes."""
    return (f"{SALE_NAME}: {FOUNDING_NOW} once through {FOUNDING_END_DAY_US}. Then {LATER_STR}."
            if FOUNDING_OPEN else "")


def price_sentence() -> str:
    """The full displayed price, including the sale end day while open."""
    return founding_price_sentence() if FOUNDING_OPEN else PRICE_COMPACT + "."


def prices_ahead() -> str:
    """llms.txt's price line: today's price, then the next dated one, each with its year."""
    return dated_prices(OFFER) or price_sentence()


def check_engine_answer(platforms: str = "Mac and Windows") -> str:
    """One quotable sentence about the app, then the live price, in the same words on every page that answers a buyer question.

    It says what the app is, where it runs, how many checks it has and how it is sold. It makes no claim about where data
    goes: that is the privacy page's job, listed request by request."""
    return (f"<strong>Check Engine SEO</strong> is a full site audit app for {platforms}: {N_CHECKS} checks, paid once, "
            f"no subscription. Price: {price_sentence()}")


PRICE_COMPACT = (f"{FOUNDING_NOW} once through {FOUNDING_END_DAY_US}, then {LATER_STR}"
                 if FOUNDING_OPEN else OFFER["text"].rstrip("."))


#: Beside every buy button, as page text — the founding bar is a script that
#: can fail to load, and a visitor at the button should not need it to know the
#: offer exists or how to claim it. Says "first 25 buyers", never how many are
#: left: that number lives in Dodo and the bar reads it live.
#: FOUNDING_LINE is defined below the pay-in-four constants.

#: What the download costs *today*, which is not PRICE. The beta is free, keeps
#: working, and has no checkout to pay through even if you wanted to.
#:
#: This is a fact rather than prose because it was prose, on two pages out of
#: twenty-five, while the other twenty-three said "$149 once" flatly and the
#: JSON-LD on all of them declared `price: 149, availability: InStock` — a
#: machine-readable claim to Google that a price existed to be paid. Docket's
#: own schema.price_not_visible check found it, which is the strongest argument
#: for the check that exists.
BETA_FREE = False
PRICE_TODAY = 0 if BETA_FREE else ((PRICE * 100 - FOUNDING_OFF_CENTS) / 100 if FOUNDING_OPEN
                                   else OFFER["cents"] / 100 if OFFER["sale"] else PRICE)
#: The qualifier that travels with every mention of the price.
BETA_NOTE = (f"{RELEASE} is free while it is in beta; {PRICE_STR} applies "
             f"from v1.0." if BETA_FREE else "")

#: The same fact as a clause that can sit mid-sentence, because five pages were
#: writing their own version of it.
#:
#: "{RELEASE} is free while it is in beta" was hardcoded into about.py, two
#: comparison pages, the SaaS page and the download page. `BETA_FREE` went False
#: when Docket went on sale and every one of those kept saying it — the live
#: site called v1.1.0 a free beta, and the download page additionally promised
#: that $79 "applies from v1.0", a trigger that had already passed. Five copies,
#: one updated.
#: ⚠️ THIS SAID "has no activation step yet, so it runs without a key" and went
#: false the moment 1.1.61 shipped with licensing on. Four pages render it —
#: two comparisons, the about page and a download section — so the wrong version
#: was live in four places at once, which is the whole reason this clause was
#: centralised in the first place. The comment above records the same lesson
#: from the previous time: five copies, one updated.
FREE_CLAUSE = (f"{RELEASE} is free while it is in beta"
               if BETA_FREE else
               "activation is a license key you paste in once")

#: Where the money is actually taken.
#:
#: MOVED FROM POLAR TO DODO on 2026-08-23, together with the build stamp, and
#: the two have to move together. licence._provider() dispatches on what the
#: BUILD was stamped with and asks only that vendor, so a Dodo build beside a
#: Polar checkout is a paid product that cannot be unlocked: the buyer pays,
#: receives a key from one vendor, and the app asks the other. Nothing on the
#: board caught that shape — the checkout gate proves the price, the download
#: gate proves reachability — so scripts/verify_vendor_match.py now refuses a
#: deploy where these disagree.
#:
#: Safe to move because it was measured first: the Polar organisation had ZERO
#: orders and ZERO licence keys issued, so no existing customer held a key that
#: this would strand.
#:
#: The previous comment here described the product as "$79.00 one-time". The
#: price has been {PRICE_STR} for some time; a hand-written number in a comment
#: beside a derived one is exactly the drift this codebase keeps finding.
#: ⚠️ THE QUERY PARAM IS `redirect_url`. Dodo's docs name `return_url`, and on a
#: STATIC buy link that does nothing at all — it is the Checkout Sessions API
#: field. What redirect_url populates IS a session field called return_url,
#: which is why both names look right. Measured on this product, with a
#: baseline, because the wrong one fails exactly like success:
#:
#:     bare (control)   0 mentions of our URL   137610 bytes
#:     ?return_url=     0 mentions              137610 bytes  <- identical
#:     ?redirect_url=   1 mention               137643 bytes
#:     session field:   "return_url":"https://docketseo.app/thank-you/"
#:
#: A link built the documented way still 200s, still opens a real session,
#: still shows $199 and still takes the card. Only the landing differs, and
#: nobody sees that without completing a payment.
CHECKOUT = ("https://checkout.dodopayments.com/buy/pdt_0Nlgdu6xbdzeG5tDAWx79"
            "?redirect_url=" + quote(BASE + "/thank-you/", safe=""))

#: ── BUY NOW, PAY LATER ─────────────────────────────────────────────────────
#: DARK UNTIL SOMEONE SEES IT ON THE LIVE CHECKOUT. Flip to True only after
#: Klarna or Afterpay is observed at Dodo's payment step for this product.
#:
#: Why it is not simply on: Dodo documents Klarna (USD, min $50.01) and Afterpay
#: (USD/GBP, min $50.01), and $199 clears both floors — but documentation is a
#: fact about DODO, not about THIS merchant account. Two sessions rendered live
#: checkouts, at $199 and $249, and neither page named Klarna or Afterpay
#: anywhere. The most likely reason is that Dodo has not finished verifying the
#: business, so no payment methods are enabled yet.
#:
#: A price page promising instalments that the checkout does not offer is a
#: consumer-finance claim we cannot honour, on the page where money changes
#: hands. Same rule as the Meta pixel: the copy ships in the commit that makes
#: it true, never before.
#: LIVE 2026-08-23. The condition was never a vendor doc — it was somebody
#: looking at the real checkout. Matthew did: "i see all fucking checkout
#: methods on all checkouts".
#:
#: MY OWN INSTRUMENT COULD NOT CONFIRM IT AND THAT IS RECORDED RATHER THAN
#: GLOSSED. A headless load of the Dodo checkout renders 6,805 characters and
#: mentions no payment method at all, and no network payload names one. The
#: reason is that the checkout is two steps: the first is the order summary,
#: and methods appear after a country and email are entered — a screen I will
#: not drive, because it means typing personal details into a live checkout.
#: So "I saw nothing" is a fact about where my probe stops, not about the page.
#: BACK ON 2026-09-24 23:04Z, on Matthew's word (recorded in the operations log
#: launch/MATTHEW-ORDERS-2026-09-07.md, commit 47d187e): "put these back, the
#: bnpl options are offered after putting in your info". It had been switched
#: off an hour earlier because no check from here could see the methods — the
#: live checkout lists none before contact details are typed, and Crisp's test
#: checkouts stopped at the same step. Matthew's point is that step: the methods
#: appear at the payment screen, after the buyer's details, which is where he
#: has seen them. Restored exactly as it was.
BNPL_LIVE = True
#: Klarna's and Afterpay's floor on Dodo, in cents. A price under it gets no pay-in-four line anywhere, because the
#: checkout would not offer it. The CEO's 2026-11-11 read-back puts both the $39 list price and the
#: flat-code sale price under the floor, so neither shows an instalment.
BNPL_MIN_CENTS = 5001
#: The refund window, stated beside every buy button and in /offer.json, which
#: the app's activation screen reads.
REFUND_DAYS = 30

#: ⚠️ FOUR PAYMENTS EVERY TWO WEEKS — NOT MONTHLY. Klarna's and Afterpay's
#: product is Pay in 4: four instalments a fortnight apart, six weeks end to end.
#: An earlier draft of this copy said "$50/month for 4 months", which states a
#: schedule no provider offers. Caught before it shipped.
#:
#: "Interest-free" is Klarna's promise and carries late fees — say "no extra cost
#: from us" instead. Never name Affirm; Dodo does not offer it.
BNPL_INSTALMENT = f"${PRICE / 4:.2f}"
BNPL_NOTE = (
    f"Or four payments of {BNPL_INSTALMENT} with Klarna or Afterpay, two weeks "
    f"apart. The last one is six weeks after the first, at no extra cost from us. "
    f"Then it stops, and it is yours."
) if BNPL_LIVE and PRICE_TODAY * 100 >= BNPL_MIN_CENTS else ""

#: PAY-IN-FOUR ON THE SAME LINE AS THE PRICE, IN THE PRICE'S OWN FONT. Matthew,
#: 2026-09-28: "it needs to say the bnpl price right next to the full price in
#: the same fucking font for every fucking site". The four-payment sentence
#: above stays underneath as the small print. Every place a visitor is asked to
#: pay a price appends one of these INSIDE the price's own element (button,
#: heading, strong, callout title), so the font follows by construction and
#: never has to be matched by hand.
#:
#: The flat-code price does not split evenly, so its
#: instalment is rounded UP to the cent: no payment is ever more than the
#: figure shown. Comparison tables and prose are not prices to pay and are
#: left alone.
BNPL_FOUNDING_INSTALMENT = (
    f"${math.ceil((PRICE * 100 - FOUNDING_OFF_CENTS) / 4) / 100:.2f}")
#: Non-breaking inside "or 4 × $87.25": a phone may wrap before "or", never
#: between "4 ×" and the amount (measured at 375px on 2026-09-28, it did).
PAY4 = (f" &middot; or&nbsp;4&nbsp;&times;&nbsp;{BNPL_INSTALMENT}"
        if BNPL_LIVE and PRICE_TODAY * 100 >= BNPL_MIN_CENTS else "")
BNPL_FOUNDING_OK = BNPL_LIVE and PRICE * 100 - FOUNDING_OFF_CENTS >= BNPL_MIN_CENTS
PAY4_FOUNDING = (f" &middot; or&nbsp;4&nbsp;&times;&nbsp;{BNPL_FOUNDING_INSTALMENT}"
                 if BNPL_FOUNDING_OK else "")
#: Buy applies the flat code. While that price is under BNPL_MIN_CENTS, every
#: buy block, strip and nav button carries no instalment. The list price from
#: the CEO's 2026-11-11 read-back is also under the floor.
SALE_UNDER_FLOOR = FOUNDING_OPEN and not BNPL_FOUNDING_OK
PAY4_BUY = "" if SALE_UNDER_FLOOR else PAY4
#: The same sentence for a page, with its instalment set in full-strength text
#: at weight 600: under the pricing heading it sat in the dim note colour,
#: which is exactly the "BNPL only in small print" Matthew objected to.
BNPL_NOTE_HTML = BNPL_NOTE.replace(
    f"Or four payments of {BNPL_INSTALMENT}",
    f'<strong class="pay4-em">Or four payments of {BNPL_INSTALMENT}</strong>', 1)

#: The buy endpoint applies the sale; buyers do not need the internal code name.
CHECKOUT_HELP = ("The Buy button applies the sale for you; there is no code to type." if FOUNDING_OPEN else "")
FOUNDING_LINE = CHECKOUT_HELP

#: What the free version is, in Matthew's words of 2026-10-01 and the app's
#: (freemode.py preset `basic`, from 1.3.96). One sentence, every page that says
#: it, so the homepage, the FAQ, the download page and llms.txt cannot drift.
FREE_LINE = ("Free: your score, every problem by name, worst first, and the top problem in full "
             "with its fix. Pro: the fix for every problem, the ranked plan in the order to fix it, the markup to paste and the PDF report.")

KEY_REPORT_INSTRUCTION = "Paste the key into the field the app shows to open the full report and fix plan."

# --------------------------------------------------------------------------
# Who the money is paid to.
#
# DRAFT — none of the identity, tax or governing-law facts below have been
# reviewed by a lawyer. They are written from what the code and the company
# registration say, which is the right starting point and not a substitute for
# the review.
#
# The about page says "one person, in the UK". That is true about who writes
# the code and it is not the seller. A card processor's KYC, a merchant of
# record's customer-facing disclosure and a buyer asking "who am I paying" all
# want the entity. Declared here for the same reason PRICE is: three pages will
# state it and they must not drift apart.
# --------------------------------------------------------------------------
SELLER = "Kerr & Company LLC"
SELLER_CITY = "Grand Rapids, Michigan"
SELLER_COUNTRY = "United States"
#: The registered street address. EMPTY ON PURPOSE.
#:
#: Same shape as LINUX above — a page prints this line only when it is set, so
#: it asks rather than promises. A processor's onboarding review wants the full
#: postal address, and typing a plausible-looking street here to make the page
#: look finished would be the same defect as hello@docketseo.app: a detail that
#: reads as verified and is not.
SELLER_STREET = ""

#: The company number, once there is one to publish. Empty for the same reason.
SELLER_REG_NO = ""
#: Which law governs a dispute. Michigan, where the seller is.
GOVERNING_LAW = "the State of Michigan, United States"
#: Where a billing question goes. Empty until an address exists that can
#: receive one.
#:
#: This used to read "docketseo.app publishes no MX record, so every address at
#: it bounces". That was true when written and is no longer: resolved against
#: 8.8.8.8, 1.1.1.1 and 9.9.9.9 on 2026-08-13, the domain returns
#: `10 fwd1.porkbun.com` and `20 fwd2.porkbun.com`. Forwarding was configured at
#: some point and no check noticed, so the justification for this field being
#: empty had quietly expired while the field stayed empty.
#:
#: It stays empty anyway, for a narrower and still-honest reason. MX proves mail
#: reaches the DOMAIN. It does not prove a mailbox or forwarding row exists
#: behind a particular name, and at Porkbun each alias is a row somebody creates
#: by hand. A missing row bounces exactly like a missing mailbox and looks
#: identical from out here. Matthew has named support@docketseo.app as the
#: address; one real message sent and read is what promotes this from intended
#: to true, and that has not happened yet.
#:
#: A refund question is also the one message that must not go into a public
#: issue tracker, because it carries an order reference and a name. Until the
#: mailbox is confirmed, the refund page routes people to the receipt the
#: payment processor sends them and says plainly that this is why.
BILLING_EMAIL = "support@checkengineseo.com"
#: The one address this site offers for mail. Matthew, 2026-08-13: "and its
#: support@docketseo.app". The domain's MX is Porkbun forwarding (fwd1/fwd2,
#: read 2026-09-24); whether the support@ forwarding row exists cannot be seen
#: from outside — each alias is a row made by hand, outbound port 25 is closed
#: here, and a test message is not ours to send. One real message received is
#: what proves it; that is Matthew's to do, and he has been asked.
SUPPORT_EMAIL = BILLING_EMAIL
#: The reseller and merchant of record for every sale: it takes the payment, calculates and shows any sales tax or VAT
#: at checkout, issues the receipt and any tax invoice in its own name, and refunds on our instruction (CEO, 2026-11-09,
#: from the Dodo agreement; the pricing and privacy pages already said so). The publisher and licensor is SELLER.
#: This site does not say what appears on a card statement: that is not something we have read.
PROCESSOR = "Dodo Payments"


def seller_address() -> str:
    """The seller's address, printing only the parts that are filled in."""
    return ", ".join(p for p in (SELLER_STREET, SELLER_CITY, SELLER_COUNTRY) if p)


# Keep the existing measure for notes injected by the build. The claims pass
# also inspects the raw HTML, including this rule, before appending any copy.
STYLE = """<style>.price-caveat,.chart-note,.claims-note,.foot-more{max-width:68ch}</style>"""
SITE_STYLE = """<link rel="preload" href="/fonts/ibmplexsanscondensed/IBMPlexSansCondensed-Bold.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="/css/check-engine-home.css">"""
INNER_STYLE = SITE_STYLE + '\n<link rel="stylesheet" href="/css/check-engine-inner.css">'


SHIELD = '''<svg viewBox="0 0 1024 1024" width="38" height="38" aria-hidden="true"><path d="M512 122 L866 242 L866 522 C866 706 714 838 512 902 C310 838 158 706 158 522 L158 242 Z" fill="var(--brand)"/><g fill="none" stroke="var(--ink)" stroke-width="112" stroke-linecap="round" stroke-linejoin="round"><path d="M348 636 L676 396"/><path d="M540 388 L688 388 L688 536"/></g></svg>'''


def redirect_page(raw: str) -> str:
    """Style the single-destination fallback after the immediate redirect."""
    viewport = '' if 'name="viewport"' in raw else '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
    styles = (viewport + '<meta name="theme-color" content="#ffffff">\n'
              '<link rel="stylesheet" href="/css/check-engine-home.css">\n'
              '<style>.redirect{max-width:44rem;padding-block:8vh}.redirect>svg{margin-bottom:24px}'
              '.redirect h1{margin-bottom:18px}.redirect p{font-size:22px}'
              '.redirect footer{border-top:1px solid var(--ink, #102b29);padding-top:16px;margin-top:40px}'
              '.redirect footer p{font-size:16px}.redirect a{display:inline-flex;min-height:44px;'
              'max-width:100%;align-items:center}</style>\n')
    return (raw.replace('<html lang="en">', '<html lang="en" class="check-engine-page">', 1)
            .replace('</head>', styles + '</head>', 1)
            .replace('<body>', f'<body class="wrap redirect">{SHIELD}', 1))


#: The founding bar, on every page. Matthew, 2026-09-25 (relayed by the CEO):
#: "make the discount banner go across all pages of every website, not just the
#: home pages" — it loaded on the homepage only, 0 of 14 inner pages. The worker's
#: script mounts a sticky bar at the top of <body> itself; this element only
#: supplies the prices. Left off /thank-you/: someone who has just paid full
#: price must not be shown a discount. The redirect stubs (/learn/what-scout-checks/
#: and the retired /how-to/ addresses folded into /learn/what-docket-got-wrong/) are not
#: built through render() and get nothing.
#: `data-pay4` is the founding price's pay-in-four for the shared bar to print
#: beside `data-now`. It is its own attribute because `data-now` must stay a bare
#: price: ops/bin/founding-bar-gate.py parses it as money against Dodo.
#: A BUYER'S LICENCE KEY MUST NEVER REACH A TRACKER. The checkout returns to
#: /thank-you/?status=…&payment_id=…&license_key=…, and this page's head loads
#: the Meta pixel, Sled, Plausible and the assistant, every one of which reads
#: the page URL. Found by the CEO's revenue audit, 2026-09-28: the key went to
#: Meta inside the PageView's URL. outlier.host had the same fix a week earlier.
#:
#: This runs FIRST in <head>, before any other script can execute. It copies
#: every query parameter into window.__dkReturn for the page's own script and
#: rewrites the address to the bare path, so every tracker that loads after it
#: reads https://docketseo.app/thank-you/ and nothing else. Requests made before
#: it runs (fonts, preloads) send only the origin cross-site, because of the
#: strict-origin-when-cross-origin referrer policy. If the history API is
#: missing, the page reloads itself without the query rather than keep the key
#: in the URL: the key is lost from the page, and the receipt email still has it.
RETURN_URL_SCRUB = """<script>
(function () {
  if (!location.search) return;
  var q = new URLSearchParams(location.search), keep = {};
  q.forEach(function (v, k) { keep[k] = v; });
  window.__dkReturn = keep;
  try { history.replaceState(null, '', location.pathname + location.hash); }
  catch (e) { location.replace(location.pathname); }
})();
</script>"""

# On thank-you, reserve the header button's space and show it only when the
# checkout script marks the payment as failed or canceled.
THANK_YOU_BUY_STYLE = """
<style>
html:not([data-checkout-retry]) .masthead a[data-ev="Buy"][data-ev-button="nav"] { visibility: hidden; }
</style>"""

#: The switch runs where the mount sits, after the footer, so every founding element is already parsed. It removes
#: them once FOUNDING_ENDS_AT has passed; the bar itself goes when the lead agent's /founding says soldOut, which it
#: does at the code's expires_at.
FOUNDING_SWITCH = ('<script>(function(){var end=Date.parse("' + FOUNDING_ENDS_AT + '");'
                   'if(Date.now()<end){document.querySelectorAll("[data-founding-end]").forEach(function(e){'
                   'try{e.textContent="through "+new Date(end).toLocaleString(undefined,{day:"numeric",'
                   'month:"long",hour:"numeric",minute:"2-digit"});}catch(x){}});return;}'
                   'document.querySelectorAll("[data-founding-until]").forEach(function(e){e.remove();});})();'
                   '</script>\n')
#: The bar gets the flat-code price and the later list price from these constants.
#: Both are under Dodo's floor in the CEO's 2026-11-11 read-back. Keep data-pay4
#: guarded so it is sent only when the launch price clears the floor.
FOUNDING_MOUNT = ((f'<div data-founding data-was="{LATER_STR}" data-now="{FOUNDING_NOW}"'
                   + (f' data-pay4="or 4 &times; {BNPL_FOUNDING_INSTALMENT}"' if BNPL_FOUNDING_OK else '')
                   + ' hidden></div>\n' + FOUNDING_SWITCH
                   + '<script src="https://kerr-lead-agent.kerrco.workers.dev/founding.js" defer></script>')
                  if FOUNDING_OPEN else "")

# The home proof tiles use the site starter's measured proof pattern.
HOME_PROOF_STYLE = """<style>
.hero-notes .caps-in{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:.5rem;
  margin:1.2rem 0 .8rem;text-align:center}
.hero-notes .caps-in>div{padding:.8rem .4rem;border:1px solid var(--border);
  border-radius:var(--radius-md);background:var(--surface);overflow-wrap:anywhere}
.hero-notes .cap-n{font-family:var(--display);font-size:clamp(2rem,3.4vw,2.9rem);line-height:1;
  letter-spacing:-.02em;font-weight:500;color:var(--brand-light);font-variant-numeric:tabular-nums}
.hero-notes .cap-l{margin:.5rem 0 0;font-size:var(--t-sm);line-height:1.4}
.hero-notes .cap-src{margin:.35rem 0 0;font-size:var(--t-xs);line-height:1.4}
.hero-notes .cap-src a{text-decoration:underline}
#hero-recording{scroll-margin-top:4.5rem}
@media(max-width:360px){.hero-notes .caps-in{grid-template-columns:minmax(0,1fr)}}
</style>"""


def proof_row(metrics: list[tuple[int | float, str, str, str]]) -> str:
    """Measured numbers with a source link under each number and label."""
    tiles = [
        f'  <div><div class="cap-n">{number}</div><p class="cap-l">{escape(label)}</p>'
        f'<p class="cap-src"><a href="{escape(href)}">{escape(source)}</a></p></div>'
        for number, label, source, href in metrics
    ]
    return '<div class="caps-in metrics">\n' + "\n".join(tiles) + '\n</div>'


# The worker prepends its sticky bar to body. Let it paint over the space
# reserved before the nav so mounting or removing it cannot move the hero.
HOME_SALE_STYLE = """<style>
body > #kc-founding-bar{height:0}
.home-sale-slot{min-height:calc(1.84rem + 1px)}
@media(max-width:700px){.home-sale-slot{min-height:calc(1.72rem + 1px)}}
/* The sale bar can wrap at the worker's narrow breakpoint. */
@media(max-width:560px){.home-sale-slot{min-height:calc(2.88rem + 1px)}}
</style>"""

# One header for the homepage and the inner pages. The footer carries
# the remaining destinations, including For you and All comparisons.
NAV = f"""<a class="skip" href="#main">Skip to content</a>
<header class="wrap masthead">
  <a class="brand" href="/" aria-label="{NAME}">
    {SHIELD}
    {SHORT} <span>SEO</span>
  </a>
  <nav aria-label="Main">
    <a class="wide" href="/tools/" data-ev="Free check" data-ev-button="nav">Free tools</a>
    <a class="wide" href="/learn/">Guides</a>
    <a href="/pricing/">Pricing</a>
    <a href="/help/">Help</a>
    <a class="btn" href="/download/#buy" data-ev="Buy" data-ev-button="nav">Get Check Engine</a>
  </nav>
</header>
"""

#: Pages whose INTERNAL links are frozen by a registered experiment. They get
#: the menu and footer as they were, without the checker link. Empty since
#: 2026-10-08: the Ahrefs comparison was the one arm, and its read was scored and
#: released on 2026-09-21 (search/SEO-ORDERS-2026-09-07.md, "arm 4
#: scored"), with no docketseo.app line left in search/ARMS.md. Add a page
#: here only while it is a registered arm.
LINK_ARMS: set = set()

# Registered search test in search/ARMS.md, row 76 (docket-site 6e2c97128).
# Keep the measured body while the test runs. Remove the page when its row is scored.
ANSWER_BOX_SKIP = {("vs", "screaming-frog-alternative")}


NAV_ARM = NAV.replace('    <a class="wide" href="/tools/" data-ev="Free check" data-ev-button="nav">Free tools</a>\n', '')

#: The one off-site link in the footer: the company that takes the payment.
#: Dodo shows buyers "Kerr & Company" and the card statement reads
#: DODOPAY_KERRANDCOMPANY.
#:
#: This was a block of links to all five sibling domains on every page (Matthew's
#: order, 2026-09-26). outlier.host's Bing impressions went from 45-89 a day to 8
#: and then 0 within a day of the same block reaching 171 of its pages (CEO,
#: 2026-10-13): Bing reads sitewide links between commonly owned sites as a link
#: scheme, and Bing feeds ChatGPT search. So the footer carries this one link and
#: no sibling domain is linked anywhere but /about/. scripts/verify_sibling_links.py
#: fails the build on the first one that is. Do not add the block back.
#: The redirect stubs (see BING_SITE_VERIFICATION below) are not built by render().
KERR_MORE = """<p>Made by <a href="https://kerrandcompanyholdings.com/">Kerr &amp; Company</a></p>"""

#: Kept as a name so FOOTER_ARM still builds; the arm ended and the two footers
#: are now the same one line.
KERR_MORE_ARM = KERR_MORE

#: The affiliate program's page, in the Contact column of every page but the home page.
#: nofollow: it is an invitation to people who make videos and articles, not a vote.
EARN_LINK = ('<a href="https://kerrandcompanyholdings.com/affiliates/" rel="nofollow noopener">'
             'Earn with us</a>')

FOOTER = f"""<footer><div class="foot"><div class="wrap">
<div><h2 class="brand">{SHIELD} {SHORT} <span>SEO</span></h2>
<a href="/">Overview</a><a href="/download/">Download Docket SEO</a>
<a href="/pricing/">Price</a><a href="/facts/">Facts</a>
<a href="/index/">The Docket Index</a><a href="/learn/what-docket-checks/">What it checks</a>__FOOT_CHECKER__</div>
<div><h2 class="label">Compare</h2>
<a href="/vs/screaming-frog-alternative/">vs Screaming Frog</a>
<a href="/vs/se-ranking-vs-screaming-frog/">SE Ranking vs Screaming Frog</a>
<a href="/vs/sitebulb-alternative/">vs Sitebulb</a>
<a href="/vs/ahrefs-site-audit-alternative/">vs Ahrefs</a>
<a href="/vs/semrush-site-audit-alternative/">vs Semrush</a>
<a href="/vs/">All comparisons</a>
<a href="/mac-seo-audit-tool/">SEO audit tools for Mac</a></div>
<div><h2 class="label">Learn</h2>
<a href="/learn/ai-search-visibility/">AI search visibility</a>
<a href="/learn/seo-audit/">What an SEO audit is</a>
<a href="/learn/">All guides</a>
<a href="/for/">For you</a>
<a href="/best/">Best-of lists</a>
<a href="/how-to/">How-to fixes</a></div>
<div><h2 class="label">Contact</h2>
<a href="/about/">About Docket</a>
<a href="/contact/">Get in touch</a>
<a href="/help/">Help</a><a href="/contact/">Support</a><a href="/faq/">FAQ</a>
<a href="/bot/">Our crawler</a>
<a href="{REPO}/issues">Issue tracker</a></div>
<div class="footer-links small">
<a href="/legal/privacy/">Privacy</a><a href="/legal/terms/">Terms</a>
<a href="/legal/refunds/">Refunds</a>{EARN_LINK}</div>
<div class="folio small">
{KERR_MORE}
<div class="foot-bottom">
<span>© 2026 Docket SEO · Audits run on your computer, and the reports stay there.</span>
</div>
</div></div></div></footer>"""

FOOTER_ARM = FOOTER.replace("__FOOT_CHECKER__", "").replace(KERR_MORE, KERR_MORE_ARM)
assert KERR_MORE_ARM in FOOTER_ARM
#: The footer links the AI crawler checker itself, and the hub beside it. On
#: 2026-10-06 the menu and footer link that had pointed at the checker on every
#: page was repointed at the /tools/ hub, which took the checker from 140 of 142
#: pages linking it to 7 of 157. Its Google impressions went from 23 in the week
#: of 10-04 to none in the week of 10-11, with its title, description, canonical
#: and robots meta unchanged since 09-28 and the page still indexed (search
#: health 10-19). The hub stays in the menu and the footer; the checker, the one
#: tool Google had indexed, gets its own link back.
FOOTER = FOOTER.replace("__FOOT_CHECKER__",
                        '<a href="/tools/ai-crawler-checker/" data-ev="Free check" '
                        'data-ev-button="footer-checker">Free AI crawler checker</a>'
                        '<a href="/tools/" data-ev="Free check" '
                        'data-ev-button="footer">Free SEO checkers</a>')


def _breadcrumb_schema(crumb: str) -> str:
    """BreadcrumbList built from the crumb already on the page.

    Derived from the visible trail rather than declared separately, so the
    markup and what a reader sees cannot drift. Without it a result shows the
    raw URL where it could show the path.
    """
    import re as _re

    parts = _re.findall(r'<a href="([^"]+)">([^<]+)</a>|>\s*([^<>]+?)\s*$', crumb)
    items, position = [], 0
    for href, label, tail in parts:
        name = (label or tail or "").strip()
        if not name:
            continue
        position += 1
        entry = ('{"@type":"ListItem","position":' + str(position)
                 + ',"name":"' + name.replace('"', "'") + '"')
        if href:
            entry += ',"item":"' + BASE + href + '"'
        items.append(entry + "}")
    if len(items) < 2:
        return ""
    # Bare JSON — the caller wraps every block in its own <script> tag, and
    # returning one here nested them and produced a block that would not parse.
    return ('{"@context":"https://schema.org","@type":"BreadcrumbList",'
            '"itemListElement":[' + ",".join(items) + "]}")


def _price_offers(with_free: bool) -> list:
    offers = []
    if with_free:
        offers.append({"@type": "Offer", "name": "Free", "price": "0", "priceCurrency": "USD",
                       "description": "Your site's score and every problem by name, worst first, with the worst one in full and its fix.",
                       "availability": "https://schema.org/InStock"})
    paid = {"@type": "Offer", "name": "Pro", "price": f"{PRICE_TODAY:.2f}",
            "priceCurrency": "USD", "availability": "https://schema.org/InStock",
            "description": "The rest of the problems, the ranked fix plan and the markup to paste."}
    if FOUNDING_OPEN:
        paid["priceValidUntil"] = (_dt.datetime.fromisoformat(FOUNDING_ENDS_AT.replace("Z", "+00:00"))
                                   - _dt.timedelta(hours=10)).date().isoformat()
    elif OFFER["valid"]:
        paid["priceValidUntil"] = OFFER["valid"]
    offers.append(paid)
    if FOUNDING_OPEN:
        # DEC-3 price sweep row 53 (CEO's list, 21 Nov 2026): when the sale line ends Google is left holding an expired
        # Offer, so the list price from the next day is stated now, as Crisp's pages do ("validFrom": "2026-12-03").
        # After the sale there is only the one $39 Offer, which is the state test_december_price.py pins.
        after = _dt.datetime.fromisoformat(FOUNDING_ENDS_AT.replace("Z", "+00:00")) + _dt.timedelta(seconds=1)
        offers.append({"@type": "Offer", "name": "Pro", "price": f"{PRICE:.2f}",
                       "priceCurrency": "USD", "availability": "https://schema.org/InStock",
                       "validFrom": after.date().isoformat(), "description": paid["description"]})
    return offers


#: 22 Nov 2026 (AI visibility, CEO go): ChatGPT cited this site's old copy as "Docket SEO" for E1 "best SEO audit tool for
#: Mac". On the Check Engine site every entity also says what it used to be called, so the old name resolves to this
#: entity. brand._LITERAL protects this exact text from the rename pass; other sites carry none.
_FORMER_NAME_LD = '"alternateName":"Docket SEO",' if SITE_BRAND == "checkengine" else ""


def _entity_schema(with_offer: bool = True, with_free: bool = False) -> str:
    """Organization + SoftwareApplication + sameAs, on every page.

    `sameAs` is what lets a language model resolve "Docket" to this specific
    product rather than the dozen other things called Docket: the single
    highest-leverage piece of markup for being cited by name.

    Only three entries, each verified to resolve, because /learn/sameas-entity-signals/
    says on this same site that padding the array with URLs you do not control
    weakens the signal. The third is the Product Hunt page for Docket SEO (checked
    2026-10-20 in a browser: it is ours, and its "Visit website" button goes to this
    site). There is no LinkedIn, Crunchbase, YouTube or X profile yet. Docket's own
    ai.weak_sameas check wants three recognized profiles from its list (those four,
    Facebook, Instagram, GitHub and a few more); it counts both github.com URLs as one
    and does not recognize Product Hunt, so that finding stays at "1 recognized
    profile" until real ones exist, and when they do they go here and nowhere else.
    Do not add a profile to raise a count: one that cannot be opened and shown to be
    ours does not belong. Checked and rejected on 2026-10-20:
    linkedin.com/company/kerr-and-company is an estate agent, not us.

    ⚠️ `with_offer` IS FALSE ON PAGES THAT DO NOT SHOW THE PRICE.
    Found by Docket on this site, 2026-08-25, the first time rendering ran
    automatically: `schema.price_not_visible`, HIGH, on /for/ and /vs/:

        Offer markup states a price (199) that appears nowhere in the
        page's visible text.

    True on both. /for/ shows no price at all, and the only price visible on
    /vs/ is a competitor's $129. Google's general structured-data guideline
    is "don't mark up content that is not visible to readers of the page",
    and the penalty for a mismatch is a manual action against every rich
    result on the domain, not just the offending page.

    The entity itself still appears everywhere: that is what `sameAs` is
    for. Only the priced Offer is withheld, and only where the number is
    not on screen.
    """
    return (
        '{"@context":"https://schema.org","@graph":['
        '{"@type":"Organization","@id":"' + BASE + '/#org",'
        '"name":"Docket SEO",' + _FORMER_NAME_LD + '"url":"' + BASE + '/",'
        '"logo":"' + BASE + '/icon.png",'
        '"description":"Docket makes local SEO and marketing audit software for Mac' + (' and Windows' if WINDOWS else '') + '.",'
        # No personal account: /learn/entity-and-sameas/ says a founder's profile does not identify the company
        # (CEO, 20 October 2026: being right beats a count). The site's own repo and the Product Hunt page are Docket's.
        '"sameAs":["https://github.com/mattkerr09/docket-site",'
        '"https://www.producthunt.com/products/docket-seo"]},'
        '{"@type":"WebSite","@id":"' + BASE + '/#site",'
        '"url":"' + BASE + '/","name":"Docket SEO",' + _FORMER_NAME_LD +
        '"publisher":{"@id":"' + BASE + '/#org"}},'
        '{"@type":"SoftwareApplication","@id":"' + BASE + '/#app",'
        '"name":"Docket SEO",' + _FORMER_NAME_LD + '"applicationCategory":"BusinessApplication",'
        '"applicationSubCategory":"SEO audit software",'
        '"operatingSystem":"' + MACOS + ' or later, ' + MAC_HW + ('; Windows, 64-bit' if WINDOWS else '') + '",'
        '"description":"Docket crawls a website, runs ' + str(N_CHECKS) + ' checks across SEO, copy, '
        'speed, structured data, local visibility, AI search visibility and marketing '
        'conversion, and returns a ranked list of what to fix. The crawl and the report stay '
        'on your ' + ('computer' if WINDOWS else 'Mac') + '.",'
        # The file itself, direct. Search engines read downloadUrl for software,
        # and it sits in <head>, so the ops release gates, which take the first
        # .dmg URL on the homepage, test the real file rather than the counter.
        '"downloadUrl":"' + DMG + '",'
        + ('"offers":' + json.dumps(_price_offers(with_free)) + ',' if with_offer else '') +
        '"featureList":"' + str(N_CHECKS) + ' checks, ranked action plan, PDF report, scheduled monitoring, '
        'competitor comparison, AI crawler access audit",'
        '"publisher":{"@id":"' + BASE + '/#org"}}]}'
    )


#: Meta pixel. Staged DARK 2026-08-19; LIVE since 2026-08-23 — see the dated note
#: further down, which is where the id came from. It is live NOW: `fbevents.js`
#: loads, a `_fbp` cookie is set, and the privacy policy documents all of it.
#:
#: ⚠️ THIS HEADER SAID "META_PIXEL_ID is empty … nothing is requested, no cookie
#: is set" FOR THREE WEEKS AFTER THE ID WAS SET, and the HTML comment emitted
#: below said "Dark … so nothing loads" on every one of 97 built pages — inside
#: the branch that only runs when the id IS set, so it was false exactly when it
#: shipped. Our own audit found the pixel and following it here found this. A
#: comment that contradicts its own code is a defect even when the code is right.
#:
#: ⚠️ THE ID AND THE PRIVACY REVISION SHIP IN THE SAME COMMIT. Never one then the
#: other. A pixel running under a policy that denies third-party tracking is a
#: false legal statement on a commercial page, and "we'll update the policy next"
#: is how it stays false for a month. If they ever must be split, the POLICY goes
#: first: over-disclosure is cheap and fixed in a commit, the reverse is not.
#:
#: Earlier policy wording that a live pixel would falsify. These are historical
#: examples, not today's policy; the privacy page names the current scripts:
#:
#:     "No account, no telemetry, no analytics on this site"
#:     "This site is static and runs two third-party scripts"
#:
#: The second is a COUNT and goes to three. A revision that fixes the first and
#: leaves the count is still false.
#:
#: Dark is a claim that has to be tested in both directions, not assumed: assert
#: that no fbq call is emitted while the id is empty, AND that planting an id
#: does emit one. A test that only checks the empty case cannot fail.
#: Set 2026-08-23. Matthew added this pixel by hand to `site/index.html` in
#: commit 40d3f21 — his own commit, which is where this id is confirmed from
#: rather than from any relay. Two things were wrong with the placement and
#: neither was the id:
#:
#:   * `site/` is GENERATED. `scripts/build.py` rewrites it from this file, so
#:     the next build would have deleted the pixel with nothing to show that it
#:     had ever been there.
#:   * it was on index.html only — 1 page of 62. Nobody landing on /download/,
#:     where the money is, would have been counted, and no conversion on that
#:     page could be attributed.
#:
#: Setting it here puts it on every page and survives every build.
#: REMOVED 2026-11-06. Matthew chose "Remove it": the pixel sent every visit to Meta with no consent
#: prompt, and brought 1 Facebook visit in 30 days. Empty is DARK: no snippet on any page, and
#: verify_pixel.py then requires the privacy policy not to describe one.
META_PIXEL_ID = ""

META_PIXEL = (
    ('<!-- Meta pixel, live. Disclosed at /legal/privacy/ with the id and the cookie. -->\n'
     '<script>\n'
     '!function(f,b,e,v,n,t,s){if(f.fbq)return;n=f.fbq=function(){n.callMethod?'
     'n.callMethod.apply(n,arguments):n.queue.push(arguments)};'
     'if(!f._fbq)f._fbq=n;n.push=n;n.loaded=!0;n.version="2.0";n.queue=[];'
     't=b.createElement(e);t.async=!0;t.src=v;'
     's=b.getElementsByTagName(e)[0];s.parentNode.insertBefore(t,s)}'
     '(window,document,"script","https://connect.facebook.net/en_US/fbevents.js");\n'
     "fbq('init','" + META_PIXEL_ID + "');\n"
     "fbq('track','PageView');\n"
     '</script>\n')
    if META_PIXEL_ID else ""
)


#: Plausible, added by Matthew on 2026-08-13. It lived in `site/index.html`,
#: which is generated — the next build deleted it, and would have deleted it
#: again after every deploy. It belongs here, where the page shell is written.
#:
#: Putting it in the shared head puts it on every page rather than the homepage
#: alone. That was the choice made when the privacy policy was corrected to
#: match: the policy speaks about "this website", so the two now describe the
#: same thing.
#: "Send the Mac link to yourself", for a visitor on a phone (CEO, 2026-10-02).
#: Product Hunt launches see 17-34% of visitors on phones, and a phone cannot
#: open a Mac download, so this page gave them no next step. Same behaviour as
#: outlier.host's: hidden on desktop by CSS, navigator.share with a mailto
#: fallback, a Plausible "Send Mac Link" event. The shared link carries where
#: the visit came from (this site's own dk_ls landing source, see
#: LANDING_SOURCE_JS), so a Product Hunt phone visit still counts as Product
#: Hunt when it is opened on the Mac. Nothing is collected or sent by us.
PHONE_LINK = ('<p class="phone-link">On your phone? <button type="button" data-send-mac-link>'
              'Send the Mac link to yourself</button></p>')
PHONE_LINK_JS = (
    "(function(){function carry(u){var q=[];try{var s=sessionStorage.getItem('dk_ls')||'';"
    "if(/^[a-z_]{1,20}$/.test(s))q.push('ref='+encodeURIComponent(s))}catch(e){}"
    "try{var a=JSON.parse(localStorage.getItem('kc_aff')||'null');var v=(a&&a.exp>Date.now()&&a.v)||{};"
    "if(!q.length&&(v.ref||v.landing_source))q.push('ref='+encodeURIComponent(v.ref||v.landing_source));"
    "['via','rekomi_ref','affonso_referral','awc','cjevent','irclickid'].forEach(function(k){"
    "if(v[k])q.push(k+'='+encodeURIComponent(v[k]))})}catch(e){}return q.length?u+'&'+q.join('&'):u}"
    "function go(){var url=carry('" + BASE + "/?utm_source=phone-share&utm_medium=share');"
    "var text='" + NAME + " for Mac is free to try: your site\\'s score and every problem by name, worst first, with the worst one in full. "
    "Open this on your Mac to download it.';"
    "if(typeof plausible==='function'){try{plausible('Send Mac Link')}catch(e){}}"
    "if(navigator.share){navigator.share({title:'" + NAME + " for Mac',text:text,url:url}).catch(function(){})}"
    "else{location.href='mailto:?subject='+encodeURIComponent('" + NAME + " for Mac: download link')"
    "+'&body='+encodeURIComponent(text+'\\n\\n'+url)}}"
    "document.addEventListener('click',function(e){var b=e.target.closest&&e.target.closest('[data-send-mac-link]');"
    "if(b){e.preventDefault();go()}})})();"
)


# Only the home and download entry points use this block. Keep the shared
# PHONE_LINK above unchanged so other pages keep their reviewed copy.
PHONE_DOWNLOAD_BLOCK = '''<div class="phone-download">
<p>Check Engine runs on a Mac or a Windows PC. Send yourself the link and open it there.</p>
<div class="hero-cta">
<a class="btn" href="/download/" data-ev="Send Mac Link" data-ev-button="phone-card" data-phone-send>Send myself the link</a>
<button class="btn-ghost" type="button" data-phone-copy aria-live="polite">Copy the link</button>
</div>
<noscript><p>https://checkengineseo.com/download/</p></noscript>
</div>'''

PHONE_DOWNLOAD_STYLE = '''<style id="phone-download-style">
.phone-download{display:none}
@media (max-width:700px){
  .phone-download{display:block;margin:.75rem 0 1rem}
}
</style>'''

PHONE_DOWNLOAD_JS = r'''<script id="phone-download-script">
(function () {
  var page = new URL(window.location.href);
  var url = new URL('/download/', page);
  var ref = page.searchParams.get('ref');
  if (ref !== null) url.searchParams.set('ref', ref);
  var link = url.href;
  var mail = 'mailto:?subject=' + encodeURIComponent('Check Engine: download link')
    + '&body=' + encodeURIComponent('Open this on your Mac or Windows PC to download Check Engine:\n\n' + link);
  document.querySelectorAll('[data-phone-send]').forEach(function (button) {
    button.href = mail;
  });
  document.querySelectorAll('[data-phone-copy]').forEach(function (button) {
    button.addEventListener('click', function () {
      function done() { button.textContent = 'Link copied'; }
      function fallback() {
        var focus = document.activeElement;
        var text = document.createElement('textarea');
        text.value = link;
        text.readOnly = true;
        text.style.position = 'fixed';
        text.style.opacity = '0';
        document.body.appendChild(text);
        text.select();
        try { if (document.execCommand('copy')) done(); } catch (e) {}
        text.remove();
        if (focus && focus.focus) focus.focus();
      }
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(link).then(done, fallback);
      } else fallback();
    });
  });
})();
</script>'''


#: The landing-source tagger: see the comment where it is placed in the head.
#: The list matched the hub's LANDING_OK exactly (kerr-affiliate-hub worker.js) until 2026-11-08, when claude,
#: claude-directory, claude-connector and chatgpt-directory were added here first; the hub counts them once J4
#: adds them to LANDING_OK and snippet.js's SOURCES.
LANDING_SOURCE_PATTERN = (
    "^(producthunt|product_hunt|ph|hackernews|hn|reddit|twitter|x|youtube|"
    "github|betalist|indiehackers|newsletter|linkedin|facebook|instagram|tiktok|google|bing|"
    "chatgpt|perplexity|discord|claude|claude-directory|claude-connector|chatgpt-directory)$"
)
LANDING_SOURCE_JS = (
    f"(function(){{var L=/{LANDING_SOURCE_PATTERN}/,"
    "K='dk_ls',H='https://kerr-affiliate-hub.kerrco.workers.dev/',s='';"
    "try{var q=new URLSearchParams(location.search),v=(q.get('ref')||q.get('via')||q.get('utm_source')||'').toLowerCase();"
    "if(v==='chatgpt.com')v='chatgpt';else if(v==='claude.ai')v='claude';"
    "if(L.test(v)){s=v;sessionStorage.setItem(K,v)}else{s=sessionStorage.getItem(K)||''}}catch(e){}"
    # Set ct before the hub snippet runs on a trusted click: URLSearchParams.set
    # in the snippet would otherwise encode the file URL and move ct after to.
    "function t(a,trusted){var h=a.getAttribute('href')||'';"
    "if(h.indexOf('/dl/?src=')===0){"
    "var tags=(L.test(s)&&!/[?&]ls=/.test(h)?'ls='+s+'&':'')"
    "+(trusted&&!/[?&]ct=/.test(h)?'ct=1&':'');"
    "if(tags)a.setAttribute('href',h.replace('&to=','&'+tags+'to='));return}"
    "if(!L.test(s)||h.indexOf(H)!==0)return;var p=h.slice(H.length);"
    "if(p.indexOf('dl/')===0&&!/[?&]ls=/.test(h)){a.setAttribute('href',/[?&]to=/.test(h)?"
    "h.replace(/([?&])to=/,'$1ls='+s+'&to='):h+(h.indexOf('?')<0?'?':'&')+'ls='+s)}"
    "else if(p.indexOf('buy/')===0&&!/[?&]metadata_landing_source=/.test(h)){"
    "a.setAttribute('href',h+(h.indexOf('?')<0?'?':'&')+'metadata_landing_source='+s)}}"
    "function all(){var a=document.querySelectorAll('a[href^=\"'+H+'\"],a[href^=\"/dl/?src=\"]');"
    "for(var i=0;i<a.length;i++)t(a[i],false)}"
    "all();if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',all);"
    "document.addEventListener('click',function(e){var p=e.composedPath?e.composedPath():[e.target];"
    "for(var i=0;i<p.length;i++){if(p[i]&&p[i].tagName==='A'){t(p[i],e.isTrusted);break}}},true)})();"
)


# The hub snippet and landing-source tagger decorate hub links. Put those
# visit tags on our /buy/ links too, so they also carry into a new tab.
BUY_ATTRIBUTION_JS = f"""<script id="buy-attribution">
(function () {{
  var query = new URLSearchParams(location.search);
  var params = new URLSearchParams();
  // An entry marker describes the previous hop. Confirm only this press.
  document.addEventListener('click', function (event) {{
    if (!event.isTrusted || event.defaultPrevented) return;
    var link = event.target.closest && event.target.closest('a[href^="/buy/?src="]');
    if (!link) return;
    var press = new URLSearchParams(link.search);
    press.set('ct', '1');
    link.setAttribute('href', '/buy/?' + press.toString() + (link.hash || ''));
  }}, true);
  var sources = /{LANDING_SOURCE_PATTERN}/;
  var landing = (query.get('ref') || query.get('via') || query.get('utm_source') || '').toLowerCase();
  if (landing === 'chatgpt.com') landing = 'chatgpt';
  else if (landing === 'claude.ai') landing = 'claude';
  try {{
    if (!sources.test(landing)) landing = sessionStorage.getItem('dk_ls');
  }} catch (e) {{}}
  if (sources.test(landing)) params.set('metadata_landing_source', landing);
  var tags = params.toString();
  if (!tags) return;
  document.querySelectorAll('a[href^="/buy/?src="]').forEach(function (link) {{
    link.setAttribute('href', link.getAttribute('href') + '&' + tags);
  }});
}})();
</script>"""


# The site-bound Plausible loader, for BOTH brands, now from Kerr & Company's own self-hosted Plausible (Matthew, site log
# 2026-11-24T21:32:36Z and 2026-11-25T13:02:57Z: "the new Plausible site isn't picking up any visitors yet"). The page loads
# exactly one Plausible script: never this one and plausible.io together. Do not switch to a classic data-domain script:
# the loader is bound to the Plausible site, whatever the hostname. The plausible.init() line is PLAUSIBLE_STUB.
PLAUSIBLE_LOADER = '<script async src="https://stats.kerrandcompanyholdings.com/js/pa-lagX1zI5muPHUdc7BeoCQ.js"></script>\n'
PLAUSIBLE_STUB = (
    'window.plausible=window.plausible||function(){(plausible.q=plausible.q||[]).push(arguments)},'
    'plausible.init=plausible.init||function(i){plausible.o=i||{}};\n'
    'plausible.init()\n'
)

chat_clear_version = hashlib.sha256((SITE / "js/chat-clear.js").read_bytes()).hexdigest()[:12]
chat_footer_only = '' if SITE_BRAND == "checkengine" else ' data-footer-only'
CHAT_CLEAR_TAG = f'<script src="/js/chat-clear.js?v={chat_clear_version}" defer{chat_footer_only}></script>\n'

WIDGETS = (
    '<!-- Privacy-friendly analytics by Plausible -->\n'
    + CHAT_CLEAR_TAG +
    # The assistant. One widget served from the worker, one factbase per site,
    # so nothing about prices or terms is duplicated into this repo.
    '<script src="https://kerr-lead-agent.kerrco.workers.dev/embed.js" defer></script>\n'
    # The hub's click snippet, on every page like the other sites (CEO, 2026-10-13). Without it no
    # Docket click was ever "confirmed" (funnel.py read 0 of 115 downloads and 0 of 75 buys in a
    # week, against 20 for Crisp) and affiliate and launch-source ids never reached checkout. The
    # privacy page names it in the same commit, as the hub plan requires.
    '<script src="https://kerr-affiliate-hub.kerrco.workers.dev/snippet.js" defer></script>\n'
)
EVENTS = (
    PLAUSIBLE_LOADER + '<script>\n' + PLAUSIBLE_STUB +
    # Custom events, Matthew's plan 2026-09-24: "Buy" with the button name, and
    # "Download". One delegated listener instead of a handler per link, so a
    # button added to any page is counted by carrying data-ev. Nothing new is
    # loaded: this calls the Plausible function already defined above.
    "document.addEventListener('click',function(e){var a=e.target.closest&&"
    "e.target.closest('[data-ev]');if(!a||typeof plausible!=='function')return;"
    "if(a.getAttribute('data-ev')==='Download'&&(!e.isTrusted||e.defaultPrevented))return;"
    "var p={};if(a.getAttribute('data-ev-button'))p.button=a.getAttribute('data-ev-button');"
    "plausible(a.getAttribute('data-ev'),{props:p});"
    # The price on offer, kept for the thank-you page: Dodo's redirect carries
    # no amount, so "Purchase" revenue is the price the buyer clicked through
    # at (the CEO's standard across the sites, 2026-09-25). Only a click that
    # really goes to checkout records it.
    "if(a.getAttribute('data-ev-price')&&/dodopayments\\.com/.test(a.href)){"
    "try{localStorage.setItem('dk_offer',a.getAttribute('data-ev-price'))}catch(x){}}"
    "},true);\n"
    # The chat launcher covering "Buy" at 375px is fixed in the shared widget
    # itself (worker version 79bd6dbf, 2026-09-24 23:0xZ). This site carried
    # its own override for an hour; it was removed so the two do not stack.

    '</script>\n'
)


#: Changed whenever og.png's content changes, so the platforms that cache a
#: share card by URL (X, LinkedIn, iMessage, Product Hunt) fetch the new one.
#: 2026-10-02: the card gained the free version, the price and the requirement.
#: 2026-11-08: the card says Mac or PC and names Windows (the Windows relaunch), so a new key.
OG_VERSION = "20261108" + ("-win" if WINDOWS else "-intel" if INTEL else "")


#: Bing Webmaster Tools site verification. Matthew's order, 2026-09-26 01:28Z
#: ("AI-search visibility"): exactly this tag, in the <head> of every page.
#:
#: It lives in the shared head, so every page render() writes carries it —
#: /404.html and /thank-you/ included. The HTML files NOT written by render()
#: are the redirect stubs: /learn/what-scout-checks/ and, since 2026-10-19, the
#: fifteen retired /how-to/ addresses whose guides became sections of
#: /learn/what-docket-got-wrong/ (articles/corrections_cases.py lists them). Each is
#: a hand-written file in site/ that the build never touches (a zero-delay meta
#: refresh, a canonical to the destination page and noindex,follow, the shape
#: lint.py exempts), so each carries a copy of this line typed into it. Add the
#: tag to any other hand-written page the same way.
BING_SITE_VERIFICATION = '<meta name="msvalidate.01" content="34D102FD9C044A2BDA597B176842725B" />'


#: Page-first-seen dates, written by `scripts/collect_page_dates.py`.
#:
#: Loaded once. A page missing from the dataset is a page the collector has not
#: seen — a brand-new one being built before the dataset was regenerated — and
#: it takes today, which is when it is in fact being published for the first
#: time. That is the same rule `verify_competitive_claims` applies to an edit
#: sitting uncommitted in the working tree.
_PAGE_DATES: dict | None = None


def _published_for(key: str) -> str:
    global _PAGE_DATES
    if _PAGE_DATES is None:
        path = Path(__file__).resolve().parent.parent / "data" / "page-dates.json"
        try:
            _PAGE_DATES = json.loads(path.read_text()).get("dates", {})
        except (OSError, ValueError):
            #: NOT a silent fallback to a constant — that is the bug this
            #: replaces. An absent dataset means every page takes today, which
            #: is wrong but visibly wrong, and `verify_datelines.py` fails the
            #: deploy when a published date is not one the dataset supplies.
            _PAGE_DATES = {}
    return _PAGE_DATES.get(key) or _dt.date.today().isoformat()


#: Which article module produced which built page.
#:
#: ⚠️ THE SITEMAP'S `lastmod` CANNOT COME FROM THE BUILT HTML. A build id is
#: stamped into every page, so every page's HTML changes on every build: one
#: content-unchanged page has 240 commits on it, five of them on a single day.
#: Its git date is the BUILD date, which is why all 64 URLs carried the same
#: `lastmod` and Google could not tell which page had actually changed.
#:
#: ⚠️ AND IT CANNOT COME FROM `data/page-dates.json` EITHER. That file is
#: FIRST-ADDED — its own docstring says "when each built page first appeared, so
#: datePublished is not a default". Using it for `lastmod` would date
#: /learn/log-file-analysis/ to 2026-08-08 when it was rewritten on 2026-09-14,
#: signalling "unchanged" on the one page most in need of a re-crawl.
#:
#: So the honest source is the module that generates the page. Recorded here at
#: render time rather than mapped by hand, because a hand-kept map is one more
#: thing to drift.
_PAGE_SOURCE: dict[str, str] = {}


def _record_source(out) -> None:
    """Note the article module whose call produced `out`."""
    import inspect  # noqa: PLC0415

    for frame in inspect.stack()[1:]:
        name = frame.filename
        if name.endswith("render.py"):
            continue
        _PAGE_SOURCE[str(out)] = name
        return


def page_sources() -> dict[str, str]:
    return dict(_PAGE_SOURCE)


_MONTHS = ("January February March April May June July August September October November December").split()
_CONTENT_DATE = re.compile(r"\b(20\d\d)-([01]\d)-([0-3]\d)\b|\b([0-3]?\d) (" + "|".join(_MONTHS) + r") (20\d\d)\b")
#: Shared or sample markup whose dates are not the page's own: the buy block's notes (the rival prices' reading dates
#: and the sale line), the buy strip, and code, which carries example dates.
_NOT_THE_PAGES_OWN = re.compile(r'(?is)<p class="hero-note[^"]*"[^>]*>.*?</p>|<aside class="buy-strip">.*?</aside>'
                                r"|<pre\b.*?</pre>|<code\b.*?</code>|<script\b.*?</script>|<style\b.*?</style>")


def content_date(html: str, today=None) -> str | None:
    """The newest date, up to today, that a page's own prose states: when it was last changed, at the latest.

    ⚠️ WHY (Matthew's full audit, 2026-11-04, row 19): 55 of 139 pages showed a Published or Updated date older than
    their own content. /how-to/fix-heading-structure/ said "Published 15 September" over "read 19 October 2026";
    /vs/crawlraven-alternative/ "Updated 19 October" over a run "on 5 November 2026". A page cannot state a date that
    had not happened when it was written, so its newest past date is a floor for when it last changed, derived
    from the page itself. `render` shows it as "Updated" when it is later than the date supplied, and
    `verify_datelines` recomputes it from the built page. Dates after today are left out (a sale's end, a deadline).
    """
    import datetime as _dt

    today = today or _dt.datetime.now(_dt.timezone.utc).date()
    text = re.sub(r"<[^>]+>", " ", _NOT_THE_PAGES_OWN.sub(" ", html))
    best = None
    for m in _CONTENT_DATE.finditer(text):
        try:
            d = (_dt.date(int(m.group(1)), int(m.group(2)), int(m.group(3))) if m.group(1)
                 else _dt.date(int(m.group(6)), _MONTHS.index(m.group(5)) + 1, int(m.group(4))))
        except ValueError:
            continue
        if d <= today and (best is None or d > best):
            best = d
    return best.isoformat() if best else None


def _byline(published: str | None, modified: str | None) -> str:
    """The visible byline: who wrote it, when it first shipped, when it changed.

    ⚠️ WHY THIS EXISTS. Every page carried `author` and `datePublished` in the
    Article schema and showed NEITHER to a reader: 0 of 67 pages had a visible
    date anywhere outside the body prose. A machine-readable date a human cannot
    see is a claim made only to crawlers, and the thing a reader uses to judge
    whether a page about a moving subject is still current was missing.

    ⚠️ "UPDATED" APPEARS ONLY WHEN A HUMAN SUPPLIED `modified`. This obeys the
    same rule as the schema field beside it: a `dateModified` nobody supplied is
    a claim nobody checked, and 41 pages once emitted one equal to their
    `datePublished` from a default. The published date is the page's first ship;
    the updated date moves only when the content does. A page that has not
    changed says so by saying nothing.
    """
    if not published:
        return ""
    out = f'<p class="byline">By Matthew Kerr<span class="sep">·</span>Published <time datetime="{published}">{_human_date(published)}</time>'
    if modified and modified != published:
        out += f'<span class="sep">·</span>Updated <time datetime="{modified}">{_human_date(modified)}</time>'
    return out + "</p>"


def _human_date(iso: str) -> str:
    """`2026-09-15` -> `15 September 2026`; anything unparseable is returned as-is."""
    import datetime as _dt
    try:
        return _dt.date.fromisoformat(iso).strftime("%-d %B %Y")
    except ValueError:
        return iso


#: The button 57 page generators ended with. See `render`.
_OLD_END_BUTTON = '<p><a class="btn" href="/download/">Download Docket</a></p>'

#: Categories whose slugged pages are articles, and every article ends on a buy
#: path. The strip was appended to learn and how-to only, so a comparison that
#: was written without the old end button (/vs/se-ranking-vs-screaming-frog/)
#: had no Buy anywhere in its body until the CEO's scan of 2026-09-30. Hubs
#: (a cat with no slug), legal, contact and /bot/ are not articles.
_ARTICLE_CATS = ("learn", "how-to", "vs", "best", "for", "tools")


#: Our hub's Buy and Download links are redirects to our own checkout and to the
#: release file, not endorsements. They carry rel="nofollow" so no link value is
#: sent to a workers.dev host and a crawler does not read hundreds of them as a
#: network of paid links. Found by the 10-13 audit of all seven sites: outlier.host
#: had it, this site and two others did not, and Docket read Crisp's 493 hub links
#: as 73% of its outbound links going to one domain.
_HUB_LINK = re.compile(
    r'<a\b(?P<attrs>[^>]*\shref="(?:' + re.escape(HUB) + r'/(?:buy|dl)/[^"]*'
    r'|/(?:buy|dl)/(?:\?[^"]*)?)"[^>]*)>')


def nofollow_hub_links(html: str) -> str:
    """Add rel="nofollow" to our and the hub's Buy and Download links."""
    def fix(m):
        attrs = m.group("attrs")
        rel = re.search(r'\brel="([^"]*)"', attrs)
        if rel:
            if "nofollow" in rel.group(1).split():
                return m.group(0)
            return "<a" + attrs.replace(rel.group(0), f'rel="{rel.group(1)} nofollow"') + ">"
        return f'<a rel="nofollow"{attrs}>'
    return _HUB_LINK.sub(fix, html)


def tool_app_callout() -> str:
    """The same visible next step on every free tool page."""
    return ('<p class="tool-step-up" data-tool-app>'
            '<a href="/download/">Check the whole site in the free Check Engine SEO app</a>.</p>')


# In a button or a price box, size the same grid track for every offer, without a second readable price. A price in a
# sentence is plain text: room kept there showed as a wide blank before the full stop.
# Only the digits are blank (a figure space is as wide as a digit), so the room kept is as wide as the words
# that show and leaves no gap before the next sentence.
def _reserve(key):
    label = max((row[key] for row in OFFER["variants"]), key=len)
    return re.sub(r"\d", "\u2007", label)


def _reserve_line():
    """The same for a price box, which says today's price and then the next one."""
    pairs = [row["labels"]["checkengine"] + (". " + row["then"] if row["then"] else "") for row in OFFER["offers"]]
    return re.sub(r"\d", "\u2007", max(pairs, key=len))


CHECKOUT_CTA_STYLE = """<style>.checkout-price small[hidden]{display:block!important;visibility:hidden}</style>
"""
OFFER_STYLE = """<style>
.btn>.offer-slot,.btn-ghost>.offer-slot,.offer-then{display:inline-grid;max-width:100%;vertical-align:top;grid-template-columns:minmax(0,auto)}
.offer-slot>*{grid-area:1/1;overflow-wrap:anywhere;white-space:normal}
.btn>.offer-slot::before,.btn-ghost>.offer-slot::before,.offer-then::before{content:"__THEN__";grid-area:1/1;visibility:hidden;white-space:normal;overflow-wrap:anywhere}
.btn>.bundle-slot::before,.btn-ghost>.bundle-slot::before{content:"__BUNDLE__"}
.checkout-price .offer-then::before{font-weight:700}
.offer-then [hidden]{display:none!important}
[data-sale-then]{white-space:nowrap}
td [data-offer-once][hidden]{display:inline!important;visibility:hidden}
a>.offer-slot{margin-inline-start:.35em}
a>.bundle-slot{margin-inline-start:0}
.btn>.offer-slot,.btn-ghost>.offer-slot{display:grid;margin:0;font-size:.875em;line-height:1.35}
.btn:has(.offer-slot),.btn-ghost:has(.offer-slot){white-space:normal;max-width:100%}
</style>
""".replace("__BUNDLE__", _reserve("bundle")).replace("__THEN__", _reserve_line())
OFFER_GUARD = ('<script>\n'
               + checkout_runtime(OFFER)
               + '</script>\n')


def offer_fragment(main: str) -> str:
    """Mark each prose price once. The panel owns its price, not every link to Buy."""
    def mark(match):
        if not match["copy"]:
            return match[0]
        price = (f'<span class="offer-slot" data-kc-cta><span data-offer-copy="sentence">'
                 f'{price_sentence()}</span>{_then()}</span>')
        # A standalone price cell also states the payment frequency during a sale.
        if match["cell"]:
            hidden = "" if OFFER["sale"] else " hidden"
            price += f'<small data-offer-once{hidden}> Pay once.</small>'
        return price

    return re.sub(
        r'<(?:script|style)\b[^>]*>.*?</(?:script|style)>|<p class="hero-buy-line".*?</p>'
        r'|<(span|strong) data-(?:checkout-price|offer-copy)=[^>]+>.*?</\1>'
        r'|<[^>]+>|(?P<copy>' + re.escape(PRICE_COMPACT) + r')(?:\.|(?=(?P<cell>(?:</strong>)?</td>)))?',
        mark, main, flags=re.S)


def offer_markup(html: str) -> str:
    head, start, rest = html.partition('<main id="main">')
    main, end, tail = rest.partition("</main>")
    return head + start + offer_fragment(main) + end + tail


_STYLE_BLOCK = re.compile(r"(<style\b[^>]*>)(.*?)(</style>)", re.S)
_CSS_COMMENT = re.compile(r"/\*.*?\*/", re.S)


def bare_css(html: str) -> str:
    """Take the /* ... */ comments out of every <style> block in the head of a page.

    The stylesheet is written for the people who edit it, and its comments say who asked, which rule, which review.
    That is for the source and not for a visitor, so none of it is published. The head is the only part touched.
    """
    head, mark, rest = html.partition("</head>")
    def clean(match):
        css = _CSS_COMMENT.sub("", match[2])
        return match[1] + re.sub(r"(?m)^[ \t]+$", "", css) + match[3]

    head = _STYLE_BLOCK.sub(clean, head)
    return head + mark + rest


#: One slim sale line under the header of a guide or inner page, so the sale is seen without scrolling (22 Dec 2026).
#: The words sit in the same span as every other inline sale line, so the offer script rewrites them at each sale change;
#: data-offer-once makes it hide the whole strip when no sale runs. The height is fixed, so neither change moves the page.
#: Pages that sell or take the order themselves, and pages a buyer is only passing through.
SALE_STRIP_SKIP = {"", "pricing", "download", "buy", "dl", "thank-you", "public-site-check"}
#: A page whose own sale line has fewer visible characters than this ahead of it already shows the line on a phone's
#: first screen (390 wide), where a second copy above it would look doubled.
SALE_STRIP_TEXT_AHEAD = 680
#: Its opening is short in characters and tall on a phone: Buy starts 786 px down, so the strip stays.
SALE_STRIP_KEEP = {"index/ai-directives"}


def sale_line_is_near_the_top(main: str) -> bool:
    line = re.search(r'<span data-(?:checkout-price="checkengine"|offer-copy=)', main)
    if not line:
        return False
    ahead = re.sub(r"<(script|style)\b[^>]*>.*?</\1>|<[^>]+>", " ", main[:line.start()], flags=re.S)
    return len(" ".join(ahead.split())) < SALE_STRIP_TEXT_AHEAD


def sale_strip() -> str:
    hidden = "" if OFFER["sale"] else " hidden"
    return (f'<div class="sale-slot"><aside class="sale-strip" aria-label="Sale" data-offer-once{hidden}>'
            f'<span>{checkout_line()}</span>'
            '<a href="/pricing/"><span>Get <span class="ss-long">Check Engine</span><span class="ss-short">it</span></span></a>'
            '</aside></div>\n')


def add_sale_strip(html: str, cat: str, slug: str, filename: str) -> str:
    """Put the strip between the header and the offer script, which then writes it before the first paint."""
    if "/".join(p for p in (cat, slug) if p) in SALE_STRIP_SKIP or cat == "legal" or filename == "404.html":
        return html
    head, mark, rest = html.partition('<main id="main">')
    if f"{cat}/{slug}" not in SALE_STRIP_KEEP and sale_line_is_near_the_top(rest.partition("</main>")[0]):
        return html
    guard = head.rindex("<script>")
    return head[:guard] + sale_strip() + head[guard:] + mark + rest


def _write_page(path_parts: list[str], filename: str, html: str) -> Path:
    out_dir = SITE.joinpath(*path_parts)
    out_dir.mkdir(parents=True, exist_ok=True)
    out = out_dir / filename
    out.write_text(bare_css(offer_case(html)), encoding="utf-8")
    _record_source(out)
    return out


def render(
    *,
    cat: str,
    slug: str,
    title: str,
    desc: str,
    h1: str,
    crumb: str,
    body: str,
    # The opening copy and purchase panel share a row on sales pages.
    sales_intro: tuple[str, str] | None = None,
    published: str | None = None,
    modified: str | None = None,
    schema_type: str = "Article",
    faq: list[tuple[str, str]] | None = None,
    #: Markup emitted AFTER the FAQ, for the one block that has to be last.
    #:
    #: The homepage's closing CTA sat at section 9 of 12 because `faq` is
    #: appended to `body`, so anything in `body` is necessarily above it. The
    #: page therefore trailed off into Q&A and the last thing a reader saw was
    #: a question rather than the ask. Measured on the live page 2026-08-18.
    closer: str = "",
    wide: bool = False,
    landing: bool = False,
    filename: str = "index.html",
    noindex: bool = False,
    #: Local generators omit widgets. Tools with downloads share the click listener.
    browser_only: bool = False,
    social_title_matches_title: bool = False,
    redirect_to: str = "",
) -> Path:
    """Write one page. `body` is the caller's authored HTML — never generated here."""
    # A hub page is a cat with no slug. Skip empty parts to avoid paths like /vs//.
    path_parts = [p for p in (cat, slug) if p]
    if redirect_to:
        # Redirects should leave pageview tracking to the destination.
        canonical = redirect_to.partition("?")[0]
        html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
{BING_SITE_VERIFICATION}
<title>{escape(title)}</title>
<meta name="description" content="{escape(desc)}">
<meta name="robots" content="noindex">
<link rel="canonical" href="{escape(canonical)}">
<script>location.replace("{_json_text(redirect_to)}");</script>
<noscript><meta http-equiv="refresh" content="0; url={escape(redirect_to)}"></noscript>
</head>
<body><main><h1>{escape(h1)}</h1>
{body}
</main></body>
</html>
"""
        return _write_page(path_parts, filename, redirect_page(html))

    phone_download = filename == "index.html" and (cat, slug) in {("", ""), ("download", ""), ("tools", "website-checker")}
    home_page = (cat, slug, filename) == ("", "", "index.html")
    home_sale = FOUNDING_OPEN and not browser_only and home_page
    if WIN_OWN_TAG and path_parts in (["ai-assistants"], ["dl"]):
        # Both builders use ai_assistants._bundle(). Resolve its numeric folder
        # in the link, the fallback choices, the target list and the retry labels together.
        version = _facts.win_version()
        bundle = f"Docket-{version}-windows-x64.mcpb"
        body = body.replace(f"{REPO}/releases/download/v{version}/{bundle}", f"{WIN_RELEASE}/{bundle}")
    if (cat, slug) == ("download", ""):
        if WINDOWS and WIN_OWN_TAG and WIN_SUMS != SUMS:
            heading = "<h2>Checking what you downloaded</h2>"
            body = body.replace(heading, heading + (
                f'\n<p>On Windows, run <code>Get-FileHash .\\{WIN_SETUP_NAME}</code> in PowerShell '
                'from your download folder. Compare the result with the installer entry in '
                f'<a href="{WIN_SUMS}">SHA256SUMS for Windows</a>.</p>'), 1)
        # Keep the full sale sentence beside Buy, once. The other occurrences
        # precede ordinary prose; the compact prices and offers stay intact.
        if FOUNDING_OPEN:
            body = body.replace(founding_price_sentence() + " ", "")
        body = body.replace('<ol class="steps">', PHONE_DOWNLOAD_BLOCK + '\n<ol class="steps">', 1)
    # THE END OF A PAGE IS A BUY PATH, NOT A DOWNLOAD. Fifty-seven generators
    # closed with the same button, "Download Docket", pointing at an app that
    # will not audit anything until a key is pasted — GitHub counts about 3,107
    # Mac downloads from 08-07 against no sales. Replaced here, once, rather
    # than in 57 files, so the next page written with the old button gets the
    # new ending too. Guides with no button get the strip appended (Matthew's
    # plan, 2026-09-24). Noindexed utility pages keep what they have.
    if not noindex:
        _src = "-".join(p for p in (cat, slug) if p)[:60] or "home"
        if _OLD_END_BUTTON in body:
            body = body.replace(_OLD_END_BUTTON, buy_strip(_src))
        elif cat in _ARTICLE_CATS and slug and 'class="buy-block' not in body:
            body = body + buy_strip(_src)
        # And the page that still has none stops the build, rather than
        # shipping an article a reader can finish without a way to buy.
        if cat in _ARTICLE_CATS and slug and not re.search(r'<a\b[^>]*\shref="/buy/\?src=[a-z0-9_.-]{1,60}"', body):
            raise SystemExit(f"/{cat}/{slug}/ has no Buy link in its body: give it a "
                             f"buy_block() or let render() append buy_strip()")
    # A PUBLICATION DATE NOBODY SUPPLIED IS A CLAIM NOBODY CHECKED.
    #
    # This parameter defaulted to the literal "2026-08-06", so any article that
    # did not pass `published=` asserted a date no author chose — 38 of 53
    # render() calls, measured 2026-09-09. That date is this REPOSITORY's
    # birthday (`bffff490 Initial commit`, with `site/` committed 31 minutes
    # later), and at least one page it was applied to was written a month after
    # it: `/how-to/audit-your-site-from-an-ai-assistant/` came from `a49c106d`
    # on 2026-09-08.
    #
    # Derived now, from the first commit that added the page's built
    # `index.html`. Validated against the 14 pages a human actually dated: 12
    # agree exactly, 2 are one day later, **none earlier**. See
    # `scripts/collect_page_dates.py` for the derivation and why `--follow`
    # gives the wrong answer.
    #
    # A hand-supplied date still wins, and that is deliberate: deriving over the
    # top would move those two pages a day later than their author put them.
    if published is None:
        published = _published_for("/".join(path_parts) or ".")
    # The page's own newest date is a floor for when it last changed (row 19; see `content_date`). Read from what the
    # article shows under its byline: the body, the FAQ and the closer.
    article_content = "".join(sales_intro or ()) + body
    _own = content_date(article_content + " ".join(f"{q} {a}" for q, a in (faq or [])) + closer)
    if _own and published and _own > max(published, modified or ""):
        modified = _own
    url = BASE + "/" + ("/".join(path_parts) + "/" if path_parts else "")
    esc = lambda s: s.replace('"', "&quot;")  # noqa: E731

    # The Offer rides along only where a visitor can see the number it states.
    # Include the FAQ and closing CTA, which are visible after the authored body.
    price_copy = article_content + closer + " ".join(answer for _, answer in (faq or []))
    # A sister app can have the same price. Its offer is not an offer for this app.
    price_copy = re.sub(r"<li data-sister-offer>.*?</li>", "", price_copy, flags=re.S)
    shows_price = ((cat, slug) not in {("", "dl"), ("", "thank-you")}
                   and price_sentence() in re.sub(r"<[^>]+>", "", price_copy))
    # The same rule for the free version: the Free offer rides along only where
    # the page states what free is.
    blocks = [_entity_schema(with_offer=shows_price, with_free=FREE_LINE in article_content)]
    crumb_schema = _breadcrumb_schema(crumb)
    if crumb_schema:
        blocks.append(crumb_schema)
    if schema_type:
        # A `dateModified` NOBODY SUPPLIED IS A CLAIM NOBODY CHECKED.
        #
        # This read `modified or published`, so a page that never passed a
        # modification date asserted it was last modified on the day it was
        # published. Measured 2026-09-09 on the built tree: **58 of 59 pages
        # carrying a date block emitted `dateModified` equal to
        # `datePublished`**, and 41 of those sat on this function's own default
        # of 2026-08-06 — a date no article chose.
        #
        # At least one is provably false. `/learn/dead-contact-address/` says
        # 2026-08-07 and serves a paragraph added on 2026-08-13 ("The domain now
        # publishes MX records…", commit `6c9d6989`), which the live page
        # carries today. Google asks that these dates be accurate, and this is
        # the class of defect Docket exists to find on other people's sites.
        #
        # **Derived, or deleted — the rule this site already applies to version
        # strings.** It cannot be derived here: an article's prose is built
        # inside its function from interpolated facts, not held as a literal, so
        # recovering it per revision would mean EXECUTING old revisions — which
        # `verify_competitive_claims._verified_at` refuses to do, for the good
        # reason that an old revision need not import under today's interpreter.
        # So it is deleted unless a human supplied one. An absent `dateModified`
        # says "unknown", which is true; an invented one says something false.
        modified_field = f'"dateModified":"{modified}",' if modified else ""
        blocks.append(
            '{"@context":"https://schema.org","@type":"' + schema_type + '",'
            f'"headline":"{_json_text(h1)}","description":"{_json_text(desc)}",'
            f'"datePublished":"{published}",' + modified_field +
            '"author":{"@type":"Person","name":"Matthew Kerr",'
            '"description":"Builds Docket. Every number on this site comes from running it."},'
            '"publisher":{"@type":"Organization","@id":"' + BASE + '/#org","name":"Docket SEO","url":"' + BASE + '/"},'
            f'"mainEntityOfPage":"{url}","inLanguage":"en"}}'
        )
    # The questions go on the page, not only into the schema.
    #
    # `faq` built a FAQPage block and nothing else. The Q&A existed in JSON-LD
    # and appeared nowhere a reader or a model reading the rendered page could
    # see it — and the `.faq-item` rules in the stylesheet had been styling
    # markup nothing emitted. Docket's own ai.no_question_headings finding was
    # the symptom: zero question-form headings across the article set, on a
    # site whose every article ships four good questions.
    #
    # Google retired the FAQ rich result in June 2026, so the schema wins
    # nothing there now. The visible version is the whole point: it answers the
    # reader, and it gives an answer engine a self-contained passage to lift.
    faq_html = ""
    if faq:
        items = "".join(
            f'<details class="faq-item"><summary><h3>{q}</h3></summary><p>{a}</p></details>' for q, a in faq
        )
        # `.wrap` matters here: every other block on the page is inside one, and
        # the FAQ was emitted bare. On a wide window it ran flush to both edges
        # of the viewport with zero left padding while the nav and footer above
        # and below it stayed centred — visible immediately in a screenshot and
        # invisible to every gate, because nothing overflowed and no link broke.
        faq_html = (f'<section class="faq" id="faq"><div class="wrap">'
                    f'<h2>Common questions</h2><div class="questions">{items}</div></div></section>')

    if faq:
        qa = ",".join(
            '{"@type":"Question","name":"' + esc(q) + '",'
            '"acceptedAnswer":{"@type":"Answer","text":"' + esc(a) + '"}}'
            for q, a in faq
        )
        blocks.append(
            '{"@context":"https://schema.org","@type":"FAQPage","mainEntity":[' + qa + "]}"
        )

    schema = "\n".join(
        f'<script type="application/ld+json">{b}</script>' for b in blocks
    )

    # Keep dates and schema based on the same body they used before the box.
    if not noindex and cat in ("learn", "how-to", "vs", "best") and slug:
        if (cat, slug) not in ANSWER_BOX_SKIP and (cat, slug) not in LINK_ARMS:
            lead, h2, rest = body.partition("<h2")
            if h2 and 'class="buy-block' not in lead:
                free = FREE_SHORT_LINE if (cat, slug) in FREE_LINE_PAGES else ""
                body = lead + free + answer_box(_src) + h2 + rest
    if not noindex:
        body = with_top_buy(body, cat, slug, h1)

    wrap_class = "wrap-wide" if wide else "wrap"

    # A landing page supplies its own full-bleed sections; an article gets the
    # single reading column with a breadcrumb and an H1 above it.
    if landing:
        body_class = ' class="landing"'
        opening = "<article>"
        closing = "</article>"
    else:
        body_class = ""
        heading = f'<div class="crumb">{crumb}</div><h1>{h1}</h1>' + _byline(published, modified)
        if sales_intro:
            intro, purchase = sales_intro
            opening = (f'<article><div class="wrap guide"><div class="guide-copy">{heading}{intro}</div>'
                       f'{purchase}</div>\n<div class="{wrap_class}">')
        else:
            opening = f'<article><div class="{wrap_class}">{heading}'
        closing = "</div></article>"

    social_title = title if social_title_matches_title else h1
    strip_no_script = ('\n<noscript><style>.buy-strip .dl-win{display:inline}</style></noscript>'
                       if WINDOWS and '<aside class="buy-strip">' in body else "")
    robots = '<meta name="robots" content="noindex">' if noindex else ""
    sale_bar = ""
    page_parts = Path(*path_parts, filename).with_suffix("").parts
    if SITE_BRAND == "checkengine" and not {"thankyou", "thanks", "404"}.intersection(
        part.lower() for part in page_parts
    ):
        sale_bar = checkout_tag(OFFER)
    has_checkout = 'class="checkout-cta"' in price_copy
    # The parser has seen every link at the foot of the page. Do not wait for
    # a deferred widget to finish before adding the visit source to downloads.
    tool_downloads = browser_only and cat == "tools" and 'href="/dl/?src=' in body + closer
    landing = f"<script>\n{LANDING_SOURCE_JS}\n</script>" if not browser_only or tool_downloads else ""
    analytics = WIDGETS + EVENTS if not browser_only else ""
    if browser_only and ((cat, slug) == ("", "dl") or cat == "tools" and slug):
        analytics = f'<script src="{HUB}/snippet.js" defer></script>\n'
        if tool_downloads:
            analytics += EVENTS
    html = f"""<!DOCTYPE html>
<html lang="en" class="check-engine-page">
<head>
<meta charset="UTF-8">
{WIN_HEAD_JS}
{RETURN_URL_SCRUB if (cat, slug) == ("", "thank-you") else ""}
<meta name="viewport" content="width=device-width, initial-scale=1.0">
{BING_SITE_VERIFICATION}
<!-- The only way to set a referrer policy on a host that cannot send headers,
     and GitHub Pages cannot. Browsers honor the meta form. strict-origin-when-cross-origin
     sends the full URL to ourselves, the origin only to other sites, and nothing when
     leaving HTTPS. There is no meta equivalent for X-Content-Type-Options, so that one
     stays unset here and is not worth chasing. -->
<meta name="referrer" content="strict-origin-when-cross-origin">
<title>{title}</title>
<meta name="description" content="{esc(desc)}">
<meta name="theme-color" content="#ffffff">
<meta name="color-scheme" content="light">
<meta name="build-id" content="__BUILD_ID__">
{robots}{f'<link rel="canonical" href="{url}">' if not noindex else ''}
{INNER_STYLE}{THANK_YOU_BUY_STYLE if (cat, slug) == ("", "thank-you") else ""}
<link rel="icon" href="/favicon.svg" type="image/svg+xml">
<link rel="icon" href="/favicon-192.png" type="image/png" sizes="192x192">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<meta property="og:type" content="{'website' if schema_type == 'WebPage' else 'article'}">
<meta property="og:title" content="{esc(social_title)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{url}">
<meta property="og:site_name" content="Docket SEO">
<meta property="og:image" content="{BASE}/og.png?v={OG_VERSION}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="{esc(social_title)}">
<meta name="twitter:description" content="{esc(desc)}">
<meta name="twitter:image" content="{BASE}/og.png?v={OG_VERSION}">
{STYLE}{strip_no_script}{chr(10) + PHONE_DOWNLOAD_STYLE if phone_download else ""}{chr(10) + HOME_SALE_STYLE if home_sale else ""}
{HOME_PROOF_STYLE + chr(10) if home_page else ""}{CHECKOUT_CTA_STYLE if has_checkout else ""}{OFFER_STYLE if sale_bar else ""}{schema}
{sale_bar if has_checkout else ''}{analytics}
{"" if browser_only else META_PIXEL}{'' if has_checkout else sale_bar}</head>
<body{body_class}>
{'<div class="home-sale-slot" aria-hidden="true"></div>' + chr(10) if home_sale else ''}{NAV_ARM if (cat, slug) in LINK_ARMS else NAV}
{OFFER_GUARD if sale_bar else ""}<main id="main">
{opening}
{body}{tool_app_callout() if cat == "tools" and slug else ""}{faq_html}{read_next(cat, slug) if not noindex else ""}{closer}
{closing}
</main>
{(FOOTER_ARM if (cat, slug) in LINK_ARMS else FOOTER).replace(EARN_LINK, EARN_LINK if (cat or slug) else "")}{chr(10) + PHONE_DOWNLOAD_JS if phone_download else ""}
{landing}{BUY_ATTRIBUTION_JS + chr(10) if 'href="/buy/?src=' in price_copy else ''}{"" if browser_only or (cat, slug) == ("", "thank-you") else FOUNDING_MOUNT}
<script>
(function () {{
  try {{
    if (window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches) {{
      document.querySelectorAll('video[autoplay]').forEach(function (v) {{
        v.removeAttribute('autoplay'); v.pause(); v.currentTime = 0;
      }});
    }}
  }} catch (e) {{ /* a video that keeps playing is not worth throwing over */ }}
}})();
</script>
</body>
</html>
"""

    html = brand_html(html)
    if FORMERLY:
        html = html.replace('<div class="foot-bottom">', '<p>' + FORMERLY + '</p><div class="foot-bottom">', 1)
        if (cat, slug) in {("", ""), ("about", "")} and filename == "index.html":
            html = html.replace("</h1>", "</h1>" + formerly_note(), 1)

    html = nofollow_hub_links(html)
    if sale_bar and not FOUNDING_OPEN:
        html = add_sale_strip(offer_markup(html), cat, slug, filename)

    return _write_page(path_parts, filename, html)
