"""Help routes. Each answer is condensed from the page named in its data record."""
from __future__ import annotations

from html import escape
import json
from pathlib import Path

import facts as F
import brand
import render as R


def answer_values() -> dict:
    price_words = R.price_sentence()
    return {
        "PRICE_WORDS": price_words,
        "STORE_NOTE": brand.STORE_NOTE,
        "PLATFORMS": R.PLATFORMS,
        "MACOS": R.MACOS,
        "MAC_HW": R.MAC_HW,
        "LICENCE_COVERS": F.licence_covers(),
        "REFUND_DAYS": R.REFUND_DAYS,
        "SUPPORT_EMAIL": R.SUPPORT_EMAIL,
        "N_LANES": R.N_LANES,
        "FREE_LINE": R.FREE_LINE,
        "KEY_REPORT_INSTRUCTION": R.KEY_REPORT_INSTRUCTION,
        "SPEED_READER": F.speed_reader(),
    }


def answers() -> list[dict]:
    records = json.loads((R.DATA / "help-answers.json").read_text(encoding="utf-8"))
    # Keep the old data record from making activation a condition of running an audit.
    # This launch fix is confined to scripts; the source claim still matches /download/.
    for item in records:
        if item["id"] == "mac":
            item["source"]["claim"][0] = "On an Intel Mac, get the app for Mac (Intel)"
        if item["id"] == "activate":
            item["answer"] = "Your license key arrives by email with your receipt. {KEY_REPORT_INSTRUCTION}"
            item["help_answer"] = "Use the key sent with your purchase receipt. {KEY_REPORT_INSTRUCTION}"
            item["source"]["claim"] = ["The license key arrives with your receipt.", "{KEY_REPORT_INSTRUCTION}"]
    return records


def question_answer(item: dict, *, brief: bool = False) -> tuple[str, str]:
    template = item.get("help_answer", item["answer"]) if brief else item["answer"]
    answer = escape(template.format_map(answer_values()))
    if "{PRICE_WORDS}" in template and R.FOUNDING_OPEN:
        launch = escape(R.founding_price_sentence())
        answer = answer.replace(launch, f'<span{R.FOUNDING_UNTIL}>{launch}</span>', 1)
    source = escape(item["source"]["source_path"], quote=True)
    return escape(item["question"]), f'{answer} <a href="{source}">More: full guide</a>'


def help_index() -> Path:
    quick = {item["id"]: item for item in answers()}
    body = """
<p class="lede">Want to run your first audit, open the full report or check a finding?
Start with the task below. Each link goes to the guide that explains it.</p>

<h2>Get it running on Mac and Windows</h2>
<ul>
<li><a href="/download/">On a Mac: choose the Mac or Intel download and run your first audit</a>.</li>
<li><a href="/download/">On Windows: get the installer or the Microsoft Store app</a>.</li>
</ul>

<h2>Buy and activate</h2>
<ul>
<li><a href="/pricing/">Check the price and what a purchase includes</a>.</li>
<li><a href="/download/">Find the key on your receipt and paste it into the app</a>.</li>
<li><a href="/legal/terms/">Read the license rules and how to move to another computer</a>.</li>
<li><a href="/legal/refunds/">Read the refund policy and how to ask</a>.</li>
</ul>

<h2>Read the report</h2>
<ul>
<li><a href="/learn/seo-audit/">Understand what an audit covers and how to read it</a>.</li>
<li><a href="/learn/priority-model/">See how findings are put in order</a>.</li>
<li><a href="/score-card/">Read a score card and see what the full report adds</a>.</li>
<li><a href="/learn/what-docket-checks/">Look up what Docket checks</a>.</li>
<li>To save an earlier report as a PDF, open <strong>Reports</strong> and choose <strong>PDF</strong> beside it.</li>
</ul>

<h2>Use it with an AI assistant</h2>
<ul>
<li><a href="/how-to/audit-your-site-from-an-ai-assistant/">Set up the local MCP connection on Mac or Windows</a>.</li>
<li><a href="/ai-assistants/">Choose between a single-page check and a whole-site audit</a>.</li>
</ul>

<h2>Fix a problem</h2>
<ul>
<li><a href="/how-to/">Find the fix guide for a problem in your audit</a>.</li>
<li><a href="/support/">Get help with a license or audit finding</a>.</li>
<li><a href="/contact/">Report a crash, bug or finding you think is wrong</a>.</li>
</ul>
<p>Before you write to us, have three things ready: the version number at the top right of the app, which operating system you use, and what you were doing when it went wrong. With those we can usually answer the first time.</p>
<p>Need to contact us? <a href="/contact/">Get help with a purchase or prepare a bug report</a>.</p>
<p>Still deciding, or just installed? <a href="/faq/">Read the buyer and setup questions</a>.</p>
"""
    return R.render(
        cat="help", slug="", title="Docket help: setup, reports and fixes",
        desc="Get help with your Docket site audit on Mac or Windows. Find setup, activation, report guides, AI assistant setup and support.",
        h1="What do you need help with?",
        crumb='<a href="/">Docket</a> / Help', body=R.with_next_step(body, "page-help", short=True),
        schema_type="CollectionPage",
        faq=[question_answer(quick[key], brief=True) for key in ("try", "price", "activate")],
    )


