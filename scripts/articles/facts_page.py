"""/facts/: the plain facts about Check Engine SEO on one page, for a buyer and for anyone writing about it.

Every value comes from the shipped build's own records (render.py, facts.py, data/checks.csv) or from the price file, so a
release or a sale changes this page with the rest of the site. What goes online is a short form of /legal/privacy/.
"""
import csv
from collections import Counter
from pathlib import Path

import facts as F
from render import (DMG_SIZE, LINUX, MAC_HW, MACOS, N_CHECKS, N_LANES, REFUND_DAYS, SAMPLE_REPORT_URL, WIN_PUBLISHER,
                    WIN_SETUP_SIZE, WINDOWS, buy_block, price_sentence, render)

CHECKS = Path(__file__).resolve().parents[2] / "data" / "checks.csv"


def _row(name: str, value: str) -> str:
    return f'<tr><th scope="row">{name}</th><td>{value}</td></tr>'


def _areas() -> str:
    with CHECKS.open(encoding="utf-8") as fh:
        areas = Counter(row["lane_label"] for row in csv.DictReader(fh))
    return "\n".join(_row(name.replace("&", "&amp;"), str(n)) for name, n in areas.most_common())


def build() -> Path:
    windows = (_row("Windows", f"64-bit Windows. The installer is {WIN_SETUP_SIZE}, signed by "
                    f"{WIN_PUBLISHER.replace('&', '&amp;')}.") if WINDOWS else "")
    linux = _row("Linux", "A command-line version for x86_64.") if LINUX else ""
    body = f"""
<p class="lede">Check Engine SEO is an SEO audit app for Mac and Windows that you pay for once: {price_sentence()}</p>
{buy_block("facts-page", try_app="facts-page-try-free", phone=False, sale_first=True)}

<h2>Computers and downloads</h2>
<div class="wrap-tbl"><table class="cmp">
<thead><tr><th scope="col">Computer</th><th scope="col">What you need</th></tr></thead>
<tbody>
{_row("Mac", f"{MACOS} or later, with {MAC_HW}. The download is {DMG_SIZE}, signed with our Apple Developer ID and notarized by Apple.")}
{windows}
{linux}
{_row("Account", "None. The free version needs no key and no sign-up.")}
</tbody></table></div>

<h2>License and price</h2>
<div class="wrap-tbl"><table class="cmp">
<thead><tr><th scope="col">Question</th><th scope="col">Answer</th></tr></thead>
<tbody>
{_row("Price", price_sentence())}
{_row("Subscription", "No. One payment, no renewal date.")}
{_row("Computers", f"One license covers {F.licence_covers()}.")}
{_row("Websites", "Any number, including your clients' sites.")}
{_row("Updates", "Every 1.x update is included.")}
{_row("Refund", f"{REFUND_DAYS} days, no conditions.")}
{_row("Free version", "A full audit with your score, every problem by name, and the top problem in full with its fix.")}
{_row("Paid version", "The fix for every problem, the ranked plan, the markup to paste and the PDF report.")}
</tbody></table></div>

<h2>What it checks</h2>
<p>{N_CHECKS} checks in {N_LANES} areas. <a href="/learn/what-docket-checks/">Read every check by name</a>.</p>
<div class="wrap-tbl"><table class="cmp">
<thead><tr><th scope="col">Area</th><th scope="col">Checks</th></tr></thead>
<tbody>
{_areas()}
</tbody></table></div>

<h2>What you can take out of it</h2>
<p>The paid version saves an audit as PDF, HTML, CSV, Markdown or JSON. The PDF can carry your own name and logo.
<a href="{SAMPLE_REPORT_URL}">Open a sample report</a>. The app also has a command line, and Claude or ChatGPT on your computer
can <a href="/how-to/audit-your-site-from-an-ai-assistant/">run an audit through it</a>.</p>

<h2>What goes online</h2>
<p>Audits run on your computer, and the reports stay there. The app goes online to read the site you audit and the links on it,
to check your license and to look for updates. It also sends us three anonymous counts, with no site address or audit result.
Some checks ask Google or DNS about the site: page speed, search suggestions and
mail setup. You can turn those off with one box, and {F.speed_reader()} then measures page speed itself. <a href="/legal/privacy/">The privacy page lists every request</a>.</p>

<h2>Who makes it</h2>
<p>Matthew Kerr writes it, and Kerr &amp; Company LLC sells it. <a href="/about/">More about us</a>.</p>
"""
    return render(
        cat="", slug="facts",
        title="Check Engine SEO facts: computers, price, license, checks",
        desc=(f"What Check Engine SEO runs on, its {N_CHECKS} checks, what one license covers, the price you pay once and what "
              "the app sends online."),
        h1="Check Engine SEO: the facts",
        crumb='<a href="/">Docket</a> / Facts',
        body=body,
        schema_type="",
    )
