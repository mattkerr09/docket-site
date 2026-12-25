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
from offer_clock import checkout_runtime, checkout_tag, dated_prices, snapshot
import facts as _facts  # noqa: E402

SITE = Path(__file__).resolve().parent.parent / "site"
#: Build INPUT, deliberately OUTSIDE `site/`. Everything under `site/` is
#: pushed to gh-pages and served, so a dataset stored there is published by
#: accident of location rather than by decision — 22 files were, including 113
#: email addresses no page renders. Keep measurements here; publish the pages
#: that quote them.
DATA = Path(__file__).resolve().parent.parent / "data"
from brand import BASE, HOST, NAME, TAGLINE, SITE_BRAND, FORMERLY, LEGACY_BASE, formerly_note, WIN_INSTALLER_NOTE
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
    return (f'<p class="hero-note price-anchor">{price_sentence()} '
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
FREE_DL_STYLE = ('<style id="free-dl-style">.free-dl-line{margin:.45rem 0 .9rem;color:var(--text-mid);line-height:1.5;'
                 'font-size:var(--t-md);max-width:44rem}.free-dl-line strong{color:var(--text)}'
                 '.free-dl .hero-cta{margin-bottom:.3rem}.hero-dl{margin-top:1.1rem}</style>')


def free_dl_line() -> str:
    return (f'{FREE_DL_STYLE}<p class="free-dl-line"><strong>Free, with no account and no time limit.</strong> '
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

CHECKOUT_CTA_STYLE = """<style>
.checkout-cta{display:flex;flex-wrap:wrap;align-items:center;gap:.5rem 1rem;margin:0 0 .9rem}
.price-card>.checkout-cta{order:2}
.checkout-price{line-height:1.3;width:min(100%,22rem);container-type:inline-size}
.checkout-price:has(small){min-height:calc(1.3em + 2.75rem)}
@container (min-width:20rem){.checkout-price small{font-size:.8rem}}
.checkout-price small{display:block;line-height:1.3;min-height:2.6em;margin-top:.15rem;color:var(--text-mid)}
.checkout-price small[hidden]{display:block!important;visibility:hidden}
.checkout-cta .buy-btn{min-height:44px;align-content:center;position:relative}
</style>"""

#: The offer line of a price box: today's price and, while a sale runs, the price that follows it (Matthew, 2026-12-23).
#: One box holds both sentences and keeps the room of the longest pair, so a sale change moves neither Buy nor Download.
def _then(tag: str = "span") -> str:
    return (f'<wbr><{tag} data-sale-then{"" if OFFER["then"] else " hidden"}>'
            f'{" " + OFFER["then"] if OFFER["then"] else ""}</{tag}>')


def price_line() -> str:
    return ('<p class="price-line"><span class="offer-slot offer-then" data-kc-cta><span>'
            f'<span data-offer-copy="sentence">{price_sentence()}</span>{_then()}</span></span></p>')


def checkout_cta(src: str, *, label: str = "Buy Docket", big: bool = True, details: bool = True) -> str:
    size = " btn-lg" if big else ""
    # A relative count would grow stale on a static page with scripts blocked.
    clock = OFFER["deadline"]
    hidden = "" if clock else " hidden"
    time = f'<small data-checkout-time{hidden}>{clock}</small>' if details else ""
    text = price_sentence() if FOUNDING_OPEN else OFFER["text"]
    # Full-price labels already end in a period. Show the extra period only during sales.
    price = ('<span class="offer-slot offer-then"><span>'
             f'<strong data-checkout-price="checkengine">{text}</strong>'
             f'<strong data-offer-once{hidden}>.</strong>{_then("strong")}</span></span>')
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
#: it has room for only four more, so the line comes before it and the style that sets it comes with the line.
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
TOP_BUY_STYLE = ("<style>.top-buy{margin:1.1rem 0 1.6rem}.top-buy p{margin:0 0 .7rem}"
                 "@media(max-width:640px){.top-buy .btn{width:100%;box-sizing:border-box;justify-content:center;text-align:center}}</style>")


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
    block = (f'{TOP_BUY_STYLE}<div class="top-buy" data-kc-cta><p>{line}</p>'
             f'<a class="btn buy-btn" href="{checkout_url(src)}" data-ev="Buy" data-ev-price="{PRICE_TODAY}" '
             f'data-ev-button="{src}">Buy Docket</a></div>')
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
WIN_SETUP = f"{REPO}/releases/download/v{_facts.win_version()}/{WIN_SETUP_NAME}" if WINDOWS else ""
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


# --------------------------------------------------------------------------
# Design system. Dark, high-contrast, indigo accent carried from the app icon.
# Indigo by measurement: the old amber sat 4 degrees of hue from the
# HIGH-severity colour, so brand chrome was indistinguishable from alarm.
# --warn stays amber, which is the semantic that colour should have had
# all along.
#
# ⚠️ DOCKET'S OWN AUDIT OF THIS SITE (2026-10-20) REPORTS brand.colour_drift FOR TWO
# PAIRS, AND BOTH ARE LEFT AS THEY ARE. This note is a Python comment on purpose: a
# CSS comment in the string below ships to every page.
#   #04100F (--on-accent) and #070C0D (--bg). One is the ink on the teal fill, the
#     other is the page ground. They sit a few points apart today and are different
#     jobs, so changing the ground must not move the label on a button.
#   #0D1517 (--surface) and #111A1D (--surface-2). Neighbouring rungs of the
#     elevation ladder, deliberately 1.046 apart in luminance (see the ladder note in
#     :root). Merging them would delete a plane.
# Docket's own advice for this finding is to leave a ramp step or a different job
# alone, and it cannot tell those from a copied value. If a third value ever lands
# within a few points of one of these, that is real drift: fold it into the token.
# --------------------------------------------------------------------------
STYLE = """<style>
/* DM Sans, self-hosted: one variable woff2 (62 KB, weights 100 to 1000 and an optical-size axis) in place of four static
   faces. It replaced Switzer on 23 Nov 2026 (CEO ruling): Switzer is a Fontshare "Closed Source" font under the ITF Free
   Font License, whose section 02 forbids making the files available through a public repository, and this repo is public.
   DM Sans is under the SIL Open Font License 1.1 (license text beside the file, /fonts/OFL-DM-Sans.txt), which allows it.
   Self-hosted because Docket flags render-blocking third-party resources in its own audits, and shipping one would be
   the inconsistency it exists to catch. Weights 400, 500, 600 and 700 are all real here, from the one file. */
@font-face{font-family:'DM Sans';src:url('/fonts/dmsans-latin.woff2') format('woff2');
  font-weight:100 1000;font-style:normal;font-display:swap}
/* Clash Display and General Sans were declared here and never applied to a single
   element, and neither .woff2 was in site/fonts. Four @font-face blocks pointing at four 404s, styling nothing.
   Removed rather than fixed: the retheme uses one family throughout, so the files were never needed. */

:root{
  /* Ink, and the content lifted off it.
     This replaces the paper ground the site carried until 2026-08-18. That
     ground had a written thesis (every SEO tool ships a dark dashboard, so
     don't), and it is worth knowing it was abandoned deliberately rather than
     drifted away from. What replaces it is not a neon dashboard: it is a dark
     ground with the reading surfaces raised a few points above it, which is a
     different idea. Nothing glows; the lift does the work.

     The ladder is the whole mechanic and the steps are deliberately small.
     Measured luminance ratios between neighbors: bg->surface 1.065,
     surface->surface-2 1.046, surface-2->surface-3 1.086. Large enough to read
     as separate planes, small enough that four of them stacked do not band.
     Every surface is LIGHTER than the ground beneath it, never darker. That
     is what makes a box read as raised rather than as a hole. */
  --bg:#070C0D;--surface:#0D1517;--surface-2:#111A1D;--surface-3:#172225;
  --text:#EAF2F1;--text-mid:#A9B8B8;--text-dim:#8B9C9C;
  /* Deep teal, and deliberately NOT the desktop app's indigo. The app is a
     tool you run; this is paper you read, and #4338CA on a warm ground reads
     as a hyperlink from 2003. The hue is unchanged from the paper era; only
     the lightness moved, because #134E4A on a near-black ground is 1.6:1 and
     invisible. Measured on --bg / --surface / --surface-2 / --surface-3:
     --brand 10.57/9.92/9.49/8.73, --brand-light 13.30/12.49/11.94/10.99, and
     --on-accent on --brand is 10.39. Fill, link text and rule all clear AA.
     This is Docket's own teal and NOT the violet of the site this look was
     taken from; two products in one portfolio should not be the same product.

     Every published image of the mark is rendered FROM this token by
     scripts/render_brand_assets.py, which is why the favicon cannot go on
     being indigo eight months after the site stopped being: it did, and
     nothing noticed until somebody looked at the file. */
  --brand:#2DD4BF;--brand-light:#5EEAD4;--brand-soft:rgba(45,212,191,.10);
  --on-accent:#04100F;
  /* Severity, defined ONCE as a channel triple and derived from there.
     Every tinted background in this stylesheet is the severity color at low
     alpha, and each one used to be a hand-copied `rgba(74,222,128,.18)` sitting
     next to `var(--ok)` on the same line, so a token change moved the fill and
     left the glow behind. That already happened once with amber: eight glows
     survived a token swap because no gate reads color.
     `rgba(var(--ok-rgb),.18)` cannot drift; there is nothing to forget.

     These are the DARK values. The paper set was darkened from an earlier dark
     set; going back to ink restores the bright ones, because #7A5F00 amber on
     near-black is 1.9:1 and unreadable. Amber remains the warning semantic;
     that is exactly why the brand is not amber, and why a "safety orange"
     brand accent was rejected: it would make the brand color and "this is a
     warning" the same color. Measured on --bg / --surface / --surface-2 /
     --surface-3: ok 11.29/10.60/10.13/9.33, warn 11.78/11.07/10.58/9.74,
     bad 7.11/6.68/6.38/5.88. Worst pair is bad on --surface-3 at 5.88. */
  --ok-rgb:74,222,128;--warn-rgb:251,191,36;--bad-rgb:248,113,113;
  --ok:rgb(var(--ok-rgb));--warn:rgb(var(--warn-rgb));--bad:rgb(var(--bad-rgb));
  /* Salmon on near-black needs hand-tuning, which is why this token exists
     separately again: --bad at 7.11 is fine, but --bad-text lifts the reading
     color to 9.76 so a failure line is legible at body size. */
  --bad-text:#FF9C92;
  --border:rgba(255,255,255,.09);--border-strong:rgba(255,255,255,.17);
  /* THE LIFT. This is the one thing that makes content read as floating above
     the page rather than drawn onto it, and it is three effects stacked, not a
     drop shadow:
       1. a 1px inset highlight on the TOP edge only: light catching a raised
          lip. Without this a card is a flat rectangle no matter how large the
          shadow is; it is the single most load-bearing line here.
       2. a hairline inset ring, so the edge stays defined on any surface.
       3. a wide, very soft, heavily negative-spread shadow. The spread is what
          keeps it from reading as a 2010 drop shadow: the shadow is much
          smaller than the blur, so it is a pool of darkness under the card
          rather than an outline around it.
     Measured off a sister site's stylesheet at 1440x900, which does the same three things:
     rgba(255,255,255,.06) 0 2px 0 inset, rgba(255,255,255,.04) 0 0 0 1px inset,
     rgba(0,0,0,.95) 0 60px 130px -40px. */
  /* Ported from outlier-site: one gradient for text, one for a filled control,
     one for a hairline. Teal-cyan-green instead of purple-magenta-indigo. */
  --grad:linear-gradient(112deg,#7FF0E4 0%,#2DD4BF 46%,#22D3EE 100%);
  --grad-btn:linear-gradient(180deg,#84E1DB 0%,#2DD4BF 100%);
  --grad-line:linear-gradient(90deg,transparent,#7FF0E4,#2DD4BF,#22D3EE,transparent);
  --lift:0 1px 0 0 rgba(255,255,255,.055) inset,0 0 0 1px rgba(255,255,255,.03) inset,0 18px 40px -24px rgba(0,0,0,.85);
  --lift-lg:0 2px 0 0 rgba(255,255,255,.07) inset,0 0 0 1px rgba(255,255,255,.04) inset,0 60px 130px -40px rgba(0,0,0,.95);
  /* Hard corners. A 16px radius is the house style of every SaaS dashboard;
     4px reads as a printed rule, and 0 on the data surfaces reads as a table. */
  --radius:5px;--radius-sm:3px;
  /* One type scale, because the drift was not taste: it was arithmetic.
     Measured on the live page at 1440x900 on 2026-08-18: 34 distinct rendered
     font sizes, 19 of them inside the 12.48-17.76px band, with .92/.93/.94/.95
     and 1.02/1.03/1.04/1.05 each sitting inside 0.03rem. Nobody chose those
     sets; each was picked to sit well beside its neighbor and nothing kept the
     whole coherent. Two `em` values compounded and produced 12.9536px.
     Snapping 33 declared values onto these nine steps moves no text more than
     0.48px at a 16px root and needed no design judgment, which is exactly why
     it is worth having a name for each step. */
  --t-3xs:0.625rem;--t-2xs:0.6875rem;--t-xs:0.75rem;--t-sm:0.8125rem;--t-base:0.875rem;--t-md:0.9375rem;--t-lg:1.0rem;--t-xl:1.125rem;--t-2xl:1.5rem;
  /* Corner radii, same story: twelve distinct values rendered against two
     tokens. The comment below says a 16px radius is the SaaS-dashboard house
     style and that this site is not that, and .mock was rendering exactly
     16px. These five are every value that was actually in use, rounded to a
     set, so the largest move is 3px. */
  --radius-md:9px;--radius-lg:13px;--radius-pill:99px;
  --display:'DM Sans',-apple-system,BlinkMacSystemFont,"Helvetica Neue",sans-serif;
  --sans:'DM Sans',-apple-system,BlinkMacSystemFont,"Segoe UI",Helvetica,sans-serif;
  --mono:ui-monospace,"SF Mono",Menlo,Consolas,monospace;
  /* One vertical rhythm for every section. Space is most of what separates a
     considered page from a cramped one. */
  --sec-y:clamp(3.25rem,7vw,6.6rem);
}
*,*::before,*::after{box-sizing:border-box;margin:0;padding:0}
html{scroll-behavior:smooth;-webkit-text-size-adjust:100%}
body{background:var(--bg);color:var(--text);font-family:var(--sans);font-size:var(--t-xl);
  line-height:1.66;-webkit-font-smoothing:antialiased;
  -moz-osx-font-smoothing:grayscale;overflow-x:hidden;
  font-feature-settings:"ss03"}

/* No scroll-reveal. It was built twice (once hiding content by default, once
   arming from JavaScript with a timed backstop), and neither could be shown to
   work: IntersectionObserver does not fire in the webview used to verify this
   site, and nor did the setTimeout fallback.

   Shipping an effect that cannot be verified, on a page whose entire argument
   is that Docket reports only what it can prove, is the wrong trade. The type,
   spacing and depth carry the page; content renders immediately and is never
   contingent on a script.

   The rule that used to be here left its closing brace behind when it was
   deleted, and a stray `}` at the top level made the browser discard the very
   next rule, which was the one giving every link its color. Every body link
   on every article rendered in default browser blue on a near-black page for
   as long as that brace survived, and no gate on this site looks at color. */
a{color:var(--brand-light);text-decoration:none;transition:color .16s}
/* Links in running text are underlined, not marked by color alone (WCAG Use
   of Color). Docket's Public Site Check found 121 such links on 7 of the 10
   pages it rendered on 8 November 2026. Links with a class keep their look. */
main :is(p,li,td,dd,figcaption,blockquote) a:not([class]){text-decoration:underline;
  text-underline-offset:.15em;text-decoration-thickness:from-font}
/* Long unbroken inline code wraps, so a narrow window has no sideways scroll
   (WCAG Reflow). Code blocks keep their own scrolling box. */
:not(pre)>code{overflow-wrap:anywhere}
/* --- instrument, not dashboard -------------------------------------------
   Monospace carries every label, eyebrow and measured value. Prose stays in
   the sans, because a whole page of mono is a pose rather than a choice. The
   hard rules replace the soft panel fills the dark theme leaned on: on paper a
   1px line separates better than a 4% wash, and it survives being printed,
   which a report about a website eventually is. */
.eyebrow,.split-phase,.mock-rank,.rank-row .n,.split-list .n{font-family:var(--mono)}
/* The two panels are a matched pair by design, so the shorter one has slack.
   Six short rows against five taller ones plus a closing line, measured at
   ~150px of empty panel under the last row. Letting the list absorb it spreads
   the rows instead, which reads as a deliberate rhythm rather than a card that
   ran out of content. */
.split-list{flex:1;display:flex;flex-direction:column;justify-content:space-between}
.eyebrow{font-weight:600}
table{border-collapse:collapse}
th,td{border-bottom:1px solid var(--border)}
th{font-family:var(--mono);font-size:var(--t-xs);letter-spacing:.08em;
  text-transform:uppercase;color:var(--text-mid);font-weight:600}
code,kbd,samp{background:var(--surface-2);border:1px solid var(--border)}
::selection{background:var(--brand);color:var(--on-accent)}
@media(hover:hover){a:hover{color:var(--text);text-decoration:underline}}
.wrap{width:min(820px,calc(100% - 2rem));margin:0 auto}
.wrap-wide{width:min(1080px,calc(100% - 2rem));margin:0 auto}

nav{position:sticky;top:0;z-index:20;background:rgba(7,12,13,.88);
  backdrop-filter:blur(14px);border-bottom:1px solid var(--border)}
.nav-inner{display:flex;align-items:center;justify-content:space-between;height:60px;gap:1rem}
.nav-brand{display:flex;align-items:center;gap:.55rem;font-weight:700;color:var(--text);
  font-size:var(--t-xl);letter-spacing:-.02em}
.nav-brand i{font-style:normal;font-family:var(--mono);font-weight:600;font-size:var(--t-xs);
  letter-spacing:.04em;color:var(--brand);margin-left:.28em;
  border:1px solid var(--brand);border-radius:var(--radius-sm);padding:.02em .3em}
.nav-brand:hover{text-decoration:none;color:var(--brand-light)}
/* The name stays on one line at every width (it wrapped to "Check / Engine SEO" at 375px on 10 Nov 2026, and the page
   scrolled sideways at 320px). The phone rules below make the row fit instead of letting the name break. */
.nav-brand span{white-space:nowrap}.nav-brand{flex-shrink:0}
.nav-links{display:flex;gap:1.3rem;font-size:var(--t-md)}
.nav-links a{color:var(--text-mid)}
@media(hover:hover){.nav-links a:hover{color:var(--text);text-decoration:none}}
@media(max-width:780px){
  /* `height` cannot contain a wrapped row, so the links overflowed the sticky
     bar by 19px and floated over the page with no background behind them once
     scrolled. Measured at 375px: nav box ended at 61, links ended at 80. */
  .nav-inner{flex-wrap:wrap;row-gap:.55rem;height:auto;min-height:60px;
    padding-bottom:.5rem}
  /* These wrap. They used to be a scroll rail with the gap tuned to the exact
     width of the links, and that is why this comment is longer than the rule.

     The first version noted: "The six links total 273px of text at this size.
     At a 1.15rem gap they needed 365px in a 343px rail, so About was clipped
     to Ab at 375px. Measured: they fit at any gap up to 14px", and set the gap
     to 12.8px. Correct, measured, and true of *six* links.

     A seventh (Best) was added later. Seven total 307px, which at that same gap
     needs 383px in the same 343px rail, so About went back off the edge. Sitting
     at x=360-399 in a 375px viewport, reachable only by a horizontal swipe with
     nothing on screen suggesting one. The fade that would have hinted at it was
     behind `max-width:359px`, so at 375px there was no affordance at all. The
     live gate caught it; the pre-deploy gate did not, which is fixed too.

     A constant tuned to today's link count is a fix with an expiry date nobody
     writes down. Wrapping has no such number in it: the nav grows a second row
     instead of hiding its last item, at any count and any width. It costs ~26px
     of vertical space on phones when it wraps, and that is the whole trade. */
  .nav-links{order:3;width:100%;gap:.55rem .8rem;font-size:var(--t-base);
    flex-wrap:wrap;padding-bottom:.15rem}
  .nav-links a{white-space:nowrap}
  /* Stacked CTAs were 200px and 185px against a 343px column: a ragged right
     edge on the most-looked-at element of the page. Full width once they wrap. */
  .hero-cta{gap:.6rem}
  .hero-cta>*{width:100%;text-align:center}
}
/* A COMPACT MENU ON PHONES. The wrapped link rows above made the header 168px
   tall at 375px (106px of it links, each row 44px for the tap target), and
   pushed the hero's Buy button down to 732-790px of an 812px screen (the CEO's
   pass, 2026-09-24; measured the same day). The links move behind one 44px
   toggle in the top row; the <details> element needs no script, and the same
   links stay in the page for anyone and anything reading it. */
.nav-more{display:none}
/* 1000px, not 780px: with the free-check link the row needs ~960px, and at
   900px it pushed the page 30px wider than the window (measured 2026-09-29;
   the visual gate renders only 375, 1280 and 1600, so it could not see it). */
@media(max-width:1000px){
  .nav-inner{flex-wrap:nowrap;padding-bottom:0;gap:.5rem}
  .nav-links{display:none}
  .nav-more{display:block;margin-left:auto}
  .nav-more>summary{list-style:none;cursor:pointer;min-width:44px;min-height:44px;display:flex;
    align-items:center;justify-content:center;border:1px solid var(--border);
    border-radius:var(--radius-md);color:var(--text);font-size:1.15rem}
  .nav-more>summary::-webkit-details-marker{display:none}
  .nav-more[open] .nav-more-links{position:absolute;left:0;right:0;top:100%;z-index:30;
    display:grid;padding:.4rem 1rem .8rem;background:var(--bg);border-bottom:1px solid var(--border)}
  .nav-more-links a{min-height:44px;display:flex;align-items:center;color:var(--text-mid)}
}
/* One line, always: the gate renders in WebKit (the engine an iPhone uses)
   where this label measured wider than in Chrome and wrapped to two lines
   on three pages at 375px. nowrap plus a little less padding and type
   keeps the row inside 343px with room to spare. */
@media(max-width:420px){.nav-inner{gap:.3rem}.nav-brand{font-size:15px;gap:.4rem}.nav-brand svg{width:20px;height:20px}nav .btn{white-space:nowrap;padding:.5rem .65rem;font-size:.86rem}}
@media(max-width:380px){.nav-brand{font-size:14px}.nav-brand i{font-size:.6rem;margin-left:.2em}nav .btn{padding:.5rem .5rem;font-size:.8rem}}
/* 320px: the row (logo, name, menu, "Get Check Engine") measured 298px in a 274px box, so the button ran 24px past the
   container and, in a window with a 14px scrollbar, past the edge (22 Nov 2026, found by the visual gate on every page
   type; the shorter name "Docket" had hidden it). The menu keeps its 44px touch target; the rest tightens. */
@media(max-width:340px){.nav-brand i{display:none}.nav-inner{gap:.2rem}.nav-brand{font-size:13px;gap:.3rem}.nav-brand svg{width:18px;height:18px}nav .btn{padding:.45rem .4rem;font-size:.74rem}}
/* The nav button carries no price (CEO, 2026-11-09): the launch price and the later price are stated once, in the launch
   sentence, and a second number in the header read as a second price. */
.btn{display:inline-block;background:var(--brand);
  color:var(--on-accent);font-weight:600;box-shadow:none;
  none;
  padding:0.6rem 1.2rem;border-radius:var(--radius-md);font-size:var(--t-md);border:0;cursor:pointer}
.btn:hover{background:var(--brand-light);color:var(--on-accent);text-decoration:none}
.btn-ghost{display:inline-block;border:1px solid var(--border-strong);color:var(--text-mid);
  padding:.6rem 1.1rem;border-radius:var(--radius-md);font-size:var(--t-md);font-weight:600}
.btn-ghost:hover{background:var(--surface-2);color:var(--text);text-decoration:none}

article{padding:2.8rem 0 4.5rem}
.foot-h{font-size:var(--t-sm);font-weight:600;letter-spacing:.02em;text-transform:none;
  color:var(--text);margin:0 0 .55rem;font-family:var(--sans)}
.crumb{font-family:var(--mono);font-size:var(--t-xs);color:var(--text-dim);
  text-transform:uppercase;letter-spacing:.1em;margin-bottom:1rem}
.crumb a{color:var(--text-dim)}
/* An article title had no weight of its own and fell through to the UA default
   of 700, so the 57 article pages stayed the heaviest thing on the site while
   the homepage moved to 600. Declared here rather than left to the browser.

   NO GRADIENT ON AN ARTICLE TITLE, and the reason is worth keeping. A whole
   heading run through background-clip:text has `color:transparent`, and the
   deploy's contrast gate reads the COLOR, not the paint: it measured 1.07:1
   against a 3:1 requirement on all ten article templates and refused. It is
   right to. Transparent text is what a forced-colors mode and an automated
   checker both see. The homepage accents are safe because they are an <em>
   INSIDE a heading that keeps its own color; a title has no such half, so the
   choice there is all-or-nothing, and all is wrong. */
/* A long web address or crawler name breaks inside itself instead of making a phone page slide sideways. */
article{overflow-wrap:break-word}article p a,article li a,article td a{overflow-wrap:anywhere}
.byline{font-size:.86rem;color:var(--text-dim);margin:-.4rem 0 1.6rem;line-height:1.5}
.byline .sep{opacity:.5;padding:0 .35em}
h1{font-size:2.3rem;font-weight:600;line-height:1.14;letter-spacing:-.03em;margin-bottom:1rem;
  color:var(--text)}
h2{font-size:var(--t-2xl);letter-spacing:-.02em;font-weight:600;margin:2.6rem 0 .9rem}
h3{font-size:var(--t-xl);margin:1.7rem 0 .5rem}
p{color:var(--text-mid);margin-bottom:1rem}
strong{color:var(--text);font-weight:700}
.lede{font-size:var(--t-xl);color:var(--text);margin-bottom:1.4rem}
ul,ol{color:var(--text-mid);margin:0 0 1.1rem 1.25rem}
li{margin-bottom:.42rem}
blockquote{border-left:3px solid var(--brand);padding:.2rem 0 .2rem 1.1rem;
  margin:1.3rem 0;color:var(--text)}
code{font-family:var(--mono);font-size:var(--t-base);background:var(--surface-2);
  padding:.14em .4em;border-radius:var(--radius);color:var(--brand-light)}
pre{background:var(--surface);border:1px solid var(--border);border-radius:var(--radius-sm);
  padding:1rem 1.1rem;overflow-x:auto;margin:1.2rem 0;font-size:var(--t-base);line-height:1.6}
pre code{background:0;padding:0;color:var(--text-mid)}

table.cmp{width:100%;border-collapse:collapse;margin:1.4rem 0;font-size:var(--t-md)}
table.cmp th,table.cmp td{text-align:left;padding:0.6rem 0.7rem;
  border-bottom:1px solid var(--border);vertical-align:top}
table.cmp th{color:var(--text-dim);font-size:var(--t-xs);text-transform:uppercase;
  letter-spacing:.06em;font-weight:700}
table.cmp td:first-child{color:var(--text);font-weight:600}
.yes{color:var(--ok);font-weight:700}
.no{color:var(--bad)}
.wrap-tbl{overflow-x:auto;margin:1.4rem 0}

.callout{background:var(--surface);border:1px solid var(--border);box-shadow:var(--lift);
  border-left:3px solid var(--brand);border-radius:var(--radius-sm);
  padding:1rem 1.2rem;margin:1.5rem 0}
.callout p:last-child{margin-bottom:0}
.callout-title{color:var(--brand-light);font-weight:700;font-size:var(--t-sm);
  text-transform:uppercase;letter-spacing:.07em;margin-bottom:.4rem}

.stat-row{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));
  gap:.8rem;margin:1.6rem 0}
.stat{background:var(--surface);border:1px solid var(--border);box-shadow:var(--lift);
  border-radius:var(--radius-sm);padding:1rem 1.1rem}
.stat b{display:block;font-size:1.85rem;letter-spacing:-.03em;color:var(--text);
  line-height:1.1;font-weight:700}
.stat span{font-size:var(--t-sm);color:var(--text-dim)}

footer{border-top:1px solid var(--border);padding:2.6rem 0 3rem;margin-top:3rem;
  font-size:var(--t-base);color:var(--text-dim)}
.foot-grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));
  gap:1.6rem;margin-bottom:2rem}
.foot-grid h4{font-size:var(--t-xs);text-transform:uppercase;letter-spacing:.08em;
  color:var(--text-dim);margin-bottom:.6rem;font-weight:700}
.foot-grid a{display:block;color:var(--text-mid);padding:0.2rem 0;font-size:var(--t-md)}
/* TOUCH TARGETS, measured at 375px on 2026-08-19 before any ad spend.
   30 standalone links were under 44px: nav and footer at 23px, barely half
   the minimum Apple and Google both publish. Inline links inside prose are
   deliberately NOT included: a link in a sentence is text-height by nature and
   padding one to 44px would break the line box it sits in.
   The two primary CTAs already passed; this is everything else. */
@media(max-width:720px){
  .nav-links a{display:inline-flex;align-items:center;min-height:44px}
  /* The rail carried the height instead of the links, so the nav grew by the
     full padding twice over. Links own their own hit box now and the rail
     stays as tight as it was. */
  .nav-links{gap:1rem 1.15rem}
  .foot-grid a{min-height:44px;display:flex;align-items:center;padding:0}
  /* The capture submit is a conversion control, so it gets the same floor as
     the buy button rather than the smaller size a form input inherits. */
  .sub button,.sub .btn,.nav-brand{min-height:44px}
  .nav-brand{display:inline-flex;align-items:center}
}
.foot-bottom{display:flex;justify-content:space-between;gap:1rem;flex-wrap:wrap;
  border-top:1px solid var(--border);padding-top:1.3rem}

/* ============ Landing page only ============
   The article shell is a single 820px column, which is right for reading and
   wrong for a homepage. These rules only apply on pages that opt in via
   body.landing, so the article template is untouched. */
body.landing article{padding:0}
.hero-sec{padding:3.2rem 0 4.5rem;position:relative;overflow:hidden}
/* Ambient light. A flat dark page reads as unlit; two soft pools give the
   canvas depth without anything on it looking decorated. */
/* The substrate the hero sits on. This used to be two indigo radial glows.
   The exact device every dark SaaS homepage uses, and the reason this site was
   indistinguishable from eight others a buyer had already opened. A ruled grid
   says instrument instead: graph paper under a measurement.
   Kept faint on purpose. It reads at the edges of the type and disappears
   behind it; a grid you notice is a grid competing with the headline.
   The pseudo-element itself is load-bearing beyond decoration. Visual_check
   asserts it generates, because a stray brace once ate this rule silently. */
.hero-sec::before{content:"";position:absolute;inset:0 -10% auto -10%;height:100%;
  background:
    repeating-linear-gradient(90deg,rgba(255,255,255,.038) 0 1px,transparent 1px 72px),
    repeating-linear-gradient(0deg,rgba(255,255,255,.038) 0 1px,transparent 1px 72px);
  background-position:center top;
  -webkit-mask-image:linear-gradient(180deg,#000 55%,transparent);
  mask-image:linear-gradient(180deg,#000 55%,transparent);
  pointer-events:none;z-index:0}
.hero-grid{position:relative;z-index:1}
/* THE HERO MEDIA. Until 2026-08-18 this slot held `_mockup()`. A hundred lines
   of CSS pretending to be the results view, tilted with `transform:perspective()`
   so a drawing would read as a photograph. It is now a screen recording of the
   shipped app auditing this site, captured through the e2e harness against the
   real sidecar.

   The reason is measured, not stylistic. Across the six sites named as the bar
   (langchain, cofounder, mistral, mobbin, framer, avo): 51-258 images each, and
   four of the six carry autoplay looping video of the actual product. This page
   carried ONE image and no video. No amount of spacing or type-size work closes
   that gap, which is why earlier passes at "redesign" kept producing a page
   that looked the same. */
/* `.will-reveal` is applied by SCRIPT, never by the markup, so the resting
   state of this page is fully visible. See the note by the script tag. */
/* Directional reveal, ported from outlier-site. Cards arrive from alternating
   sides instead of everything sliding up, which is what stops a long page
   reading as one repeated animation.

   THE SPECIFICITY NOTE IS THEIRS AND IT IS EASY TO GET WRONG: the offsets live
   in custom properties on the more specific selectors, because
   `.grid-3 > .will-reveal:nth-child(odd)` outranks `.will-reveal.is-in`. Write
   the offset as `transform` there and it beats the settled state, so the card
   never arrives. `.will-reveal.is-in{transform:none}` has to stay the ONLY rule
   that sets transform. */
/* The offsets are RESET here, not just defaulted. Custom properties inherit, so
   a `.rank-row` nested inside a `.split-col` that carries `--rx:46px` inherited
   the 46px and translated with it. Pushing the document 15px past a 1280px
   viewport. `var(--rx,0)` does not help: the fallback only applies when the
   property is unset, and an inherited value is set. Declaring them on
   `.will-reveal` means every revealed element starts from zero and only the
   specific rules below move it. Caught by the visual gate. */
.will-reveal{--rx:0;--ry:26px;--rs:1;opacity:0;
  transform:translate(var(--rx),var(--ry)) scale(var(--rs));
  transition:opacity .8s cubic-bezier(.16,1,.3,1),transform .8s cubic-bezier(.16,1,.3,1)}
.will-reveal.is-in{opacity:1;transform:none}
.will-reveal.rd1{transition-delay:.08s}
.will-reveal.rd2{transition-delay:.16s}
.will-reveal.rd3{transition-delay:.24s}
@media(prefers-reduced-motion:reduce){.will-reveal.rd1,.will-reveal.rd2,.will-reveal.rd3{transition-delay:0s}}
.grid-3 > .will-reveal:nth-child(odd){--rx:-38px;--ry:8px}
.grid-3 > .will-reveal:nth-child(even){--rx:38px;--ry:8px}
.split > .will-reveal:nth-child(1){--rx:-46px;--ry:0}
.split > .will-reveal:nth-child(2){--rx:46px;--ry:0}
/* No sideways travel on a narrow screen. An un-revealed card sits at its
   offset, so a +38px slide is +38px of document width until it arrives. The
   visual gate measured the homepage at 428px in a 375px viewport and called the
   source unknown, because by the time anything screenshots it the cards have
   usually settled. The offsets are the only thing on the page that can be wider
   than the page. */
@media(max-width:720px){
  .grid-3 > .will-reveal:nth-child(odd),.grid-3 > .will-reveal:nth-child(even),
  .split > .will-reveal:nth-child(1),.split > .will-reveal:nth-child(2){--rx:0;--ry:22px}
}
@media(prefers-reduced-motion:reduce){.will-reveal,.will-reveal.is-in{opacity:1;transform:none;transition:none}}
/* The closing ask shows the thing it is asking for. */
.shot-finding{margin:2.4rem auto 0;max-width:min(100%,980px)}
.shot-finding img{box-shadow:var(--lift)}
.cta-shot{margin:1.8rem auto 0;max-width:min(100%,760px)}
.cta-shot img{display:block;width:100%;height:auto;border-radius:var(--radius-lg);
  border:1px solid var(--border-strong);box-shadow:var(--lift)}
.hero-media{margin:2.6rem 0 0;position:relative}
.hero-media-wrap{position:relative;z-index:1}
.hero-video{display:block;width:100%;height:auto;border-radius:var(--radius-lg);
  border:1px solid var(--border-strong);background:var(--surface);
  box-shadow:var(--lift-lg)}
.hero-media figcaption{margin-top:.9rem;font-size:var(--t-sm);color:var(--text-dim);
  line-height:1.5;max-width:62ch}
.hero-media figcaption strong{color:var(--text-mid);font-weight:600}
.demo-video{display:block;width:100%;height:auto;aspect-ratio:16/9;border-radius:var(--radius-lg);
  border:1px solid var(--border-strong);background:var(--surface);box-shadow:var(--lift-lg)}

/* The product sits on light rather than beside it. */
/* A dated specimen of real output, NOT a picture of the UI.
   This file's homepage docstring argues against screenshots, and the argument is
   right for the HERO: an HTML replica stays sharp, follows the theme, weighs
   nothing, and cannot show last month's interface. That reasoning is untouched
   and the replica above stays.
   This is a different job. Its entire value is that it IS the artifact: the
   file the reporter wrote, on a named site, on a stated date. A replica of a
   report cannot demonstrate that the report exists. The staleness risk is
   handled by the caption carrying the date and the site, so it reads as
   evidence from a moment rather than a claim about the current build. */
/* The plan screenshot sat flush against the comparison panels above it (
   measured gap 0px), so the two blocks read as one run-on object. */
.shot{margin:2.6rem auto 0;max-width:min(100%,1100px)}
.split + .shot,.split + figure{margin-top:2.6rem}
.shot img{display:block;width:100%;height:auto;border-radius:var(--radius-lg);
  border:1px solid var(--border-strong);background:var(--surface);box-shadow:var(--lift-lg)}
.shot figcaption{margin-top:0.8rem;color:var(--text-dim);font-size:var(--t-md);
  line-height:1.6;max-width:62ch;margin-inline:auto;text-align:center}
.shot figcaption strong{color:var(--text)}
@media(max-width:640px){.shot figcaption{text-align:left}}

/* ---- the signature: a list becoming an order ------------------------------
   Docket's whole claim is that it ranks. Saying so is weaker than showing it, so
   the rows arrive unordered and settle into sequence as the section enters. One
   move, once, on the one idea the product is actually about. */
.rank-demo{display:grid;gap:.6rem;margin:2rem 0 0}
.rank-row{display:flex;align-items:center;gap:.9rem;background:var(--surface-2);
  border:1px solid var(--border);border-radius:var(--radius-md);padding:0.8rem 1rem;
  font-size:var(--t-md);color:var(--text-mid)}
.rank-row .n{flex:none;width:26px;height:26px;border-radius:var(--radius-md);display:grid;
  place-items:center;font-family:var(--mono);font-size:var(--t-xs);font-weight:600;
  background:var(--surface-3);color:var(--text-dim)}
.rank-row.hot .n{background:var(--brand);color:var(--on-accent)}
.rank-row.hot{color:var(--text);border-color:var(--brand)}
/* No entrance animation here. It was built, and IntersectionObserver turned out
   not to fire at all in the webview used to verify it, so the effect could not
   be confirmed working, only confirmed shipped. A motion effect that cannot be
   verified is a liability on a page whose whole argument is rigour, and a
   static ranked list makes the same point without one.

   Second orphaned brace of the same kind, found by the same look. This one was
   dropping `.hero-sec::before` (the glow behind the homepage hero), so that
   effect was designed, shipped, and never once rendered.

   That repair then went wrong in a quieter way: it wrote a *replacement*
   `.hero-sec::before` here instead of removing the brace that was eating the
   original one above. Both fixes landed, so the page carried two rules for the
   same pseudo-element and the later one won. A single centered brand ellipse,
   where the rule at the top of this sheet asks for two pools.
   The glow rendered, the brace gate passed, and the design still was not the
   one anybody wrote. The duplicate is gone; the original is the live rule. */
/* ONE column. The media used to sit in a ~500px second column, too small to
   read a product UI in: the page rendered the thing it sells illegible. Framer,
   Mobbin and Cofounder all give the product the full measure and put the copy
   above it. The copy keeps a prose measure; only the media is full width. */
.hero-grid{display:grid;grid-template-columns:minmax(0,1fr);gap:2.2rem;max-width:820px;
  align-items:center;position:relative}
@media(max-width:940px){.hero-grid{grid-template-columns:1fr;gap:2.4rem}}
/* The first screen shows what the free audit gives: the words on the left, the real result on the right
   (CEO, 2026-10-17: 46 real visitors, no confirmed downloads). Beside the copy only on a wide screen;
   below it on a phone, where the one-line version above the buttons does the work. */
.hero-free-line{font-size:var(--t-md);color:var(--text);line-height:1.55;margin:0 0 1.1rem;max-width:34rem}
.hero-free-line strong{color:var(--brand-light);font-weight:600}
/* rule 77 (Article Studio's blind score, 23 Nov 2026): the real result sat at y=637 beside a 2,000px column at 1280 (the top
   right empty beside the headline) and at y=2198 on a phone. It starts level with the eyebrow on a wide screen, and sits
   right under the buttons on a phone: the grid names three areas, the copy and the price card, the result, the notes. */
.hero-grid{grid-template-areas:"main" "fig" "notes"}
.hero-main{grid-area:main;min-width:0}
.hero-notes{grid-area:notes;min-width:0}
.hero-free{margin:0;align-self:start;grid-area:fig}
.hero-free img{display:block;width:100%;height:auto;border:1px solid var(--border-strong);border-radius:var(--radius-md);
  box-shadow:var(--lift)}
.hero-free figcaption{margin-top:.7rem;font-size:var(--t-sm);color:var(--text-dim);line-height:1.5}
.hero-free figcaption strong{color:var(--text-mid);font-weight:600}
@media(min-width:941px){
  .hero-grid{grid-template-columns:minmax(0,1.08fr) minmax(0,.92fr);max-width:1080px;gap:2.6rem;align-items:start;
    grid-template-areas:"main fig" "notes notes"}
  /* The second screen: the words on the left, free and paid side by side on the right, the three measured numbers across. */
  .hero-notes{display:grid;grid-template-columns:minmax(0,1.08fr) minmax(0,.92fr);column-gap:2.6rem;align-items:start}
  .hero-notes>.metrics,.hero-notes>.hero-note{grid-column:1/-1}
  .hero-grid .hero-h1{font-size:clamp(2.4rem,3.8vw,3.4rem)}
  .hero-free{margin-top:.2rem}
}
/* The one price card: heading, the sale sentence, the buttons, then what a buyer asks before pressing Buy. */
.price-card{padding:1.15rem 1.25rem 1rem;border:1px solid var(--border-strong);border-radius:var(--radius-lg);
  background:var(--surface);margin:0 0 1.2rem}
.price-card-h{font-family:var(--display);font-weight:600;font-size:var(--t-xl);line-height:1.25;margin:0 0 .55rem;
  letter-spacing:-.01em}
.price-card .price-line{margin:0 0 .9rem;font-size:var(--t-md)}
.price-card .hero-cta{margin-bottom:.8rem}
.price-facts .price-req{margin:0 0 .5rem}
.price-facts .hero-free-line{font-size:var(--t-base);margin:0 0 .7rem;max-width:none}
.price-facts{margin:0 0 1.1rem}
.hero-pills{display:flex;flex-wrap:wrap;gap:.45rem;margin:0 0 .9rem}
.pill{font-size:var(--t-sm);color:var(--text-mid);border:1px solid var(--border-strong);border-radius:999px;
  padding:.2rem .7rem;background:var(--brand-soft);white-space:nowrap}
.free-paid{margin:0 0 1.2rem}
.free-paid table{width:100%;min-width:0;border-collapse:collapse;font-size:var(--t-sm);line-height:1.45}
.free-paid caption{text-align:left;font-family:var(--display);font-weight:600;font-size:var(--t-lg);color:var(--text);
  padding:0 0 .6rem}
.free-paid th,.free-paid td{padding:.6rem .7rem;border-bottom:1px solid var(--border-strong);text-align:left;vertical-align:top}
.free-paid thead th{color:var(--text-mid);font-weight:600;white-space:nowrap}
.free-paid tbody th{color:var(--text);font:inherit;letter-spacing:0;text-transform:none}
.free-paid td{color:var(--brand-light);font-weight:600}
.free-paid td.not{color:var(--text-dim);font-weight:400}
.hero-maker{font-size:var(--t-md);color:var(--text);line-height:1.55;margin:0 0 1rem;max-width:34rem}
.eyebrow{display:inline-flex;align-items:center;gap:.55rem;font-family:var(--mono);
  font-size:var(--t-xs);letter-spacing:.14em;text-transform:uppercase;color:var(--brand-light);
  background:var(--brand-soft);
  border:1px solid var(--border-strong);border-radius:var(--radius-sm);padding:0.55rem 1rem;
  margin-bottom:1.9rem}
.eyebrow::before{content:"";width:6px;height:6px;border-radius:50%;
  background:var(--ok);box-shadow:0 0 0 3px rgba(var(--ok-rgb),.18)}
/* The mono pill above the headline wrapped to two lines at 375 ("NO / SUBSCRIPTION"); one line, scaled to the screen. */
@media(max-width:480px){
  .eyebrow{white-space:nowrap;font-size:clamp(.58rem,2.9vw,.7rem);letter-spacing:.07em;padding:.45rem .7rem;margin-bottom:1.1rem}
}

/* WEIGHT 600, not 700. Measured across the six sites named as the bar:
   mobbin 652, langchain 300, framer 500, avo 600, outlier 600, cofounder 400:
   median ~550, and this page was the heaviest in the set at 700. 600 lands on
   the same value as two of them, and the variable font file already covers 600, so this
   costs nothing to serve. */
.hero-h1{font-family:var(--display);font-weight:600;
  /* 56px at the top end, measured at 1440. The CEILING is the whole rule: the
     vw term only governs between roughly 715px and 1000px, so at any desktop
     width this renders at exactly the ceiling.

     It was 4.3rem, which renders 68.8px. Above the 38-64px band that
     bin/hero-scale-gate.py measures across six reference sites (getfernand 38,
     set.space 39, pryzm 48, framer 54, arrakis 56, coderabbit 64). 3.5rem lands
     on arrakis rather than on the boundary, because a value sitting exactly at
     64 would flip the gate on any rounding difference.

     The comment this replaced said "84px at the top end" long after the ceiling
     had been lowered to 68.8px, describing a number no longer in the file.
     Tight tracking is what stops large type reading as merely big. */
  font-size:clamp(2.5rem,5.6vw,3.5rem);line-height:1.02;letter-spacing:-.035em;
  margin:0 0 1.3rem;max-width:15ch}
/* GRADIENT ACCENT TEXT. outlier-site puts `.accent` on the second half of a
   heading and runs `--grad` through background-clip:text. Every heading on this
   site already marks its accent half with <em>, so the same treatment lands
   with no markup change.

   The solid color is declared FIRST and the transparent version only inside
   @supports, because `color:transparent` over a background that does not paint
   is invisible text. Same defense as the app's start heading, and the app's
   primary button is the one place I forgot it and shipped 1.18:1. */
h1 em,h2 em,h3 em,.hero-h1 em{font-style:normal;color:var(--brand-light)}
.hero-h1 em{display:block}
@supports ((-webkit-background-clip:text) or (background-clip:text)){
  h1 em,h2 em,h3 em,.hero-h1 em{
    background-image:var(--grad);-webkit-background-clip:text;background-clip:text;
    color:transparent}
}
@media print{h1 em,h2 em,h3 em{background-image:none;color:var(--brand-light)}}
.hero-h1 em{font-style:normal;color:var(--brand);display:block;
  -webkit-text-fill-color:currentColor}
.hero-sub{font-size:var(--t-xl);color:var(--text-mid);max-width:33rem;margin-bottom:1.9rem;line-height:1.6}
.hero-cta{display:flex;gap:.7rem;flex-wrap:wrap;align-items:center;margin-bottom:1.1rem}
/* Offer both installers when the system is unknown, including without script. */
.dl-win,.mac-alt{display:none}
html:not(.mac):not(.win) a.dl-win{display:inline-block}
html:not(.mac):not(.win) .buy-strip span.dl-win{display:inline}
html:not(.mac):not(.win) a.article-download:not(.btn){margin-left:.4em}
.win .dl-win{display:inline-block;order:-1}
.win .dl-mac{display:none}
.win .mac-alt{display:block}
.win .hero-cta .buy-btn{background:rgba(255,255,255,.03);color:var(--text);border:1px solid var(--border-strong)}
.win .hero-cta .buy-btn:hover{background:var(--surface-2);color:var(--text)}
.buy-block{margin:0 0 1.1rem}
/* The price, and pay-in-four on its baseline at 40% of its size, same face,
   full-strength text color (never the dim note color). One line at 1280;
   under 480px the instalment drops to its own line under the price. */
.price-line{display:flex;flex-wrap:wrap;align-items:baseline;column-gap:.6rem;row-gap:.15rem;
  margin:0 0 .85rem;color:var(--text)}
.price-big{font-size:2.5rem;font-weight:700;line-height:1;letter-spacing:-.02em}
.price-pay4{font-size:1rem;font-weight:600;white-space:nowrap}
.price-req{margin:-.5rem 0 .85rem;font-size:var(--t-base);color:var(--text-dim)}
.pay4-em{color:var(--text);font-weight:600}
/* The AI crawler checker's form and its answer column. */
.checker-next{margin:-.8rem 0 2rem;padding:1rem 1.2rem;border:1px solid var(--border-strong);
  border-radius:var(--radius-lg)}
.checker-next p{margin:0 0 .8rem}.checker-next .buy-block{margin:0}
.checker-form{margin:1.4rem 0 2rem;padding:1.1rem 1.2rem;border:1px solid var(--border-strong);
  border-radius:var(--radius-lg);background:var(--surface)}
.checker-form label{display:block;font-weight:600;margin-bottom:.5rem;color:var(--text)}
.checker-row{display:flex;gap:.6rem;flex-wrap:wrap}
.checker-row input,.checker-row select{flex:1 1 14rem;min-width:0;padding:.7rem .85rem;border-radius:var(--radius-md);
  border:1px solid var(--border-strong);background:var(--surface-2);color:var(--text);font:inherit}
.checker-form .checker-extra{margin:.9rem 0 .4rem;font-weight:500;color:var(--text-mid)}
.checker-extra-input{width:100%;max-width:16rem;padding:.55rem .75rem;border-radius:var(--radius-md);
  border:1px solid var(--border-strong);background:var(--surface-2);color:var(--text);font:inherit}
.checker-sitemaps{color:var(--text-mid);overflow-wrap:anywhere}
/* WCAG 2.4.1 Bypass Blocks: our own Public Site Check found no skip link or main landmark here (2026-11-08). */
.skip-link{position:absolute;left:-9999px;top:0;z-index:1000;padding:.6rem 1rem;background:var(--surface);color:var(--text);border:2px solid var(--brand);border-radius:var(--radius-md)}
.skip-link:focus{left:1rem;top:1rem}
.checker-form .checker-row+label{margin-top:.9rem}
.tool-out{margin:0 0 2rem;padding:1rem 1.2rem;border-left:3px solid var(--brand);background:var(--surface)}
.tool-out .t2-when{font-size:1.25rem;font-weight:700;margin:0 0 .4rem}
.tool-list li{margin:.5rem 0}
.short-answer{margin:1rem 0 1.6rem}.short-answer li{margin:.45rem 0}
.table-note{color:var(--text-mid);margin:.2rem 0 .8rem}
.callout.compact{margin:1.2rem 0}
.findings{list-style:none;padding:0;margin:1rem 0 1.5rem}
.findings .finding{display:grid;grid-template-columns:7.5rem 1fr;gap:.15rem .8rem;padding:.65rem .8rem;
  border:1px solid var(--border);border-radius:var(--radius-md);margin:.45rem 0;background:var(--surface)}
.finding-level{font-size:.8rem;font-weight:700;text-transform:uppercase;letter-spacing:.03em;grid-row:span 2}
.finding.problem .finding-level{color:var(--bad-text)}.finding.warning .finding-level{color:var(--text)}
.finding.note .finding-level{color:var(--text-mid)}.finding.ok .finding-level{color:var(--ok)}
.finding-detail{color:var(--text-mid);overflow-wrap:anywhere}
.meta-summary dl{display:grid;grid-template-columns:7.5rem 1fr;gap:.35rem .8rem;margin:0 0 1rem}
.meta-summary dt{font-weight:600}.meta-summary dd{margin:0;overflow-wrap:anywhere}
@media(max-width:600px){.findings .finding,.meta-summary dl{grid-template-columns:1fr}.finding-level{grid-row:auto}}
.checker-status{margin:.7rem 0 0;color:var(--text-mid);min-height:1.3em;overflow-wrap:anywhere}
/* Every free checker: no sign-up, three steps, what you will see, the step up (2026-11-06). */
.tool-how{margin:0 0 2rem;padding:1rem 1.2rem;border:1px solid var(--border);border-radius:var(--radius-lg)}
.tool-how p{margin:0 0 .6rem}.tool-how .tool-step-up{margin:.8rem 0 0;color:var(--text-mid)}
.tool-steps{margin:.2rem 0 .8rem;padding-left:1.3rem}.tool-steps li,.tool-see li{margin:.25rem 0}
.tool-see{margin:.2rem 0 0;padding-left:1.3rem}
/* The search result preview. */
.serp-form input,.serp-form textarea{width:100%;padding:.7rem .85rem;border-radius:var(--radius-md);
  border:1px solid var(--border-strong);background:var(--surface-2);color:var(--text);font:inherit;resize:vertical}
.serp-form label{margin-top:.9rem}.serp-form label:first-child{margin-top:0}
.serp-count{margin:.35rem 0 0;color:var(--text-mid);font-size:var(--t-sm)}
.serp-count.over{color:var(--bad-text)}
.serp-box{margin:0 0 1rem;padding:1.1rem 1.2rem;border-radius:var(--radius-lg);background:#fff;color:#202124;
  font-family:Arial,Helvetica,sans-serif;max-width:600px;overflow-wrap:anywhere}
.serp-site{font-size:14px;line-height:20px;color:#202124}.serp-site .serp-path{color:#4d5156}
.serp-title{font-size:20px;line-height:26px;color:#1a0dab;margin:4px 0 3px}
.serp-desc{font-size:14px;line-height:22px;color:#4d5156}
.serp-cut{color:#b3261e;font-weight:700}
.serp-copy{display:flex;gap:.6rem;flex-wrap:wrap;align-items:center;margin:0 0 2rem}
/* The one-page SEO checker's result. */
.seo-result{margin:0 0 1.6rem}
.seo-score-row{display:flex;gap:1.2rem;align-items:center;flex-wrap:wrap;margin:0 0 1rem}
.seo-score{margin:0;line-height:1}.seo-score-n{font-size:3rem;font-weight:800;color:var(--text)}
.seo-score-of{font-size:var(--t-md);color:var(--text-mid);margin-left:.3rem}
.seo-score-what{margin:0;color:var(--text-mid);flex:1 1 14rem;overflow-wrap:anywhere}
.seo-top{margin:0 0 1rem;padding:1rem 1.2rem;border:1px solid var(--bad);border-radius:var(--radius-lg);background:var(--surface)}
.seo-top p{margin:0 0 .4rem}.seo-top-h{font-size:.8rem;font-weight:700;text-transform:uppercase;letter-spacing:.03em;color:var(--bad-text)}
.seo-top-label{font-weight:700;color:var(--text)}.seo-top-detail{color:var(--text-mid);overflow-wrap:anywhere}
.seo-all{margin:0 0 .8rem}.seo-all summary{cursor:pointer;font-weight:600}
.trace-url{overflow-wrap:anywhere;word-break:break-word}
.checker-share{margin:-1rem 0 2rem;padding:1rem 1.2rem;border:1px solid var(--border-strong);
  border-radius:var(--radius-lg);background:var(--surface)}
.checker-share p{margin:.3rem 0 .5rem}
.checker-share-row{display:flex;gap:.6rem;flex-wrap:wrap;align-items:center;margin:0 0 .9rem}
.checker-share input,.checker-share textarea{flex:1 1 14rem;min-width:0;padding:.55rem .75rem;
  border-radius:var(--radius-md);border:1px solid var(--border-strong);background:var(--surface-2);
  color:var(--text);font:inherit;font-size:.88rem}
.checker-share textarea{display:block;width:100%;box-sizing:border-box;margin:0 0 .6rem;resize:vertical;
  font-family:ui-monospace,SFMono-Regular,Menlo,monospace}
.checker-table .verdict{font-weight:600;overflow-wrap:anywhere}
.checker-table .verdict.yes{color:var(--ok)}.checker-table .verdict.no{color:var(--bad-text)}
/* On a phone each crawler is a card: its name, then the answer, then what a
   block costs. Four columns at 375px put the answer off-screen. */
@media(max-width:600px){
  .checker-table{min-width:0;width:100%}
  .checker-table thead{display:none}
  .checker-table,.checker-table tbody,.checker-table td{display:block}
  .checker-table tr{display:flex;flex-direction:column;gap:.3rem;padding:.85rem 0;border-bottom:1px solid var(--border)}
  table.cmp.checker-table td{border:0;padding:0}
  .checker-table td:nth-child(2){display:none}
  .checker-table td.verdict{order:1}
  .checker-table td:nth-child(3){order:2;color:var(--text-mid)}
}
.buy-block.compact .price-big{font-size:2rem}.buy-block.compact .price-pay4{font-size:.8rem}
.cta-band .price-line{justify-content:center}
@media(max-width:480px){.price-pay4{flex-basis:100%}}
@media(max-width:480px){
  a:is(.btn,.btn-ghost)[href^="/dl/"]{max-width:100%;padding-inline:.35rem;letter-spacing:-.02em}
  a.btn[href^="/dl/"][data-ev-button^="learn-"]{font-size:clamp(.8125rem,4vw,.9375rem);letter-spacing:-.04em;min-height:44px;align-content:center}
  .callout a.btn-ghost.btn-lg[href^="/dl/"]{font-size:.9375rem}
  a.btn[href^="/dl/"][data-ev-button="learn-seo-audit-box"]{margin-inline:-1rem;max-width:calc(100% + 2rem);padding-inline:.2rem;font-size:clamp(.75rem,3.7vw,.9375rem)}
}
#buy{scroll-margin-top:4.5rem}.buy-block .hero-cta{margin-bottom:.7rem}
.founding-note{margin:.2rem 0 .5rem}.founding-note code{font-size:.92em}
.price-anchor{margin:.2rem 0 .5rem}
.cta-band .buy-block .hero-cta{justify-content:center}
.callout .buy-block{margin-top:.9rem}
.buy-strip{margin:2.4rem 0 0;padding:1rem 1.2rem;border:1px solid var(--border);border-radius:var(--radius-lg);font-size:var(--t-md)}
.buy-strip p{margin:0}
ol.steps{margin:0 0 2rem;padding-left:1.4rem}ol.steps>li{margin:0 0 1rem}ol.steps .buy-block{margin-top:.8rem}
.btn-lg{padding:1rem 2.05rem;font-size:var(--t-lg);border-radius:var(--radius-lg);letter-spacing:-.01em}
.hero-note{font-size:var(--t-base);color:var(--text-dim)}
/* "Send the Mac link to yourself": phones only (PHONE_LINK, CEO 2026-10-02) */
.phone-link{display:none;margin:.75rem 0 0;font-size:var(--t-base);color:var(--text-dim)}
.phone-link button{font:inherit;color:var(--text);background:none;border:0;padding:0;text-decoration:underline;text-underline-offset:3px;cursor:pointer}
@media (max-width:760px),(hover:none) and (pointer:coarse){.phone-link{display:block}}

/* Product mockup: an HTML replica of the app, not a screenshot. Stays sharp at
   any density, weighs nothing, and follows the page theme. */
.mock-rank{background:var(--brand-soft);color:var(--brand-light);font-size:var(--t-3xs);font-weight:700;
  width:16px;height:16px;border-radius:var(--radius-sm);display:flex;align-items:center;justify-content:center;flex:0 0 auto}

/* Sections */
/* AMBIENT MESH. Ported from outlier-site/index.html rather than guessed at.
   Three things do the work there, and building this from screenshots got two
   of them wrong:

     1. `filter:blur(120px)` on each orb. Without it a radial-gradient is a
        colored smudge; with it, it is light. This was the missing piece.
     2. `position:fixed`, so the orbs stay put while the page scrolls past.
        That is what "the gradient moves with the scrolling" actually is. The
        content travels THROUGH a light field that does not move with it.
     3. slow drift, 26-38s, a few vw of translate and ~1.1 scale. Long enough
        that nothing appears to move while you look straight at it.

   Outlier's hues are purple / magenta / indigo. Docket's are teal, cyan and
   green. The same three-hue texture in its own palette, and the green is the
   one the product already uses for a lane that passes. */
.mesh{position:fixed;inset:0;z-index:0;pointer-events:none;overflow:hidden}
.mesh b{position:absolute;border-radius:50%;filter:blur(120px);opacity:.52}
.mesh .m1{width:60vw;height:60vw;max-width:820px;max-height:820px;
  background:radial-gradient(circle,rgba(45,212,191,.38),transparent 68%);
  top:-22vw;left:-8vw;animation:drift1 26s ease-in-out infinite}
.mesh .m2{width:52vw;height:52vw;max-width:720px;max-height:720px;
  background:radial-gradient(circle,rgba(34,211,238,.24),transparent 66%);
  top:-6vw;right:-12vw;animation:drift2 32s ease-in-out infinite}
.mesh .m3{width:46vw;height:46vw;max-width:640px;max-height:640px;
  background:radial-gradient(circle,rgba(74,222,128,.20),transparent 66%);
  top:44vw;left:34vw;animation:drift3 38s ease-in-out infinite}
@keyframes drift1{0%,100%{transform:translate(0,0) scale(1)}50%{transform:translate(6vw,4vw) scale(1.12)}}
@keyframes drift2{0%,100%{transform:translate(0,0) scale(1)}50%{transform:translate(-5vw,6vw) scale(1.08)}}
@keyframes drift3{0%,100%{transform:translate(0,0) scale(1)}50%{transform:translate(-4vw,-5vw) scale(1.15)}}
.grid-ovl{position:fixed;inset:0;z-index:0;pointer-events:none;
  background-image:radial-gradient(circle at 1px 1px,rgba(255,255,255,.05) 1px,transparent 0);
  background-size:34px 34px;
  -webkit-mask-image:radial-gradient(ellipse 90% 60% at 50% 0%,#000 0%,transparent 75%);
  mask-image:radial-gradient(ellipse 90% 60% at 50% 0%,#000 0%,transparent 75%)}
.spectrum{height:1px;width:100%;background:var(--grad-line);opacity:.5;border:0;margin:0}
/* Every section boundary is a gradient hairline rather than a flat rule: the
   `.spectrum` idea from outlier-site, applied without touching the markup. */
.sec::after{content:"";position:absolute;left:0;right:0;top:0;height:1px;
  background:var(--grad-line);opacity:.32;pointer-events:none}
nav,article,footer,.hero-sec,.sec,.cta-band{position:relative;z-index:1}
/* The open phone menu is absolutely positioned inside <nav>. With nav and the
   article both at z-index 1, the article (later in the page) painted over the
   menu, so its links showed through the hero text with no panel behind them.
   Measured at 375px, 2026-09-29. The nav sits above the page instead. */
nav{z-index:40}
@media(prefers-reduced-motion:reduce){.mesh b{animation:none}}
.sec{padding:var(--sec-y) 0;position:relative;isolation:isolate}
.cta-band{position:relative;isolation:isolate}
/* Hairlines between every section made the page read as a stack of boxes.
   Space separates them now; a rule is used only where one is doing work. */
.sec + .sec{border-top:1px solid var(--border)}
.sec-head{text-align:center;max-width:41rem;margin:0 auto 2.6rem}
.sec-head h2{font-family:var(--display);font-weight:600;
  font-size:clamp(1.55rem,2.5vw,2.2rem);line-height:1.1;
  letter-spacing:-.03em;margin:0 0 .85rem}
.sec-head h2 em{font-style:normal;color:var(--brand-light)}
.sec-head p{font-size:var(--t-lg);color:var(--text-mid);margin:0}
.grid-3{display:grid;grid-template-columns:repeat(auto-fit,minmax(268px,1fr));gap:1rem}
.card{background:var(--surface);border:1px solid var(--border);border-radius:var(--radius-lg);padding:1.4rem 1.5rem;
  box-shadow:var(--lift);transition:border-color .18s,transform .18s,box-shadow .18s}
.card:hover{border-color:var(--border-strong);transform:translateY(-2px);box-shadow:var(--lift-lg)}
.card-ico{width:36px;height:36px;border-radius:var(--radius-md);background:var(--brand-soft);color:var(--brand-light);
  display:flex;align-items:center;justify-content:center;margin-bottom:.85rem}
.card h3{font-size:var(--t-lg);margin:0 0 .45rem}
.card p{font-size:var(--t-md);margin:0;color:var(--text-mid)}
.card.wide{grid-column:1/-1}

/* Before/after: a list vs a sequence */
.split{display:grid;grid-template-columns:1fr 1fr;gap:1rem}
@media(max-width:760px){.split{grid-template-columns:1fr}}
.split-col{background:var(--surface);border:1px solid var(--border);border-radius:var(--radius-lg);padding:1.3rem 1.4rem;box-shadow:var(--lift);display:flex;flex-direction:column}
.split-col.good{border-color:var(--brand)}
.split-tag{font-size:var(--t-2xs);font-weight:700;letter-spacing:.08em;text-transform:uppercase;
  color:var(--text-dim);margin-bottom:.8rem}
.split-col.good .split-tag{color:var(--brand-light)}
.split-list{list-style:none;margin:0;padding:0;font-size:var(--t-base)}
.split-list li{padding:.42rem 0;border-bottom:1px solid var(--border);color:var(--text-mid);
  display:flex;gap:.55rem;align-items:flex-start}
.split-list li:last-child{border-bottom:0}
.split-list .n{color:var(--brand-light);font-weight:700;font-family:var(--mono);font-size:var(--t-xs);flex:0 0 auto}
.split-phase{font-size:var(--t-2xs);text-transform:uppercase;letter-spacing:.07em;color:var(--brand-light);
  font-weight:700;padding-top:.6rem}

/* Index chart, drawn from the measured dataset */
.chart{background:var(--surface);border:1px solid var(--border);border-radius:var(--radius-lg);padding:1.5rem 1.6rem;box-shadow:var(--lift)}
.bar-row{display:grid;grid-template-columns:130px 1fr 46px;gap:0.8rem;align-items:center;margin-bottom:.62rem}
.bar-lbl{font-size:var(--t-sm);color:var(--text-mid);text-align:right}
.bar-track{height:9px;background:var(--surface-3);border-radius:0;overflow:hidden}
.bar-fill{display:block;height:100%;border-radius:var(--radius-pill);
  background:var(--brand)}
.bar-val{font-size:var(--t-sm);font-weight:700;color:var(--text);font-variant-numeric:tabular-nums}
.chart-note{font-size:var(--t-sm);color:var(--text-dim);margin:1.1rem 0 0}
/* Prose inside a wide container. `.wrap-wide` is 1080px so a comparison
   table is not cramped; a table wants that width and a sentence does not.
   Measured on the live homepage at 1600px: the pricing caveat ran 1080px
   wide across 316 characters, about 140 characters a line, and the chart
   note 1027px. Ordinary paragraphs sit at 820px because .wrap caps them.
   Found by probing a width the visual gate had never rendered.
   The footer's "More from Kerr & Company" paragraph sits in the footer's
   .wrap-wide too, so it takes the same cap rather than a style of its own. */
.price-caveat,.chart-note,.claims-note,.foot-more{max-width:68ch}

/* Email capture. Quiet on purpose: it sits after the buy CTA and must not
   compete with it. Someone ready to buy should not be diverted into a form. */
.sub{display:flex;gap:0.55rem;flex-wrap:wrap;align-items:flex-end;margin:1.1rem 0 .6rem}
.sub-label{position:absolute;width:1px;height:1px;overflow:hidden;clip:rect(0 0 0 0);white-space:nowrap}
.sub input[type=email]{flex:1 1 15rem;min-width:0;padding:0.6rem .8rem;
  font:inherit;font-size:var(--t-md);color:var(--text);background:var(--surface);
  border:1px solid var(--border);border-radius:var(--radius-sm)}
.sub input[type=email]:focus-visible{outline:2px solid var(--brand);outline-offset:1px;border-color:var(--brand)}
.sub .btn{flex:0 0 auto}
.sub-fine{font-size:var(--t-sm);color:var(--text-dim);line-height:1.55;margin:.2rem 0 0}
@media(max-width:34rem){.sub input[type=email]{flex:1 1 100%}.sub .btn{width:100%}}
.win-wait{max-width:34rem;margin:1.6rem auto;padding:1rem 1.1rem;border:1px solid var(--border);border-radius:var(--radius-md);background:var(--surface)}
.win-wait[hidden],.win-wait-row[hidden]{display:none}
.win-wait-ask{display:block;font-size:var(--t-md);color:var(--text);margin:0 0 .7rem;line-height:1.5}
.win-wait-row{display:flex;gap:.55rem;flex-wrap:wrap}
.win-wait-row input[type=email]{flex:1 1 15rem;min-width:0;padding:.6rem .8rem;border:1px solid var(--border-strong);border-radius:var(--radius);background:var(--bg);color:var(--text);font:inherit}
.win-wait-row input[type=email]:focus-visible{outline:2px solid var(--brand);outline-offset:1px;border-color:var(--brand)}
.win-wait-hp{position:absolute;left:-9999px;width:1px;height:1px;overflow:hidden}
.win-wait-msg{font-size:var(--t-sm);color:var(--text-dim);margin:.5rem 0 0;min-height:1.2em}
.win-wait-msg.is-bad{color:var(--bad-text)}
@media(max-width:34rem){.win-wait-row input[type=email]{flex:1 1 100%}.win-wait-row .btn{width:100%}}
.win-wait .btn,.win-wait-row input[type=email]{min-height:44px}
.cta-band{text-align:center;padding:4.2rem 0}
.cta-band h2{font-size:clamp(1.7rem,3vw,2.3rem);letter-spacing:-.028em;margin-bottom:.7rem}
.cta-band p{font-size:var(--t-lg);color:var(--text-mid);max-width:34rem;margin:0 auto 1.6rem}
.cta-band .founder-note{font-size:var(--t-md);margin:2rem auto 0}
.faq{padding:var(--sec-y) 0}
.faq h2{margin:0 0 1.2rem}
.faq-item{border-top:1px solid var(--border);padding:1.15rem 0}
.faq-item h3{font-size:var(--t-lg);margin:0 0 .4rem}
.faq-item p{font-size:var(--t-md);margin:0}

/* Teal lighting, a frosted navigation bar, and button highlights. */

/* 1. Light bleeding down from the top behind the hero, with a fainter pool off
   to the right. Over the ruled grid, under the type. */
.hero-sec::after{content:"";position:absolute;inset:0;pointer-events:none;z-index:0;
  background:radial-gradient(60% 55% at 50% 0%,rgba(45,212,191,.16),transparent 70%),
             radial-gradient(35% 40% at 85% 10%,rgba(94,234,212,.06),transparent 70%)}

/* 2. Frosted nav. It stays where it is rather than sticking: the founding-offer
   bar already sticks to the top of every page, and two sticky bars at top:0 put
   the nav under it. More see-through, so the glow and the grid show through it. */
nav{background:rgba(7,12,13,.72);
  -webkit-backdrop-filter:saturate(1.4) blur(16px);backdrop-filter:saturate(1.4) blur(16px)}

/* 3. Buttons that glow: a top-lit gradient between Docket's two teals, a 1px
   inset highlight and a soft teal shadow. --on-accent on #5EEAD4 is 13.1:1 and
   on #2DD4BF 10.4:1, so the label clears AA everywhere on the gradient. */
.btn{background:var(--brand) linear-gradient(180deg,#5EEAD4 0%,var(--brand) 100%);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.35),0 10px 34px -10px rgba(45,212,191,.6);
  transition:transform .15s ease,filter .15s ease,box-shadow .15s ease}
.btn:hover{background:var(--brand) linear-gradient(180deg,#5EEAD4 0%,var(--brand) 100%);filter:brightness(1.08);
  transform:translateY(-1px);
  box-shadow:inset 0 1px 0 rgba(255,255,255,.35),0 14px 40px -10px rgba(45,212,191,.75)}
.btn-ghost{background:rgba(255,255,255,.03);transition:transform .15s ease,background .15s ease}
.btn-ghost:hover{transform:translateY(-1px)}

/* 4. Cards that lift: a faint top-lit fill, and on hover a 2px rise with a teal
   ring and glow under the existing lift. */
.card,.split-col{background:linear-gradient(180deg,var(--surface-2) 0%,var(--surface) 100%)}
.card:hover,.split-col:hover{border-color:rgba(45,212,191,.28);
  box-shadow:0 0 0 1px rgba(45,212,191,.12),0 30px 80px -30px rgba(45,212,191,.42),var(--lift-lg)}
.split-col{transition:border-color .18s,transform .18s,box-shadow .18s}
.split-col:hover{transform:translateY(-2px)}

/* 5. The real report on a 3D stage: tilted back as it comes up the screen,
   flat by the time it is half in view. Driven by the scroll itself
   (animation-timeline), so no script is added; a browser without it, a phone
   (where a tilt costs legibility) and reduced motion all get it flat. The
   page's reveal script was tried first and flattens it as soon as 8% shows,
   which is too soon to see. */
.shot-stage{perspective:1600px}
.shot-stage img{transform-origin:50% 0;
  box-shadow:0 0 0 1px rgba(45,212,191,.18),0 40px 120px -30px rgba(45,212,191,.45),0 30px 60px -20px #000}
@keyframes stage-in{from{transform:rotateX(14deg) scale(.98)}to{transform:none}}
@supports (animation-timeline:view()){
  @media(min-width:641px) and (prefers-reduced-motion:no-preference){
    .shot-stage img{animation:stage-in linear both;animation-timeline:view();
      animation-range:entry 0% cover 50%}}}

@media(prefers-reduced-motion:reduce){
  .btn,.btn:hover,.btn-ghost:hover,.split-col:hover{transform:none}}
</style>
"""


def _mark(size: int = 22, color: str = "var(--brand)") -> str:
    """The Docket shield, inline so there is no extra request and no flash."""
    return (
        f'<svg viewBox="0 0 1024 1024" width="{size}" height="{size}" aria-hidden="true">'
        f'<path d="M512 122 L866 242 L866 522 C866 706 714 838 512 902 '
        f'C310 838 158 706 158 522 L158 242 Z" fill="{color}"/>'
        f'<g fill="none" stroke="var(--bg)" stroke-width="112" stroke-linecap="round" '
        f'stroke-linejoin="round"><path d="M348 636 L676 396"/>'
        f'<path d="M540 388 L688 388 L688 536"/></g></svg>'
    )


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

#: The section links, written once: the desktop row and the phone menu both
#: print them, and two hand-kept lists are how one of them loses a link.
#:
#: 2026-12-16 (CEO, lever L13): the menu is five links and one button, down from eight links and one button. The three
#: that left (The Index, Best, Fix it) are linked from the footer on every page instead, so no page lost an internal
#: link to them; /index/ was already in the footer's first column.
_NAV_LINKS = """<a href="/learn/">Learn</a>
<a href="/vs/">Compare</a>
<a href="/for/">For you</a>
<a href="/about/">About</a>"""

#: The one thing a visitor can try for free, in the menu on every page (the
#: CEO's revenue pass, 2026-09-29: Docket cannot be tried free, the checker
#: can, and 5 of 138 pages linked it). Listed first so it is the first thing
#: in the phone menu too.
_CHECKER_NAV = '<a href="/tools/" data-ev="Free check" data-ev-button="nav">Free tools</a>\n'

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


def _nav(checker: bool) -> str:
    links = (_CHECKER_NAV if checker else "") + _NAV_LINKS
    return f"""<nav><div class="wrap-wide nav-inner">
<a class="nav-brand" href="/" aria-label="Docket SEO">{_mark(23)}<span>Docket<i>SEO</i></span></a>
<div class="nav-links">
{links}
</div>
<details class="nav-more"><summary aria-label="Menu"><span aria-hidden="true">&#9776;</span></summary>
<div class="nav-more-links">
{links}
</div></details>
<a class="btn" href="/download/#buy" data-ev="Buy" data-ev-button="nav">Get Docket</a>
</div></nav>"""


NAV = _nav(True)
NAV_ARM = _nav(False)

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

FOOTER = f"""<footer><div class="wrap-wide">
<div class="foot-grid">
<div><h2 class="foot-h">Docket SEO</h2>
<a href="/">Overview</a><a href="/download/">Download Docket SEO</a>
<a href="/pricing/">Price</a><a href="/facts/">Facts</a>
<a href="/index/">The Docket Index</a><a href="/learn/what-docket-checks/">What it checks</a>__FOOT_CHECKER__</div>
<div><h2 class="foot-h">Compare</h2>
<a href="/vs/screaming-frog-alternative/">vs Screaming Frog</a>
<a href="/vs/se-ranking-vs-screaming-frog/">SE Ranking vs Screaming Frog</a>
<a href="/vs/sitebulb-alternative/">vs Sitebulb</a>
<a href="/vs/ahrefs-site-audit-alternative/">vs Ahrefs</a>
<a href="/vs/semrush-site-audit-alternative/">vs Semrush</a>
<a href="/vs/">All comparisons</a>
<a href="/mac-seo-audit-tool/">SEO audit tools for Mac</a></div>
<div><h2 class="foot-h">Learn</h2>
<a href="/learn/ai-search-visibility/">AI search visibility</a>
<a href="/learn/seo-audit/">What an SEO audit is</a>
<a href="/learn/">All guides</a>
<a href="/best/">Best-of lists</a>
<a href="/how-to/">How-to fixes</a></div>
<div><h2 class="foot-h">Contact</h2>
<a href="/about/">About Docket</a>
<a href="/contact/">Get in touch</a>
<a href="/help/">Help</a><a href="/contact/">Support</a><a href="/faq/">FAQ</a>
<a href="/bot/">Our crawler</a>
<a href="{REPO}/issues">Issue tracker</a>
<a href="/legal/privacy/">Privacy</a><a href="/legal/terms/">Terms</a>
<a href="/legal/refunds/">Refunds</a>{EARN_LINK}</div>
</div>
<div class="foot-more">
{KERR_MORE}
</div>
<div class="foot-bottom">
<span>© 2026 Docket SEO · Audits run on your computer, and the reports stay there.</span>
<span>{_mark(15, "var(--text-dim)")}</span>
</div></div></footer>"""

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
  /* rule 68 row 22 (the CEO, 24 Nov 2026): on a phone Buy is the filled button and "Send myself the link" is the outline one
     under it, both inside the first 812px: heading, sale sentence, Buy, the link block, then the rest. It was the other way
     round from 23 Nov (rule 77); the 14 days after the swap measure Buy clicks against Send Mac Link taps (button phone-card). */
  .price-card{display:flex;flex-direction:column}
  .price-card>*{order:5}
  .price-card>.price-card-h{order:1}
  .price-card>.price-line{order:2}
  .price-card>.hero-cta{order:3}
  .price-card>.phone-download{order:4;margin:.6rem 0 .6rem}
  .price-card .phone-download p{margin:0 0 .6rem;font-size:var(--t-base)}
  .price-card .phone-download [data-phone-copy]{display:none}
  .price-card .phone-download .btn{background:rgba(255,255,255,.03);color:var(--text);border:1px solid var(--border-strong)}
  .hero-sec [data-ev-button="home-try-free"],
  .hero-sec [data-ev-button="home-hero-win"],
  .hero-sec .phone-link,.hero-sec .mac-alt{display:none}
  .hero-sec .hero-dl{display:none}
}
@media (max-width:700px) and (pointer:coarse){
  .phone-download .btn,.phone-download .btn-ghost{min-height:44px}
}
/* The sale bar adds 45px above the header on a phone, which left Buy's last 17px under the 812px fold at 375 on the
   live page (measured 2026-11-23, build dd237ab1dcb6). Tighter spacing in the card and above it brings it back inside. */
@media (max-width:480px){
  .hero-sub{margin-bottom:1rem}
  .hero-main>.hero-note{margin:0 0 .55rem}
  .price-card{padding:.95rem 1rem .8rem}
  .price-card-h{font-size:1.05rem;margin-bottom:.4rem}
  .price-card .price-line{margin-bottom:.6rem}
  .price-card .phone-download p{font-size:var(--t-sm);margin:0 0 .5rem}
  .price-card .hero-pills{margin-bottom:.4rem}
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
  function shows27() {{
    var prices = document.querySelectorAll('[data-checkout-price="checkengine"], [data-offer-copy]');
    var seen = Array.prototype.filter.call(prices, function (el) {{ return el.getClientRects().length; }});
    return seen.length > 0 && seen.every(function (el) {{ return el.textContent.trim().indexOf('27%') === 0; }});
  }}
  // An entry marker describes the previous hop. Confirm only this press.
  document.addEventListener('click', function (event) {{
    if (!event.isTrusted || event.defaultPrevented) return;
    var link = event.target.closest && event.target.closest('a[href^="/buy/?src="]');
    if (!link) return;
    var press = new URLSearchParams(link.search);
    press.set('ct', '1');
    // Say which sale this page shows, so checkout never charges more than the page did. No word means the lower price.
    if (shows27()) press.set('sb', '27'); else press.delete('sb');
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

WIDGETS = (
    '<!-- Privacy-friendly analytics by Plausible -->\n'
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


OFFER_STYLE = """<style>
.btn>.offer-slot,.btn-ghost>.offer-slot,.offer-then{display:inline-grid;max-width:100%;vertical-align:top;grid-template-columns:minmax(0,auto)}
.offer-slot>*{grid-area:1/1;overflow-wrap:anywhere;white-space:normal}
.btn>.offer-slot::before,.btn-ghost>.offer-slot::before,.offer-then::before{content:"__APP__";grid-area:1/1;visibility:hidden;white-space:normal;overflow-wrap:anywhere}
.btn>.bundle-slot::before,.btn-ghost>.bundle-slot::before{content:"__BUNDLE__"}
.offer-then::before{content:"__THEN__"}
.checkout-price .offer-then::before{font-weight:700}
.offer-then [hidden]{display:none!important}
.offer-then [data-sale-then]{white-space:nowrap}
td [data-offer-once][hidden]{display:inline!important;visibility:hidden}
a>.offer-slot{margin-inline-start:.35em}
a>.bundle-slot{margin-inline-start:0}
.btn>.offer-slot,.btn-ghost>.offer-slot{display:grid;margin:0;font-size:.875em;line-height:1.35}
.btn:has(.offer-slot),.btn-ghost:has(.offer-slot){white-space:normal;max-width:100%}
</style>
""".replace("__APP__", _reserve("checkengine")).replace("__BUNDLE__", _reserve("bundle")).replace("__THEN__", _reserve_line())
OFFER_GUARD = ('<script>\n'
               + checkout_runtime(OFFER)
               + '</script>\n')


def offer_fragment(main: str) -> str:
    """Mark prose and inline Buy prices. Preserve existing checkout rows and non-text content."""
    def mark(match):
        if match["link"]:
            return match["link"] + f'<span class="offer-slot" data-kc-cta><span data-checkout-price="checkengine">{OFFER["text"]}</span></span></a>'
        if match["copy"]:
            kind = "sentence" if match["copy"].endswith(".") else "compact"
            return f'<span class="offer-slot" data-kc-cta><span data-offer-copy="{kind}">{match["copy"]}</span></span>'
        return match[0]

    main = re.sub(
        r'<(?:script|style)\b[^>]*>.*?</(?:script|style)>|<div class="checkout-cta"[^>]*>.*?</a></div>|<p class="hero-buy-line".*?</p>'
        r'|<span data-(?:checkout-price|offer-copy)=[^>]+>.*?</span>'
        r'|(?P<link><a\b[^>]* href="/buy/\?src=[^>]+>(?:(?!</a>|<span class="offer-slot").)*)</a>'
        r'|<[^>]+>|(?P<copy>' + re.escape(PRICE_COMPACT) + r'\.?)', mark, main, flags=re.S)
    # A comparison cell must specify the payment frequency even during a promotion.
    hidden = "" if OFFER["sale"] else " hidden"
    return re.sub(r'(<td[^>]*>(?:<strong>)?<span class="offer-slot"[^>]*><span data-offer-copy="compact">[^<]+</span></span>)(?=(?:</strong>)?</td>)',
                  rf'\1<small data-offer-once{hidden}> Pay once.</small>', main)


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
SALE_STRIP_STYLE = ('<style>.sale-strip{display:flex;align-items:center;justify-content:center;gap:.6rem;height:2.25rem;'
                    'padding:0 .5rem;overflow:hidden;white-space:nowrap;font-size:.8125rem;line-height:1.2;'
                    'background:var(--surface-2);border-bottom:1px solid var(--border);color:var(--text)}'
                    '.sale-strip[hidden]{display:none}'
                    '.sale-strip a{display:inline-flex;align-items:center;height:1.75rem;font-weight:700;'
                    'color:var(--brand);text-decoration:underline}'
                    '.sale-strip .ss-short{display:none}'
                    '@media(max-width:430px){.sale-strip .ss-long{display:none}.sale-strip .ss-short{display:inline}}'
                    '</style>')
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
    return (f'{SALE_STRIP_STYLE}\n<aside class="sale-strip" aria-label="Sale" data-offer-once{hidden}>'
            f'<span data-checkout-price="checkengine">{OFFER["text"]}</span>'
            '<a href="/pricing/"><span>Get <span class="ss-long">Check Engine</span><span class="ss-short">it</span></span></a>'
            '</aside>\n')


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
    out.write_text(bare_css(html), encoding="utf-8")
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
        return _write_page(path_parts, filename, html)

    phone_download = filename == "index.html" and (cat, slug) in {("", ""), ("download", ""), ("tools", "website-checker")}
    home_page = (cat, slug, filename) == ("", "", "index.html")
    home_sale = FOUNDING_OPEN and not browser_only and home_page
    if (cat, slug) == ("download", ""):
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
    _own = content_date(body + " ".join(f"{q} {a}" for q, a in (faq or [])) + closer)
    if _own and published and _own > max(published, modified or ""):
        modified = _own
    url = BASE + "/" + ("/".join(path_parts) + "/" if path_parts else "")
    esc = lambda s: s.replace('"', "&quot;")  # noqa: E731

    # The Offer rides along only where a visitor can see the number it states.
    # Include the FAQ and closing CTA, which are visible after the authored body.
    price_copy = body + closer + " ".join(answer for _, answer in (faq or []))
    # A sister app can have the same price. Its offer is not an offer for this app.
    price_copy = re.sub(r"<li data-sister-offer>.*?</li>", "", price_copy, flags=re.S)
    shows_price = ((cat, slug) not in {("", "dl"), ("", "thank-you")}
                   and price_sentence() in re.sub(r"<[^>]+>", "", price_copy))
    # The same rule for the free version: the Free offer rides along only where
    # the page states what free is.
    blocks = [_entity_schema(with_offer=shows_price, with_free=FREE_LINE in body)]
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
            f'<div class="faq-item"><h3>{q}</h3><p>{a}</p></div>' for q, a in faq
        )
        # `.wrap` matters here: every other block on the page is inside one, and
        # the FAQ was emitted bare. On a wide window it ran flush to both edges
        # of the viewport with zero left padding while the nav and footer above
        # and below it stayed centred — visible immediately in a screenshot and
        # invisible to every gate, because nothing overflowed and no link broke.
        faq_html = (f'<section class="faq" id="faq"><div class="wrap">'
                    f'<h2>Common questions</h2>{items}</div></section>')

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
                free = (FREE_DL_STYLE + FREE_SHORT_LINE) if (cat, slug) in FREE_LINE_PAGES else ""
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
        opening = (f'<article><div class="{wrap_class}">'
                   f'<div class="crumb">{crumb}</div><h1>{h1}</h1>'
                   + _byline(published, modified))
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
    checkout_style = CHECKOUT_CTA_STYLE + "\n" if 'class="checkout-cta"' in body + closer else ""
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
<html lang="en">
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
<meta name="theme-color" content="#070C0D">
<meta name="color-scheme" content="dark">
<meta name="build-id" content="__BUILD_ID__">
{robots}{f'<link rel="canonical" href="{url}">' if not noindex else ''}
<link rel="preload" href="/fonts/dmsans-latin.woff2" as="font" type="font/woff2" crossorigin>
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
{HOME_PROOF_STYLE + chr(10) if home_page else ""}{OFFER_STYLE if sale_bar else ""}{checkout_style}{schema}
{sale_bar if checkout_style else ''}{analytics}
{"" if browser_only else META_PIXEL}{'' if checkout_style else sale_bar}</head>
<body{body_class}>
<a class="skip-link" href="#main">Skip to content</a>
<div class="mesh" aria-hidden="true"><b class="m1"></b><b class="m2"></b><b class="m3"></b></div>
<div class="grid-ovl" aria-hidden="true"></div>
{'<div class="home-sale-slot" aria-hidden="true"></div>' + chr(10) if home_sale else ''}{NAV_ARM if (cat, slug) in LINK_ARMS else NAV}
{OFFER_GUARD if sale_bar else ""}<main id="main">
{opening}
{body}{tool_app_callout() if cat == "tools" and slug else ""}{faq_html}{read_next(cat, slug) if not noindex else ""}{closer}
{closing}
</main>
{(FOOTER_ARM if (cat, slug) in LINK_ARMS else FOOTER).replace(EARN_LINK, EARN_LINK if (cat or slug) else "")}{chr(10) + PHONE_DOWNLOAD_JS if phone_download else ""}
{landing}{BUY_ATTRIBUTION_JS + chr(10) if 'href="/buy/?src=' in price_copy else ''}{"" if browser_only or (cat, slug) == ("", "thank-you") else FOUNDING_MOUNT}
<script>
/* Scroll reveal. Every reference site animates content in; this one shipped no
   behavioral JavaScript at all, which is part of why it read as inert.

   THREE FAILSAFES, because a reveal that does not fire is content nobody can
   read, and this project's own tooling has been bitten by exactly that: the
   portfolio screenshot tool once captured 10,500px of blank because an
   IntersectionObserver never fired for offscreen sections, and the file passed
   every check because it was the right height and a plausible size.
     1. the hiding class is added BY this script, so with JS off, blocked, or
        still parsing, nothing is hidden and the page is simply static;
     2. reduced-motion, or no IntersectionObserver, returns before anything is
        hidden at all;
     3. a hard timeout reveals everything after 1.4s whatever the observer did,
        so the worst case is an un-animated page, never an empty one. */
(function () {{
  /* A looping autoplay video is motion nobody asked for, and CSS cannot stop
     it. `prefers-reduced-motion` can hide or freeze almost anything except a
     playing <video>. So the script pauses it and rewinds to the poster frame,
     which is a real frame of the same run, so nothing is lost.
     A sister site carries ten prefers-reduced-motion blocks to this file's
     two; this is the one that was actually missing something. */
  try {{
    if (window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches) {{
      document.querySelectorAll('video[autoplay]').forEach(function (v) {{
        v.removeAttribute('autoplay'); v.pause(); v.currentTime = 0;
      }});
    }}
  }} catch (e) {{ /* a video that keeps playing is not worth throwing over */ }}
  /* GRANULARITY IS THE EFFECT. Measured on a sister site: 51 revealed units,
     median height 171px, SIX in view at once. This page had 31 large ones and
     only TWO in flight at any scroll position, which is why it read as sections
     popping rather than a page assembling itself. Adding the smaller units (
     the faq rows, the chart rows, the ranked rows, the notes) roughly doubles
     the count without touching any markup. */
  var SEL = '.sec-head, .card, .split-col, .shot, .chart, .stat, .hero-media, .rank-demo,'
          + '.faq-item, .bar-row, .rank-row, .hero-note, .cta-shot, .coverage,'
          + '.wrap-tbl, .callout, figure,'
          /* ARTICLES ARE 57 OF THE 58 PAGES and were getting almost none of
             this: measured 2-4 reveal units each, none of them in the viewport
             at load, so the 1.4s failsafe revealed them and nothing ever
             animated. The list above is homepage-shaped (`.card`, `.chart`,
             `.rank-row`), and an article is <h2>, <h3>, <pre> and prose.

             HEADINGS AND BLOCKS ONLY, never <p>. Fading in body text as
             somebody reads it is a different and worse thing than a section
             arriving; the point is to animate structure, not sentences. */
          + 'article h2, article h3, article pre, article .lede,'
          + 'article table, article blockquote';
  var els = [].slice.call(document.querySelectorAll(SEL));
  if (!els.length) return;
  var show = function (e) {{ e.classList.add('is-in'); }};
  var reduced = window.matchMedia && matchMedia('(prefers-reduced-motion: reduce)').matches;
  if (reduced || !window.IntersectionObserver) return;
  /* Nothing on the first screen is hidden at load to be faded in: a visitor should see the page, not wait for it. */
  var fold = window.innerHeight;
  els = els.filter(function (e) {{ return e.getBoundingClientRect().top >= fold; }});
  if (!els.length) return;
  els.forEach(function (e) {{ e.classList.add('will-reveal'); }});
  /* Outlier staggers by hand: 15 elements carry .d1, 9 carry .d2, 4 carry .d3,
     at .08/.16/.24s. Deriving it from position in the parent gets the same
     cascade with no markup: the second sibling waits .08s, the third .16s, the
     rest .24s, so a row of cards arrives in sequence rather than as a block. */
  els.forEach(function (e) {{
    if (!e.parentElement) return;
    var sibs = [].slice.call(e.parentElement.children).filter(function (c) {{
      return c.classList.contains('will-reveal');
    }});
    var i = sibs.indexOf(e);
    if (i === 1) e.classList.add('rd1');
    else if (i === 2) e.classList.add('rd2');
    else if (i > 2) e.classList.add('rd3');
  }});
  /* TWO-WAY, and the observer is deliberately NOT unobserved. That call is
     what made this one-shot: the page filled in on the way down and stayed
     filled. Outlier toggles on both edges so content leaves the way it came. */
  var ran = false;
  var io = new IntersectionObserver(function (entries) {{
    ran = true;
    entries.forEach(function (x) {{ x.target.classList.toggle('is-in', x.isIntersecting); }});
  }}, {{ rootMargin: '0px 0px -8% 0px', threshold: 0.08 }});
  els.forEach(function (e) {{ io.observe(e); }});
  /* THE FAILSAFE HAD TO GET MORE PRECISE. "nothing is revealed yet" is not the
     same as "the observer never ran": on an article page every revealed unit is
     below the fold at load, so nothing was intersecting, the failsafe concluded
     the observer was dead and pinned all of them visible permanently, which
     silently disabled the two-way behavior on 57 of the 58 pages.

     IntersectionObserver invokes its callback once for every element it is
     given, intersecting or not, so a flag set inside the callback is a direct
     answer to "did this run". */
  setTimeout(function () {{
    if (!ran) els.forEach(show);
  }}, 1400);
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