def support() -> Path:
    body = f"""
<p class="lede">Need help with a license, refund or payment? Email
<a href="mailto:{R.SUPPORT_EMAIL}">{R.SUPPORT_EMAIL}</a>, or reply to your receipt.
Keep those details private. <a href="/contact/">More: contact options</a>.</p>

<h2>A finding looks wrong</h2>
<p>Use the <a href="{R.ISSUES}/new">public issue tracker</a>. Send the details below so
the same crawl can be run and the finding can be checked.</p>
<ul>
<li>The URL you audited.</li>
<li>The check ID printed beside the finding.</li>
<li>What you expected instead, and why. Link to the specification or vendor documentation
if it supports your case.</li>
</ul>
<p><a href="/contact/">More: what a good bug report contains</a>.</p>

<h2>The app crashed or has a bug</h2>
<p><a href="{R.ISSUES}/new">Open an issue</a> and say what you were doing.
For a Mac or Windows report, include your macOS or Windows version.
<a href="/contact/">More: reporting a crash or bug</a>.</p>

<h2 id="lost-key">I can't find my license key</h2>
<p>The key came by email from Dodo Payments, with your receipt. Search your inbox and spam folder for "Dodo Payments".
If it isn't there, email <a href="mailto:{R.SUPPORT_EMAIL}">{R.SUPPORT_EMAIL}</a> from the address you used at checkout and we'll find it.</p>

<h2>A license or payment problem</h2>
<p>Email <a href="mailto:{R.SUPPORT_EMAIL}">{R.SUPPORT_EMAIL}</a> or reply to your receipt.
These requests carry a name and order reference, so keep them out of the public tracker.
<a href="/contact/">More: private contact</a>.</p>
<ul>
<li><a href="/legal/terms/">License rules, moving computers and a lost or broken computer</a>.</li>
<li><a href="/legal/refunds/">Refund rules, how to ask and what happens to your copy</a>.</li>
</ul>

<h2>A security problem</h2>
<p>Use the <a href="{R.REPO}/security/advisories/new">private security advisory form</a>.
<a href="/contact/">More: reporting a security problem</a>.</p>

<h2>What happens next</h2>
<p>I read every email myself. Send the page address and the check ID and you'll get a specific answer.
<a href="/contact/">More: what to expect back</a>.</p>
<p>For setup or help reading an audit, <a href="/help/">choose a help guide</a>.
For purchase and setup questions, <a href="/faq/">read the FAQ</a>.</p>
"""
    return R.render(
        cat="support", slug="", title="Docket support: license, billing and bug reports",
        desc="Get Docket support for a license, payment or site audit finding. Find what to send with a bug report and links to the refund and license rules.",
        h1="Get help with Docket",
        crumb='<a href="/">Docket</a> / <a href="/help/">Help</a> / Support',
        body=R.with_next_step(body, "page-support", short=True), schema_type="ContactPage",
    )


def faq() -> Path:
    items = answers()
    # Keep the shared FAQ renderer, including its visible markup and FAQPage schema.
    # Data order puts the buyer questions first, followed by installed-app help.
    body = """
<p class="lede">Can you try Docket before paying, and what happens after you install it?
The answers below cover the purchase, your first audit and where to get help.</p>
<p>Start with trying the app, its price, your computer and the license. Then read about setup,
reports and problems after installing. Each answer links to the page with the full details.</p>
<p>Want a guide for a task? <a href="/help/">Choose a help guide</a>.
Need to report a problem? <a href="/contact/">Contact support</a>.</p>
"""
    return R.render(
        cat="faq", slug="", title="Docket FAQ: buying, setup and your first audit",
        desc="Questions about buying Docket and running a site audit. Read about the free version, price, license, Mac and Windows setup, reports and support.",
        h1="Before you buy and after you install",
        crumb='<a href="/">Docket</a> / <a href="/help/">Help</a> / FAQ',
        body=R.with_next_step(body, "page-faq", short=True), schema_type="", faq=[question_answer(item) for item in items],
    )


def build_all() -> list[Path]:
    return [help_index(), faq(), support()]
