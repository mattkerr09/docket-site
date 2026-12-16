#!/usr/bin/env python3
"""Download, legal and audience/how-to hubs.

Built because Docket audited its own site and found the links to these pages were
broken. Dogfooding caught it in the first run, which is the argument for the
product in miniature.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import facts as F  # noqa: E402
sys.path.insert(0, str(Path(__file__).resolve().parent))
from corrections_cases import CASES  # noqa: E402
from guide_crawler_links import render_section as crawler_links  # noqa: E402

#: The optional checks that reach the network, spelled, from the engine's
#: registry. It was the word "four" here while the registry held five.
CONNECTORS_WORD = F.optional_connectors_word()
CONNECTORS_WORD_CAP = CONNECTORS_WORD.capitalize()
from render import SITE_BRAND, recorded_with, KEY_REPORT_INSTRUCTION
from brand import CLI, HOST, LEGACY_HOST, NAME, STORE_NOTE, DOWNLOAD_NAME_NOTE
from render import (MS_STORE, _human_date, bundle_link, windows_waitlist, windows_download, WINDOWS, WIN_SETUP, WIN_SETUP_SIZE, WIN_PUBLISHER, with_next_step, installer_link, FREE_LINE, INTEL, INTEL_DMG, INTEL_DMG_SIZE, MAC_HW, MACS, NO_BUILDS, PAY4_FOUNDING,
    FREE_CLAUSE,  # noqa: E402
    BETA_FREE, BILLING_EMAIL, COMPETITORS, DMG, DMG_SIZE, MACOS, GOVERNING_LAW, ISSUES,
    LINUX, LINUX_NAME, LINUX_SIZE, N_CHECKS, N_LANES, PRICE_COMPACT, PROCESSOR,
    RELEASE, SELLER, SELLER_REG_NO, SUMS, price_note_html, render,
    seller_address, buy_block, founding_price_sentence, FOUNDING_OPEN, FOUNDING_ENDS_AT, FOUNDING_END_DAY_US, FOUNDING_AFTER_DAY, SUPPORT_EMAIL, SELLER_CITY,
)

CLI_LABEL = (f'<code>{CLI}</code> (the old name, <code>docket</code>, still works)'
             if SITE_BRAND == "checkengine" else '<code>docket</code>')


# The free result as a visitor sees it, from one real run (docket-app
# scripts/shot_free.mjs: the installed free engine on our own site, the figures
# read from the engine's own result). Every number in the figure comes from
# data/free-run.json; none is typed here.

#: The day the MCP config and behaviour on /for/developers/ were last run against a notarised copy of the live DMG
#: (handshake, tools/list, an audit on an unactivated copy). A date, not a version: it stays true.
MCP_CHECKED_HUMAN = "5 November 2026"
import datetime as _dt  # noqa: E402
import html as _html  # noqa: E402
import json as _json  # noqa: E402
import re as _re  # noqa: E402

_FREE_RUN = _json.loads((Path(__file__).resolve().parent.parent.parent / "data" / "free-run.json").read_text())

# Enable only after J5's MailerLite forwarding and confirmation email are live.
EMAIL_BOX_ENABLED = False
_REMINDER_LAST_DAY = (_dt.datetime.fromisoformat(FOUNDING_ENDS_AT.replace("Z", "+00:00"))
                      - _dt.timedelta(hours=10)).date()
_EMAIL_CORRECTED = _dt.date(2026, 11, 8)
_REMINDER_PROMISE = ("Not ready today? We'll email you to confirm, and once more the day before the sale "
                     f"ends on {FOUNDING_END_DAY_US}. Then we delete your address.")
_NEWS_PROMISE = ("New checks in the connector and the app, about once a month. "
                 "Every email has a one-click unsubscribe.")

SUBSCRIBE_JS = """
function subscribedOk(status, bodyText) {
  if (!(status >= 200 && status < 300)) return false;
  try { var body = JSON.parse(bodyText); return body !== null && body.ok === true; }
  catch (e) { return false; }
}
(function () {
  var card = document.getElementById('email-box');
  var form = card.querySelector('form');
  var message = card.querySelector('[role="status"]');
  var button = form.querySelector('[type="submit"]');
  function offer() {
    var news = new Date().toISOString().slice(0, 10) > '__REMINDER_LAST_DAY__';
    form.elements.source.value = news ? 'docket-news' : 'docket-price-reminder';
    card.querySelector('[data-promise]').textContent = news ? __NEWS__ : __REMINDER__;
    button.textContent = news ? 'Keep me posted' : 'Remind me';
  }
  document.addEventListener('click', function (event) {
    var link = event.target.closest && event.target.closest('a[data-ev="Download"]');
    if (!link || link.href.indexOf('https://kerr-affiliate-hub.kerrco.workers.dev/dl/docket?') !== 0) return;
    offer();
    var host = link.closest('.buy-block') || link.closest('p, li') || link;
    if (host.tagName === 'LI') host.appendChild(card);
    else host.insertAdjacentElement('afterend', card);
    card.hidden = false;
  });
  card.querySelector('[data-dismiss]').addEventListener('click', function () { card.hidden = true; });
  form.addEventListener('submit', async function (event) {
    event.preventDefault();
    if (button.disabled) return;
    offer();
    button.disabled = true;
    message.textContent = '';
    try {
      var response = await fetch(form.action, {
        method: 'POST', body: new URLSearchParams(new FormData(form)), credentials: 'omit'
      });
      if (!subscribedOk(response.status, await response.text())) throw new Error('subscribe failed');
      form.hidden = true;
      message.textContent = 'Done. Check your inbox to confirm.';
    } catch (e) {
      message.textContent = 'That did not go through. Please try again.';
    } finally { button.disabled = false; }
  });
})();
""".replace("__REMINDER_LAST_DAY__", _REMINDER_LAST_DAY.isoformat()).replace("__NEWS__", _json.dumps(_NEWS_PROMISE)).replace("__REMINDER__", _json.dumps(_REMINDER_PROMISE))


def email_box(today: _dt.date | None = None) -> str:
    """No markup or handler while disabled; otherwise reveal only after a Download click.

    The build date sets the no-JS form's source. The handler also checks the date
    when shown and submitted, so an older page cannot join the expired list.
    """
    if not EMAIL_BOX_ENABLED:
        return ""
    reminder = (today or _dt.datetime.now(_dt.timezone.utc).date()) <= _REMINDER_LAST_DAY
    source = "docket-price-reminder" if reminder else "docket-news"
    promise = _REMINDER_PROMISE if reminder else _NEWS_PROMISE
    return f"""
<section class="callout compact" id="email-box" hidden aria-label="Optional email list">
<button type="button" data-dismiss aria-label="Close email box">Close</button>
<p data-promise>{_html.escape(promise)}</p>
<form method="post" action="https://kerr-subscribe.kerrco.workers.dev">
<input type="hidden" name="source" value="{source}">
<label for="sub-email">Email</label>
<input id="sub-email" name="email" type="email" required autocomplete="email" placeholder="you@example.com">
<div aria-hidden="true" style="position:absolute;left:-9999px">
<label>Leave this empty <input name="website" tabindex="-1" autocomplete="off"></label>
</div>
<button type="submit">{'Remind me' if reminder else 'Keep me posted'}</button>
</form>
<p role="status" aria-live="polite"></p>
<p class="hero-note">From Kerr &amp; Company, who make Docket SEO. We keep your address, the list name and the date,
nothing about your device. <a href="/legal/privacy/">Privacy policy</a>.</p>
</section>
<script>{SUBSCRIBE_JS}</script>
"""


def _email_privacy() -> str:
    state = ("The AI assistants page and the download page have an optional email box, shown only after a Download click."
             if EMAIL_BOX_ENABLED else
             "The planned email boxes on the AI assistants page and the download page are switched off. "
             "Neither page shows a box or sends an address.")
    sending = ("We send the emails through MailerLite, which receives the address and the list name and sends a "
               "confirmation first; nothing else is sent until you confirm. Every email has an unsubscribe link."
               if EMAIL_BOX_ENABLED else
               "We will switch the boxes on only when the email service can send a confirmation first. "
               "Until then they collect nothing.")
    # After the sale the legal text keeps only what the box does from
    # 3 December; the dated reminder half goes, like the sale lines on the price pages.
    if FOUNDING_OPEN:
        offers = (f"When enabled, through {FOUNDING_END_DAY_US} the box offers a confirmation email and one reminder the day\n"
                  f"before the sale ends, on the price-reminder list. From {FOUNDING_AFTER_DAY} it offers news\n"
                  "about new checks about once a month, on the separate news list. Asking for a reminder\n"
                  "does not sign you up for news.")
        removal = (f"The reminder list is deleted on\n{FOUNDING_AFTER_DAY}. To be removed sooner, use the unsubscribe link or "
                   '<a href="/contact/">ask</a>, and the row\nis deleted.')
    else:
        offers = "When enabled, the box offers news about new checks about once a month, on the news list."
        removal = 'To be removed, use the unsubscribe link or <a href="/contact/">ask</a>, and the row is deleted.'
    return f"""
<p>{state} {offers}</p>
<p>Nothing is sent unless you type an address and press the button. Then the address and the name of the list
go to <code>kerr-subscribe.kerrco.workers.dev</code>, a server we run. It keeps the address, the list name,
the site name and the date, and nothing about your device. {sending} {removal} News addresses are kept until you
unsubscribe.</p>
<p>Until {_EMAIL_CORRECTED.day} {_EMAIL_CORRECTED:%B %Y} this section said the home page had one email field;
by then no page had one.</p>
"""


def free_result_figure() -> str:
    r = _FREE_RUN
    d = _dt.date.fromisoformat(r["date"])
    when = f"{d.day} {d.strftime('%B %Y')}"
    alt = (f"Docket's free result for a real site: score {r['score']}, grade {r['grade']}, the most important "
           f"problem shown in full with its fix, and the total number of problems found.")
    caption = (f"The free result in Docket{recorded_with(r['engine'])} after a real audit of {r['target']} on {when}: "
               f"{r['pages']} pages crawled, score {r['score']} out of 100, the most important problem in full "
               f"with its fix, and how many problems were found in all. It is the free version "
               f"running against the audit engine, captured from that run, not a mockup.")
    return (f'<figure class="shot">\n  <img src="/assets/free-result.webp" width="{r["image"]["width"]}" '
            f'height="{r["image"]["height"]}" loading="lazy" decoding="async" alt="{_html.escape(alt)}">\n'
            f'  <figcaption>{_html.escape(caption)}</figcaption>\n</figure>')


#: Slugs in the order a buyer meets them, cheapest first. Built from the same
#: competitors.csv the comparison pages use, so a price correction there moves
#: this table too.
_COST_SLUGS = ("sitebulb", "screaming-frog", "ahrefs-site-audit",
               "semrush-site-audit")
#: From 2026-11-02 Docket is $59, less than one year of any tool in the cost table, and the paragraph under the table
#: says so: this stops the build if a price change makes that untrue. At $349 the same paragraph said "fifteen months
#: of Screaming Frog", typed, and would have gone on saying it at $59.
import render as _R  # noqa: E402
assert all(_R.LATER_PRICE < F.rival_annual_low(s) for s in _COST_SLUGS), "rewrite the paragraph under the cost table"
#: Whole months of Screaming Frog that Docket's one price is less than (2.5 months at $59 and $279 a year, so 3).
_SF_MONTHS = -(-_R.LATER_PRICE * 12 // F.rival_annual_low("screaming-frog"))


def _cost_rows() -> str:
    """The three-year table, with derived annual figures labelled as derived.

    ⚠️ TWO OF THESE FOUR ARE NOT ANNUAL PRICES. Ahrefs and Semrush publish a
    monthly price and discount annual billing ("Pay annually, save up to 17%",
    read 2026-09-09), and both rows carried monthly x12 (the DEARER of the two
    ways to buy a year) presented as the annual cost in the table that argues
    Docket is cheaper. Overstating a competitor here is the worst direction for
    the error to run, and `_annual`'s docstring already said to take the cheaper
    one. Sitebulb was corrected for exactly this on 2026-09-08 and the sweep
    stopped there.

    Labelled rather than recomputed: "up to 17%" is a ceiling, not a rate, so a
    figure derived from it would be the same defect wearing a discount.
    """
    rows = sorted(((F.rival_annual_low(s), s) for s in _COST_SLUGS))
    out = []
    for low, slug in rows:
        note = (' <span class="qual">billed monthly</span>'
                if F.annual_is_derived(slug) else "")
        out.append(
            f"<tr><td>{COMPETITORS[slug]['name']}</td>"
            f"<td>${low:,}/yr{note}</td><td>${F.three_year_cost(slug):,}{note}</td></tr>")
    return "".join(out)


def _derived_caveat() -> str:
    """Named under the table, because a two-word label is not an explanation."""
    derived = [COMPETITORS[s]["name"] for s in _COST_SLUGS if F.annual_is_derived(s)]
    if not derived:
        return ""
    names = " and ".join(derived) if len(derived) < 3 else ", ".join(derived)
    one = len(derived) == 1
    return (
        f'<p class="verified-note"><strong>Billed monthly.</strong> {names} '
        + ("quotes" if one else "quote")
        + " a monthly price and "
        + ("offers" if one else "offer")
        + " a discount for paying yearly, and the "
        + ("figure" if one else "figures")
        + f" above {'is' if one else 'are'} twelve monthly payments: what you pay without "
        f"committing to a year. Their annual "
        f"prices are lower. Where we have read one it is on that tool's "
        f'<a href="/vs/">comparison page</a> (Semrush publishes $117.33 a month billed '
        f"annually), and where we have not, we leave it out rather than work it out: a figure "
        f"derived from an advertised “save up to” is a guess wearing a discount, and a "
        f"competitor’s price is not ours to estimate.</p>"
    )


def _payment_note() -> str:
    """What actually happens when you press Download, in one paragraph.

    This used to be a hardcoded sentence: "{RELEASE} is free. The beta downloads
    without payment and keeps working; the $79 applies from v1.0." It was true
    while `BETA_FREE` was True, and it went false the moment the version passed
    v1.0 with the flag flipped. The page then told a reader that the price
    applies from v1.0 while offering v1.1.0 for nothing. One fact living in two
    places, and only the constant got updated.

    So it is derived. The wording still refuses to leave a price beside a button
    that charges nothing without saying so, because that is exactly the kind of
    thing this tool exists to flag, and a site that sells an honesty instrument
    cannot be the counterexample.
    """
    if BETA_FREE:
        return (f'<p><strong>{RELEASE} is free while it is in beta.</strong> It downloads '
                f'without payment and keeps working; {PRICE_COMPACT} applies from v1.0.</p>')
    # ⚠️ THIS SAID "still downloads and runs without a licence key ... there is
    # no activation step in this build and nothing stops you using it first".
    # Every clause of that went false in 1.1.59. It was written to be scrupulous
    # about NOT overclaiming, and became the overclaim it was guarding against:
    # a page telling buyers they need not pay yet, beside a button that charges.
    return (
        f'<p><strong>{RELEASE} runs free without a key.</strong> {FREE_LINE} '
        f'{_R.price_sentence()} The key arrives with your receipt, covers '
        f'{F.licence_covers()}, and pasted into the app it opens the audit you already '
        f'ran in full.</p>')


def download() -> Path:
    # Show Pro and its offer early. Keep the install steps in order for free users.
    body = f"""
<div id="buy">
<p>{_R.PRO_VALUE}</p>
{buy_block("download-steps", sample=True, big=True, sale_first=True)}
</div>
<p id="measured-answer">For SEO audit software without a monthly subscription, Check Engine is a desktop app you pay for once.
The free version runs the whole audit on your own site, with no account and no key.
Our <a href="/vs/screaming-frog-alternative/">recorded free audit</a> read {_FREE_RUN["pages"]} pages in {_FREE_RUN["seconds"]} seconds.</p>

<p>{DOWNLOAD_NAME_NOTE}</p>

<ol class="steps">
<li><strong>Download</strong> the app, free to try: {installer_link("download-steps", "Docket")}, {DMG_SIZE}.{(f' On an Intel Mac, {installer_link("download-steps-intel", "get the app", to=INTEL_DMG)}.') if INTEL else ''}{(f' On Windows, {installer_link("download-steps-windows", "the {system} installer", to=WIN_SETUP)}, {WIN_SETUP_SIZE}.') if WINDOWS else ''}</li>
<li><strong>Buy once</strong> when you are ready. The license key arrives with your receipt.
<p class="hero-note">{bundle_link("docket-download-bundle", "download-bundle", lead=f"Or all three of our apps, {NAME}, Crisp and Outlier,", sale_price=True)}.</p></li>
<li>{KEY_REPORT_INSTRUCTION}
<span class="qual">30-day refund, no conditions.</span></li>

</ol>
{email_box()}
<p>Step 1 needs no key: Docket runs the same full audit for free. {FREE_LINE}
Buy from inside the app and the audit you ran opens in full.
The free version also saves a <a href="/score-card/">score card</a> of any audit: one picture with the score and the problems
in each area, to send to a client or a colleague.</p>
<p><a href="/ai-assistants/">Also inside ChatGPT: check any page from a chat.</a></p>
{windows_waitlist("download")}

<p class="lede">{_R.price_sentence()} For {MACOS} or later on {MAC_HW}{' and for 64-bit Windows' if WINDOWS else ''}.
{DMG_SIZE}{(' for the Mac, ' + WIN_SETUP_SIZE + ' for Windows') if WINDOWS else ''}. No subscription, no crawl credits, no per-seat pricing. Audit as many sites as
you like, for as long as you like. There is no account to create. The app sends three anonymous counts,
once per copy and per event. Activating
your license checks the key with our payment provider once, and about once a day after that.
The crawl and the report stay on your {'computer' if WINDOWS else 'Mac'}. {CONNECTORS_WORD_CAP} optional checks, on by default,
reach outside it, among them Google PageSpeed, which is sent the addresses of your homepage and
top pages, and Google's autocomplete, which is sent your site's topic words;
<code>--offline</code> turns all {CONNECTORS_WORD} off.</p>

{_payment_note()}

<p>{installer_link("download-page", css="btn btn-lg")}</p>
{(f'<p class="intel-dl">Intel Mac? {installer_link("download-intel", to=INTEL_DMG)} ({INTEL_DMG_SIZE}).</p>') if INTEL else ''}
<p style="font-size:var(--t-md);color:var(--text-dim)">Apple Silicon · {MACOS}+ · {DMG_SIZE} ·
<a href="https://github.com/mattkerr09/docket-site/releases">all releases</a></p>
<p class="brew">Prefer the terminal? <code>brew install --cask mattkerr09/docket/docket-seo</code> installs the same app on a Mac
(<a href="https://github.com/mattkerr09/homebrew-docket">the Homebrew tap</a>).</p>
{(f'<p class="stores">On Windows, Docket is also in the <a href="{MS_STORE}" rel="noopener" data-ev="Download" data-ev-button="download-msstore">Microsoft Store</a>{STORE_NOTE}: free to download, with the licence bought in the app.</p>') if WINDOWS else ''}

<h2>What it will crawl</h2>

<p><strong>No page ceiling.</strong> The default is {F.crawl_default()} pages to a depth of
{F.crawl_depth()} clicks, and setting the page count to 0 removes the limit entirely.</p>

<p>That is worth stating precisely, because "unlimited" on its own is a promise no program
keeps. What still stops a crawl is the wall clock ({F.crawl_minutes()} minutes, or
{F.everything_hours()} hours when you choose “Everything”), the frontier running dry and, on a
genuinely enormous site, your machine's memory, because every page is held in one list. A crawl
that hits the clock stops and tells you it stopped, with everything it found so far, rather than
pretending it finished, and Finish now ends a long one early the same way.</p>

<p>If your site is larger than that, say so plainly to yourself and use
<a href="/vs/screaming-frog-alternative/">Screaming Frog</a>. It crawls without a ceiling and
that is a real reason to pick it. Docket is built to read a site closely rather than to survey
one at that scale. These numbers are generated from the shipped build, not typed here, so they
cannot drift from what the app does.</p>

<h2>What it costs over three years</h2>

<p>{PRICE_COMPACT}, against a subscription. The arithmetic, from the prices on
<a href="/vs/">the comparison pages</a>:</p>

<div class="wrap-tbl"><table class="cmp"><thead><tr>
<th>Tool</th><th>Cheapest tier</th><th>Three years</th></tr></thead><tbody>
<tr><td><strong>Docket</strong></td><td><strong>{PRICE_COMPACT}</strong></td>
<td><strong>{PRICE_COMPACT}</strong></td></tr>
{_cost_rows()}
</tbody></table></div>
{_derived_caveat()}
{price_note_html()}

<p>{PRICE_COMPACT} is less than {_SF_MONTHS} months of Screaming Frog and less than one year of any tool in
this table, and nothing after that. It is priced like a video game rather than like software for businesses,
because one person in Grand Rapids builds it, with no investors, no sales team and no app store cut. The tools
above are not overpriced for what they do; they are rented rather than owned.</p>

<h2>Checking what you downloaded</h2>

<p>The Mac app is signed with a Developer&nbsp;ID and notarized by Apple, so macOS verifies it
with Apple before it opens and you need do nothing. The Linux tarball has no equivalent. It is
a plain archive from a URL, so every release publishes
<a href="{SUMS}">SHA256SUMS</a> covering all of its artifacts:</p>

<pre><code>curl -LO {LINUX}
curl -LO {SUMS}
grep linux SHA256SUMS | shasum -a 256 -c -</code></pre>

<p>Be clear about what that proves and what it does not. It proves the file arrived intact and
is the one this release published. It does <strong>not</strong> prove authorship: the checksums
sit on the same release as the tarball, so anyone able to replace one could replace the other.
Apple's notarization of the Mac build is a genuinely stronger guarantee, and pretending the two
are equivalent would be exactly the kind of claim this tool exists to catch.</p>

<h2>Opening it</h2>
<p>Double-click it. Docket is signed with a Developer&nbsp;ID and notarized by Apple, so
macOS opens it without a security warning and without any of the right-click or Terminal
workarounds that unsigned software needs.</p>

<h2>What happens on first launch</h2>
<p>Docket opens and starts its local audit engine. If you have bought it, paste the license key
from your receipt email once. Either way the app shows a single field: type a domain,
press Run audit, and watch it crawl. There is no onboarding, no project setup and no plan
selection, because none of those are necessary for the thing you came to do.</p>
<p>Without a key the audit runs as the free version. {FREE_LINE} The key arrives with your
receipt, and <a href="#buy">the buy step is at the top of this page</a>.</p>
{free_result_figure()}
<p>The first launch takes a few seconds longer than later ones. It used to say "while the
engine unpacks itself". That was an explanation nobody had measured, and timing the engine out of
the shipped bundle put its startup at a fifth of a second with no unpacking step to be found.
The delay is real and the reason given for it was invented, so the reason is gone.</p>

<p>There is no security prompt to get past: the app is notarized, so macOS verifies it with
Apple and opens it.</p>

<h2>The command line</h2>
<p>The same engine ships as a CLI, {CLI_LABEL}, inside the app bundle. It is the whole product, not a
cut-down version, and it has ten subcommands.</p>

<h3><code>docket audit</code>: the full audit</h3>
<pre><code>docket audit example.com
docket audit example.com -o audit.pdf -n 500
docket audit example.com --render 10        # run each page's JavaScript first
docket audit example.com --offline          # skip the {CONNECTORS_WORD} optional checks
docket audit example.com -f json --no-pages | jq '.score.overall'</code></pre>
<p>It exits with status 2 when it finds a critical issue, so it can gate a deployment. Running
it in CI against a staging URL fails the build if someone ships a <code>noindex</code>, which
is a mistake that otherwise gets found weeks later by a traffic graph.</p>

<p>There is a full walkthrough for that on
<a href="/for/developers/">running Docket in a deploy pipeline</a>, where the binary lives
inside the bundle, a working GitHub Actions job, how long an audit actually takes, and what a
macOS runner costs you per pull request.</p>

<p><code>--fail-on</code> sets the bar. The default is <code>critical</code>, deliberately:
almost every real site has HIGH findings, and a gate that fails on ordinary work gets wrapped
in <code>|| true</code> within a month.</p>

<pre><code>docket audit https://staging.example.com --fail-on critical   # default
docket audit https://staging.example.com --fail-on high
docket audit https://staging.example.com --fail-on never      # report, never fail</code></pre>

<p>Three exit codes, and they are a contract. A pipeline depends on them not moving:</p>

<div class="wrap-tbl"><table class="cmp"><thead><tr>
<th>Code</th><th>Meaning</th></tr></thead><tbody>
<tr><td><code>0</code></td><td>The audit ran and found nothing at or above the threshold</td></tr>
<tr><td><code>1</code></td><td>Docket could not run: bad arguments or a crash. A defect in the
tool, not in your site</td></tr>
<tr><td><code>2</code></td><td>The audit ran and the result is bad</td></tr>
</tbody></table></div>

<p>A site that does not answer is <code>2</code>, not <code>1</code>: Docket ran fine, the site
was not there, and a staging URL that does not respond should stop a deploy. Keeping those
two apart matters more than it sounds. "Your site is broken" and "the tool is broken" need
opposite responses from whoever reads the log, and a gate that confuses them stops being
trusted.</p>

<p>That case took a real fix. Auditing a domain that does not resolve used to report three
critical issues: that robots.txt blocked Googlebot, that the site was not served over HTTPS,
and that no pages could be crawled. Only the last was true. There was no robots.txt and
nothing was served, because there was no site. A DNS blip in a pipeline would have failed the
build with two invented criticals and sent somebody hunting for a robots.txt problem that
never existed. When nothing at all can be read, Docket now reports that and stops.</p>

<h3><code>docket diff</code>: what this deploy broke</h3>
<pre><code>docket diff https://example.com https://staging.example.com
docket diff https://example.com https://staging.example.com --fail-on medium</code></pre>

<p>Audits both with identical settings and reports what the second one changed. This is the
better deploy gate, and the reason is arithmetic: every real site carries standing findings, so
a severity threshold tight enough to catch a regression fails every build, and one loose enough
to pass catches nothing. A deploy is only answerable for what it changed.</p>

<p>Regressions are new findings <em>and</em> ones that got worse, such as a check that was MEDIUM
before and is HIGH now did not appear or disappear, and it is exactly what you want to know.
Improvements never fail a build, however many there are. The default threshold is
<code>high</code> rather than <code>critical</code>, deliberately: a standing HIGH finding is
somebody's backlog, and a HIGH finding that arrived with this deploy is this deploy's fault.</p>

<p>If the two crawls reach very different numbers of pages, Docket refuses to compare them and
exits <code>1</code>, not <code>0</code>. A build that goes green because the comparison was
impossible is worse than one that fails, because the team believes the gate ran.</p>

<h3><code>docket logs</code>: what Googlebot actually fetched</h3>
<pre><code>docket logs access.log
docket logs access.log.gz --url https://example.com
docket logs access.log --verify           # confirm the bot really was Google</code></pre>

<p>A crawl tells you what a search engine <em>could</em> reach. A server log tells you what it
did reach, how often, and what it wasted requests on. Point Docket at a Common or Combined
format access log and it reports the response codes Google actually received, the paths it
fetched most, and how much of its budget went on redirects and errors. Add
<code>--url</code> and it crawls the site too, then shows the two ways the sets differ: pages
you link to that Google did not fetch in that period, and pages Google fetches that the crawl
never found: orphans, retired URLs still being retried, or sitemap-only pages.</p>

<p><strong>A user-agent is a header anybody can send</strong>, and scrapers claim to be
Googlebot constantly. Everything is reported as "claimed" until you pass <code>--verify</code>,
which does the reverse-DNS-then-forward-lookup check
<a href="https://developers.google.com/search/docs/crawling-indexing/verifying-googlebot">Google
documents</a>. It is off by default because it is a DNS round trip per distinct IP. Lines that
are not in a recognized format are counted and reported rather than skipped, because a parser
that quietly drops a third of a file produces confident numbers about the rest.</p>

<p><a href="/vs/screaming-frog-alternative/">Screaming Frog</a> sells a dedicated
<a href="https://www.screamingfrog.co.uk/log-file-analyser/">Log File Analyser</a> as a separate
product at $139 per year, free up to 1,000 log events. It is a much deeper tool than this:
a real interface, saved projects, and far more than a set difference against one crawl. What
Docket gives you is the comparison that answers "is Google spending its time on my important
pages", included in the one-time price rather than as a second subscription.</p>

<h3><code>docket attack</code>: where a competitor's authority does not protect them</h3>
<pre><code>docket attack yoursite.com theircompetitor.com
docket attack yoursite.com theirs.com --demand "emergency plumber"</code></pre>
<p>Audits both sites, compares their link-graph authority, and returns the openings ranked by
how winnable they are rather than how large they are. An older, better-linked competitor is
unbeatable on the pages it has held for years and beatable on the ones it never wrote.
That distinction is the only part of a competitive analysis that changes what you do on
Monday. Add <code>--demand</code> and it pulls what people actually search for from Google's
public autocomplete, then reports which of those questions neither site answers.</p>

<h3><code>docket backlinks</code>: authority without a subscription</h3>
<pre><code>docket backlinks yoursite.com competitor.com
docket backlinks yoursite.com --referring</code></pre>
<p>Domain authority from Common Crawl's public hyperlink graph, which ranks {F.graph_domains():,}
domains in its {F.graph_release_human()} release. A large site's rank comes back in seconds; a small one
takes longer, and if it is outside the part of the ranks Docket reads, Docket says so rather than
inventing a number. <code>--referring</code> streams the whole graph, several gigabytes, to list the
domains linking in; it takes minutes and writes nothing to disk.</p>

<h3><code>docket checks</code>, <code>serve</code>, <code>mcp</code>, <code>license</code> and <code>version</code></h3>
<p><code>checks</code> prints every check the engine runs, grouped by area, with its id and title.
<code>serve</code> runs the local API the desktop app talks to, on 127.0.0.1, which is also
how you would drive Docket from your own scripts. <code>mcp</code> speaks the Model Context
Protocol over stdio, so an AI assistant can run audits and read kept ones
(<a href="/for/developers/#mcp">the config to paste</a>). <code>license --key</code> activates this
copy and <code>license</code> on its own shows its state. <code>version</code> prints the version.</p>

<h2>Requirements and limits</h2>
<ul>
<li><strong>{MACOS} or later, {MAC_HW}</strong> for the desktop app{(', or <strong>64-bit Windows</strong> (the installer is signed by ' + WIN_PUBLISHER + ')') if WINDOWS else ''}. {NO_BUILDS}</li>
<li><strong>Linux x86_64 for the command line.</strong>
{'<a href="' + LINUX + '">Download the ' + LINUX_SIZE + ' tarball</a>. It needs' if LINUX else 'A tarball needing'}
<strong>glibc 2.30</strong> or newer. Check yours with <code>ldd --version</code>. That floor
is measured from the shipped binary rather than assumed from the machine that built it: the
launcher itself only needs 2.14, and the bundled Python runtime is what raises it to 2.30.
It is the same engine and the same checks, verified running in a clean container. Two things
it is not: there is no Linux desktop app, only the CLI, and <code>--render</code> does not work
there. The renderer is a WebKit helper that exists only on macOS, so on Linux Docket reports
that rendering was requested and did not happen rather than quietly skipping it.</li>
<li><strong>An internet connection to the site you are auditing</strong>, and to our payment
provider when the license is activated and re-checked.</li>
<li><strong>Crawls are bounded</strong> by page count, depth, wall-clock time and response
size. The defaults are deliberately polite; you can raise them.</li>
</ul>

<h2>What happens to your data</h2>
<p>The crawl and every check run on your machine, and the crawl names itself as Docket in its
user-agent. One check asks your homepage once as Googlebot and as each AI crawler that matters,
with Docket's name added to every request, to see whether your server turns them away;
<a href="/bot/">the bot page</a> lists them, and an offline audit sends none.</p>

<p>{CONNECTORS_WORD_CAP} optional checks do reach out, and it is worth being exact rather than reassuring:
Docket asks your own server what it tells AI crawlers, refreshes its crawler knowledge file from
{LEGACY_HOST + "/data/knowledge.json" if SITE_BRAND == "checkengine" else HOST}, checks whether the email addresses you publish can actually receive mail,
fetches Core Web Vitals from Google PageSpeed Insights, and asks Google's public autocomplete
for topic suggestions. <code>--offline</code>, or the offline
tick in the desktop app, turns all {CONNECTORS_WORD} off and the audit still completes. The report then
says which checks did not run rather than quietly scoring them.</p>

<p>Docket also asks {LEGACY_HOST + "/updater.json" if SITE_BRAND == "checkengine" else HOST} when it opens, and every thirty minutes while it stays open,
whether a newer version exists, and tells you if there is one. It sends nothing but the request
itself, it never installs anything without you saying yes, and <code>Check for Updates…</code>
in the Docket menu does the same thing on demand. It also makes a license check and sends three
anonymous app counts. The <a href="/legal/privacy/">privacy page</a> lists each request and how to
turn the counts off.</p>

<p>There is no account. The anonymous counts contain only an event name, the app version and the
kind of computer. Nothing about your site or audit results reaches us. This page made a stronger, absolute claim until
2026-08-10; it was not true while those four checks were on by default, and it has been
corrected rather than quietly dropped.</p>
<p>Audit history is stored in <code>~/.docket/</code> as plain JSON. Delete the folder and it
is gone.</p>
"""
    return render(
        cat="download", slug="",
        # The title names no price: the price (and a sale price) lives in the body, so a
        # price change never rewrites the title that search results show.
        title=("Download Docket SEO for Mac and Windows, free to try" if WINDOWS
               else f"Download Docket for Mac: {PRICE_COMPACT}"),
        # Two downloads have two sizes, so with Intel the description names neither.
        desc=((f"Docket SEO for {MACOS}+ on {MAC_HW} and 64-bit Windows. "
               "No account. Reports stay on your computer. CLI exits non-zero on critical issues.") if WINDOWS else
              (f"Docket for {MACOS}+ on {MAC_HW}. "
               + ("No account" if INTEL else f"{DMG_SIZE}, no account")
               + ". Reports stay on your computer. Includes the CLI, which exits non-zero on a critical "
               "issue so it can gate a deploy.")),
        h1="Download Docket SEO for Mac and Windows" if WINDOWS else "Download Docket for Mac",
        crumb='<a href="/">Docket</a> / Download',
        body=body,
        modified="2026-11-24",
        schema_type="WebPage",
    )


#: One line after the lede of /for/ for a "search engine monitoring" searcher (Search Console, 28 days to 21 Nov 2026: 13
#: impressions at 65), whose answer is /learn/site-monitoring/. A plain internal link; it states no figure.
MONITORING_POINTER = ('<p>Want your site checked on a schedule? '
                      '<a href="/learn/site-monitoring/">See how site monitoring works</a>.</p>')


def for_hub() -> Path:
    body = f"""
<p class="lede">The same {N_CHECKS} checks run on every site, but which findings matter most changes a
lot by who you are. These pages cover what to look at first.</p>

{MONITORING_POINTER}

<p>That is not a marketing framing. Docket scores every area on every site, and the same
finding genuinely carries different weight depending on how the business gets found.</p>

<h2>Why the same finding lands differently</h2>

<p>Missing <code>LocalBusiness</code> schema is close to fatal for a business that lives on
"near me" searches and completely irrelevant to a SaaS company selling to another country. A
slow product page costs an ecommerce site money on every session and costs a reference site
almost nothing. Neither of those is a judgment about how good the site is; they are facts
about which door customers come through.</p>

<p>The place this matters most is the middle of the list. Critical findings are critical for
everyone: a page nobody can index cannot help anybody. It is the twenty MEDIUM findings
underneath where knowing your own situation turns a report into a plan, and where a tool that
only knows how to sort by severity leaves you to guess.</p>

<p>Two things are worth reading whoever you are, because they now apply to every kind of
site: whether AI answer engines can
<a href="/learn/ai-search-visibility/">reach and cite you</a>, and which of your pages an AI
answer <a href="/learn/ai-substitution/">replaces outright</a>. Those were niche two years
ago.</p>

<h2><a href="/for/agencies/">For SEO agencies</a></h2>
<p>Unlimited client audits with no per-seat or per-crawl cost, and a client-ready PDF that does
not need rebuilding in a deck.</p>

<h2><a href="/for/freelancers/">For freelancers</a></h2>
<p>Run an audit before the first client call. Bring the pages, the findings and a repair you can agree on.</p>

<h2><a href="/for/developers/">For developers</a></h2>
<p>The CLI as a deploy gate: exit codes, a working GitHub Actions job, and what it costs to
run on a macOS runner.</p>

<h2><a href="/for/ecommerce/">For online shops</a></h2>
<p>We audited ten large retailers before writing this one, and the result contradicted the
pitch: none had broken product markup. What did show up, and where Screaming Frog is the
better tool for a catalog.</p>

<h2><a href="/for/local-businesses/">For local businesses</a></h2>
<p>Audit your business website and work through ten fixes for the pages customers use.</p>

<h2><a href="/for/local-business/">For businesses looking at the Google map pack</a></h2>
<p>Why you are not in the map pack: LocalBusiness schema, NAP consistency, and the geo
signals that decide "near me" results.</p>

<h2><a href="/for/saas/">For SaaS companies</a></h2>
<p>{len(F.category_citation_hosts('saas'))} of the {F.category_n('saas')} SaaS sites in the
Index block an answer engine, so the blocking scare is not the story. The story is a marketing
page that is empty until JavaScript runs, and a docs subdomain competing with it.</p>

<h2>One more coming</h2>
<p>An in-house marketing page will appear when it has something specific to say.
Near-duplicate pages are the real flag risk in a programmatic set, not thin ones, so a page
gets written when there is a measurement behind it rather than to fill a gap in a list.</p>

<p>That standard is why the ecommerce page took as long as it did: the honest version could
only be written after auditing real shops, and what came back disagreed with what the page was
going to say. The SaaS page went the same way. The pitch it was going to make is the one its
own data contradicts. If the last one never produces a finding worth publishing, it will not
be written, and this paragraph will say so rather than promising it indefinitely.</p>
"""
    return render(
        cat="for", slug="",
        title="Docket for agencies, local businesses and marketers",
        desc=("Which audit findings matter most depending on who you are: "
              "agencies, local businesses, and more."),
        h1="Docket for your situation",
        crumb='<a href="/">Docket</a> / For you',
        body=with_next_step(body, "hub-for"),
        schema_type="CollectionPage",
    )


# Recheck pages four and eighteen below and the page sixteen citation in learn.py together.
AGENCY_WALKTHROUGH_SAMPLE = "2026-12-16"


def agency_sample_run() -> dict:
    run = _json.loads((_R.DATA / "sample-run.json").read_text())
    date = run.get("report_date")
    pdf = run.get("branded_pdf")
    message = (f"the agency walkthrough describes the {AGENCY_WALKTHROUGH_SAMPLE} sample; "
               f"rewrite it for {date} and move the constant")
    if date != AGENCY_WALKTHROUGH_SAMPLE:
        raise SystemExit(message)
    if not isinstance(pdf, dict) or type(pdf.get("pages")) is not int or pdf["pages"] < 1:
        raise SystemExit(f"{message}. Missing branded PDF or page count.")
    assets = _R.SITE / "assets"
    if pdf.get("src") != f"/assets/agency-sample-{date}.pdf":
        raise SystemExit(f"{message}. Expected the branded PDF for {date} under site/assets/.")
    path = assets / Path(pdf["src"]).name
    if not path.is_file() or path.resolve().parent != assets.resolve():
        raise SystemExit(f"{message}. Branded PDF missing from site/assets/.")
    return run


def for_agencies() -> Path:
    # WHAT-WORKS pass for "white label seo audit tool" (CEO, 2026-11-05: about 1,600 searches a month, little
    # advertiser competition), made only once 1.3.147 shipped Report branding. This page already served agencies,
    # so it is improved rather than twinned. The picture is our own site's sample report with the branding set to
    # a placeholder (make_sample_report.py), and every figure comes from data/sample-run.json or COMPETITORS.
    from comparisons import _SEOPT_PLANS
    run = agency_sample_run()
    br = run["branded_image"]
    pdf = run["branded_pdf"]
    so = COMPETITORS["seoptimer"]
    so_plans = {n: p for n, p, *_ in _SEOPT_PLANS}
    year = run["recorded"][:4]
    body = """
<p class="lede">Docket is a white-label SEO audit tool you buy once. In the paid version its PDF
and HTML reports carry your agency's name and logo in place of Docket's and say &ldquo;Prepared
by&rdquo; you, and you can audit as many client sites as you like for __PRICE__, on __COVERS__.
The report below is a real one, of our own site: __PAGES__ pages audited in __SECONDS__ seconds,
__ISSUES__ findings including notices, shown here with a placeholder in place of your name and logo.</p>

<figure class="shot">
  <a href="__BR_PDF__">
    <img src="__BR_SRC__" width="__BR_W__" height="__BR_H__" decoding="async"
         alt="Open the full branded audit PDF. The cover shows YOUR LOGO and __BR_NAME__ above the results.">
  </a>
  <figcaption><a href="__BR_PDF__">Open the full branded sample (__BR_PAGES__-page PDF)</a>
  or <a href="#report-branding">set up your own name and logo</a>.</figcaption>
</figure>

<h2>What would you send the client?</h2>
<p>Start with the cover. We took the public audit of Kerr &amp; Company dated __BR_DATE__
and applied the sample logo and “Prepared by” credit to that copy. The name
below the logo is the business being audited. Look at the foot of the page to see
who prepared it. The public copy omits the addresses of links to other sites.</p>
<p>Now follow one item from the cover to the action plan. The cover says four pages
are blocked from indexing. On page four, under “Affected”, you can see three example
pages and a legal disclaimer. All four returned a successful response and carried
<code>noindex</code>. Ask the client which of those pages should appear in search.
Give the developer only the addresses the client wants indexed. Keep the others
with a note explaining why the instruction should stay.</p>
<p>End with the method on page eighteen. It explains what the audit sampled. For
instance, the scorecard says PageSpeed Insights did not run, so this score cannot
answer a question about real visitors’ Core Web Vitals. Before promising a follow-up
report, agree on the pages to recheck and any separate measurements the client needs.</p>

<h2>What it costs against a white-label subscription</h2>
<div class="wrap-tbl"><table class="cmp">
<thead><tr><th></th><th>Docket</th><th>SEOptimer Pro</th><th>SEOptimer Max</th></tr></thead>
<tbody>
<tr><td>Price</td><td class="yes">__PRICE__</td><td>$__SO_PRO__ a month</td><td>$__SO_MAX__ a month</td></tr>
<tr><td>The first year</td><td class="yes">__PRICE__</td><td>$__SO_PRO_YEAR__</td><td>$__SO_MAX_YEAR__</td></tr>
<tr><td>Your name and logo on the PDF</td><td class="yes">Yes</td><td class="yes">Yes</td><td class="yes">Yes</td></tr>
<tr><td>Lead generation tool</td><td class="no">No</td><td>Not named</td><td class="yes">Yes</td></tr>
<tr><td>Audits</td><td class="yes">Unmetered</td><td>A monthly crawl allowance</td><td>A monthly crawl allowance</td></tr>
</tbody></table></div>
<p>SEOptimer's prices and features are its own, read from its pricing page on __SO_READ__; our
<a href="/vs/seoptimer-alternative/">SEOptimer comparison</a> sets them out in full. If you sell
audits and want a lead generation tool, that is what the subscription buys.</p>
<p>The other tools that put your name on a report, and what each costs, are set side by side in
<a href="/best/white-label-seo-audit-tools/">white-label SEO audit tools for agencies</a>.</p>

<p>The cost that hurts an agency is usually not the license. It is the per-seat and
per-crawl metering that makes you think twice before auditing a prospect. Docket is a one-time
download that runs on your machine, so a pre-sales audit costs you nothing but the ten minutes
it takes.</p>

<h2>The pre-sales audit problem</h2>
<p>Cloud SEO platforms meter crawls. That is a reasonable way to price infrastructure, and it
has a predictable effect on behavior: you ration audits. You crawl a prospect's site once
rather than properly, you skip the re-crawl that would verify a fix, and you hesitate before
running a speculative audit on a lead that may not convert.</p>
<p>Running locally removes the calculation entirely. Audit every lead. Audit them again after
the pitch. Audit a competitor's site to show the client the gap.</p>

<h2>The report is the deliverable</h2>
<p>Docket's PDF is designed to be sent, not rebuilt. It opens with a score and a one-sentence
verdict a client can act on, then a scorecard by area, then the ranked plan, each item with
what it costs the client in plain language and the exact markup their developer needs.</p>
<p>There is also a scope page, and it is there on purpose. It states how many pages were
crawled, what was measured, and explicitly what was not: Core Web Vitals field values,
JavaScript-rendered content, anything inside a tag manager. A report that quietly implies full
coverage is the one that gets you a difficult question in month three.</p>

<h2>Monitoring turns an audit into a retainer</h2>
<p>Save a client site and Docket re-audits it on a schedule, then tells you what changed since
last time: issues that appeared, issues that were resolved, and the score movement per area.
Regressions surface first, because a site that was clean and broke is the thing you need to know about. A check that has been failing for six months is not news.</p>
<p>That changes the conversation from "here is another audit" to "your developer shipped a
noindex on the pricing page on Tuesday", which is a materially different meeting.</p>

<p><strong>Say what this does not do, because a retainer is a promise.</strong> The schedule is
a thread inside Docket, not a background daemon and not a cron job. It runs while the app is
open on a machine that is awake; quit Docket, or close the laptop, and the clock stops until
you open it again. It catches up on the next launch rather than silently skipping, but if you
need a crawl to land at 3am on a machine nobody is sitting at, a hosted crawler is the right
architecture and that is what the subscription buys. Docket suits an agency that opens it
during the working week, not one that needs unattended overnight runs.</p>

<h2>Competitor comparison for pitches</h2>
<p>Attach competitor URLs to a client site and Docket audits them on the same settings, then
shows where the client leads and trails area by area, plus the issues <em>every</em>
competitor has already fixed. That last list is the most persuasive artifact in the tool,
because it converts "you should do this" into "everyone you compete with already did".</p>

<h2>Handing the fix list to a developer</h2>
<p>The friction in agency SEO is rarely finding the problem. It is getting it fixed by someone
who does not report to you. A developer handed "improve your structured data" will deprioritise
it forever. A developer handed a complete, valid JSON-LD block with the client's own address
already in the right fields will paste it in the same afternoon.</p>
<p>That is why every finding carries the change rather than the category, and why the CSV
export exists: it drops straight into a Jira or Linear import without anyone retyping it.</p>

<h2 id="report-branding">Reports under your own name</h2>
<p>In the paid version, open Reports and then Report branding, and add your agency's name and logo.
From then on the PDF and HTML reports carry your logo and name in place of Docket's, say
&ldquo;Prepared by&rdquo; you, and refer to &ldquo;this audit&rdquo; rather than to Docket. The CSV
and JSON exports carry no branding at all. From the command line, <code>--brand-name</code> and
<code>--brand-logo</code> do the same for one report. One thing stays: when a finding quotes
Docket's user agent, <code>Docket-SEO-Audit</code>, it says so, because that is the name in your
client's server logs.</p>

<h2>What to tell clients it cannot do</h2>
<p>Say it early rather than being asked. Docket has no per-page backlink or anchor-text data
and no search volumes. You will still need an index tool for keyword research. Reports use one layout and
have no custom report domain; if you need either, <a href="/best/white-label-seo-audit-tools/">the white-label tools page</a>
sets out which tools name them. Rendering runs
automatically on a small sample of each crawl rather than on every page, and the sample is
drawn from the shallowest pages once utility pages such as cart, checkout and login are set
aside, so a very large single-page application still wants a dedicated rendering crawl.</p>
<p>Being straight about the boundary is also, in practice, a good sales posture. A tool that
claims everything invites the client to test the claim.</p>

<h2>What exists today, and what does not yet</h2>
<p>Today Docket audits one site at a time: you type or paste an address and run it. In the paid version your
name and logo go on the client PDF, under Reports and then Report branding. That is everything it does for an
agency right now.</p>

<h2>Agency batch edition: tell me when it&rsquo;s ready</h2>
<p>I am thinking about an edition for agencies that would read a spreadsheet of prospect sites, audit each one on your
own computer, make a one-page findings sheet per business with their logo and the top three fixes in plain words,
and draft a short note about each that you edit and send yourself. Docket would never send email for you. It is not
built, it has no price, and nothing on this page promises it will be. If it would help your agency, leave your address
and I will write once if I build it.</p>
__AGENCY_FORM__

<div class="buy-block compact"><p class="price-line">__AGENCY_PRICE__</p>
<div class="hero-cta">__AGENCY_DOWNLOADS__
<a class="btn buy-btn" href="/buy/?src=for-agencies" data-ev="Buy" data-ev-price="__AGENCY_EVENT_PRICE__" data-ev-button="for-agencies">Buy Docket</a>
</div>__AGENCY_DOWNLOAD_NOTES__</div>

<p>See <a href="/pricing/">pricing and license details</a> or follow the
<a href="/audit-any-website/">steps to audit a website</a>. You can also
<a href="/for/local-businesses/">check your own business site</a> or
<a href="/for/freelancers/">prepare an audit for a first client call</a>.</p>
"""
    intel = (f'<span class="dl-mac">{installer_link("for-agencies-try-free-intel", to=INTEL_DMG)} &middot; </span>'
             if INTEL else '')
    sample = (f' &middot; <a href="{_R.SAMPLE_REPORT}" data-ev="Sample report" '
              'data-ev-button="for-agencies">See a sample report</a>' if _R.HAS_SAMPLE else '')
    for key, value in {
        "__AGENCY_PRICE__": _R.price_sentence(), "__AGENCY_EVENT_PRICE__": str(_R.PRICE_TODAY),
        "__AGENCY_DOWNLOADS__": _R.download_buttons("for-agencies-try-free", "for-agencies-try-free-win"),
        "__AGENCY_DOWNLOAD_NOTES__": f'<p class="hero-note">{intel}{_R.REFUND_DAYS}-day refund{sample}.</p>',
        "__AGENCY_FORM__": _R.interest_form(
            _R.AGENCY_WAIT_SOURCE, "agency",
            "Tell me if an agency batch edition gets built. I will write once, the day it is ready, and nothing else.",
            "Tell me when it&rsquo;s ready",
            "Done. I will write once, the day it is ready, and send nothing else."),
        "__PRICE__": PRICE_COMPACT, "__COVERS__": F.licence_covers(), "__PAGES__": str(run["pages"]),
        "__SECONDS__": str(run["seconds"]), "__ISSUES__": str(run["issues"]), "__BR_SRC__": br["src"],
        "__BR_PDF__": pdf["src"], "__BR_PAGES__": str(pdf["pages"]),
        "__BR_DATE__": _human_date(run["report_date"]), "__BR_W__": str(br["width"]), "__BR_H__": str(br["height"]), "__BR_NAME__": _html.escape(br["name"]),
        "__SO_PRO__": str(so_plans["Pro"]), "__SO_MAX__": str(so_plans["Max"]),
        "__SO_PRO_YEAR__": f"{so_plans['Pro'] * 12:,}", "__SO_MAX_YEAR__": f"{so_plans['Max'] * 12:,}",
        "__SO_READ__": _human_date(so["price_checked"]),
    }.items():
        assert key in body, key
        body = body.replace(key, value)
    return render(
        cat="for", slug="agencies",
        title=f"White-label SEO audit tool for agencies ({year})",
        modified="2026-11-05",  # report branding (1.3.147), and the white-label pass above
        desc=(f"{_R.price_sentence()} White-label SEO audits for agencies. Put your name and logo on PDF and HTML reports. "
              "Audit as many client sites as you like."),
        h1="A white-label SEO audit tool for agencies",
        crumb='<a href="/">Docket</a> / <a href="/for/">For you</a> / Agencies',
        body=body,
        faq=[
            ("Can I use Docket for client work?",
             "Yes. " + (founding_price_sentence() if FOUNDING_OPEN else f"Docket is {PRICE_COMPACT}.")
             + " There is no per-crawl charge; one license covers " + F.licence_covers() + ". You can audit as many client and "
             "prospect sites as you like and charge for the work."),
            ("Can I white-label the report?",
             "Yes, in the paid version. Add your agency's name and logo under Reports, then Report "
             "branding, and the PDF and HTML reports carry them in place of Docket's. The CSV and "
             "JSON exports carry no branding and can be "
             "dropped into your own template."),
        ],
    )


def for_developers() -> Path:
    """The deploy gate, for the people who own the pipeline.

    Every figure here is measured or quoted, and what runs where leads rather
    than hides at the bottom. Until 2026-11-05 this page told Ubuntu users the
    action would not work and sent them to another tool; Docket's Linux build
    had shipped by then, and mattkerr09/docket-audit-action installs it.
    """
    body = f"""
<p class="lede">Docket's CLI, {CLI_LABEL}, exits <code>2</code> when it finds a critical issue, so
<code>docket audit https://staging.example.com</code> is a complete deploy gate in one line and
nothing else has to be installed. Auditing {F.ci_page_cap()} pages took a median of
<strong>{F.ci_median_seconds()} seconds</strong> across {F.ci_sites()} real sites
({F.ci_fastest_seconds()}s to {F.ci_slowest_seconds()}s, measured {F.ci_measured()}), which is
short enough to sit on every pull request without anyone noticing the build got slower.</p>

<h2>Linux and macOS runners</h2>

<p>The command line ships as a Linux build (x86_64) as well as inside the Mac app, so it runs on
GitHub Actions' <code>ubuntu-latest</code> and <code>macos-latest</code>. The simplest way in is
the action, <a href="https://github.com/mattkerr09/docket-audit-action"><code>mattkerr09/docket-audit-action</code></a>:
it downloads the build the runner needs, checks it against the release's checksums, runs the
audit and fails the job at the severity you set. There is no Linux ARM or Windows build of the
command line yet.</p>

<p>On a hosted runner it runs Docket's free version, which needs no key: the score, every
problem by name, the most important problem in full, and the exit code. That is enough to
gate a deploy. The full findings and the SARIF and JUnit files below need a license key, and a
license activates on {F.licence_covers()}. A fresh hosted runner is a new computer each time, so
use the key on a self-hosted runner, which keeps its one activation.</p>

<h2>Where the binary actually is</h2>

<p>The CLI ships inside the app bundle, and until now this site told you it existed without
telling you where. It is here:</p>

<pre><code>/Applications/Check Engine SEO.app/Contents/Resources/docket/docket</code></pre>

<p>A copy updated from an earlier version is still named <code>Docket.app</code>, so there it is <code>/Applications/Docket.app/Contents/Resources/docket/docket</code>.</p>

<p>Put that directory on your <code>PATH</code> rather than symlinking the binary somewhere
else. The WebKit rendering helper lives beside it as a sibling, and keeping the directory
intact is what lets <code>--render</code> find it.</p>

<h2>A workflow that works</h2>

<pre><code>name: SEO gate
on: [pull_request]

jobs:
  seo:
    runs-on: ubuntu-latest
    steps:
      - uses: mattkerr09/docket-audit-action@v1
        with:
          url: https://staging.example.com
          fail-on: critical</code></pre>

<p>No runtime to install, no <code>pip install</code>, no lockfile to resolve. On macOS the
download is the {DMG_SIZE} app, notarized by Apple, so nothing has to be talked past Gatekeeper. Process
overhead was {F.ci_overhead_seconds()}s of the wall-clock in every run measured; effectively all
of the time is the crawl itself, at about {F.ci_seconds_per_page()} seconds per page.</p>

<h2>The exit codes are a contract</h2>

<p>A pipeline depends on these not moving, so they are part of the public interface more than
anything printed is:</p>

<div class="wrap-tbl"><table class="cmp">
<thead><tr><th>Code</th><th>Meaning</th></tr></thead>
<tbody>
<tr><td><code>0</code></td><td>The audit ran and found nothing at or above the threshold</td></tr>
<tr><td><code>1</code></td><td>Docket could not run. A defect in the tool, not in your site</td></tr>
<tr><td><code>2</code></td><td>The audit ran and the result is bad</td></tr>
</tbody>
</table></div>

<p><code>1</code> and <code>2</code> are deliberately distinct, because "your site is broken" and
"the tool is broken" demand opposite responses from whoever reads the log at six on a Friday,
and a gate that conflates them gets wrapped in <code>|| true</code> within a month.</p>

<p>A staging URL that does not answer is <code>2</code>, not <code>1</code>: Docket ran
correctly, the site was not there, and that should stop a deploy. This distinction has teeth: pointing Docket at a hostname that does not resolve used to report three critical issues, of
which two were invented. A DNS blip would have failed a build with a confident story about a
robots.txt file that did not exist. If you are wiring <em>any</em> audit tool into CI, run it
once against a hostname that does not resolve and read what it says. You will learn more in
that run than in ten against a healthy site.</p>

<h2>Gate on what this deploy broke, not on what was already broken</h2>

<p><code>--fail-on</code> defaults to <code>critical</code>, deliberately: almost every real site
carries HIGH findings, and a default that fails on ordinary work gets disabled. But an absolute
threshold is the wrong question for a pipeline, and the reason is arithmetic. Every real site
has standing findings, so a bar tight enough to catch a regression fails every build, and one
loose enough to pass catches nothing. The deploy is only answerable for what it changed.</p>

<pre><code>docket diff https://example.com https://staging.example.com --fail-on medium</code></pre>

<p>That audits both on identical settings and fails only on findings that are new or
<em>worse</em> than production. A check that was MEDIUM before and is HIGH now never appeared or disappeared. It got worse, which is exactly what the gate is for, and a naive new-versus-old set
comparison misses it entirely. Improvements never fail a build, however many there are.</p>

<p>If the two crawls reach very different numbers of pages, Docket refuses to compare them and
exits <code>1</code> rather than <code>0</code>. A build that goes green because the comparison
was impossible is worse than one that fails, because the team believes the gate ran.</p>

<h2>Findings on the Security tab instead of in the log</h2>

<p>An exit code tells a build to stop and nothing else, so whoever sees red opens the log and
reads text. With a license key in <code>DOCKET_LICENCE_KEY</code>, <code>-f sarif</code> writes SARIF 2.1.0, the format GitHub, GitLab and Azure all
ingest, and the findings become listed alerts with their severity, their description and the
fix attached:</p>

<pre><code>      - name: Audit staging
        run: docket audit https://staging.example.com -n 100 -f sarif &gt; docket.sarif

      - uses: github/codeql-action/upload-sarif@v3
        with:
          sarif_file: docket.sarif</code></pre>

<p><strong>Be clear about what that gets you.</strong> SARIF was designed for static analysis,
where a result points at a file and a line. Docket's findings are about URLs, and there is no
general way to know which source file produced a given URL: a template, a CMS record and a
static file all look identical from outside. So the alerts land on the Security tab, correctly
titled and linked to the affected pages, and they do <em>not</em> annotate the lines of a pull
request the way a linter's SARIF does. If inline diff annotations are what you are after, this
will disappoint you.</p>

<p>Two details worth knowing. CRITICAL and HIGH both map to SARIF's <code>error</code>, because
SARIF has no rank above it. Each finding keeps its real severity in <code>properties</code>.
And a finding's location is always a page of your own site: a few checks list a third-party URL
as where you go to fix something, and pointing an alert at Google's settings page would be
nonsense, so those travel as the rule's <code>helpUri</code> instead.</p>

<h2>Findings in the test-report panel</h2>

<p>With a key, <code>-f junit</code> writes JUnit XML, which is the report widget every CI system already has: GitLab, Jenkins, Azure, Buildkite, CircleCI. The shape is one testcase per check, so the
panel reads like a test run ( {N_CHECKS} tests, four failed) rather than handing
you a wall of text.</p>

<p>Two decisions in that shape matter more than the format. A check that ran and found nothing
is a <strong>pass</strong>; a check that could not run is <strong>skipped</strong>, never
passed. And if the crawl reached no pages at all, every check is skipped and none is green. A passing test report gets read as a guarantee, and an audit that read nothing has not earned
one. Failures use the same threshold as the exit code, so a build cannot go green while showing
red tests.</p>

<h2>The older action, for SARIF and JUnit on macOS</h2>

<p><code>mattkerr09/docket-audit-action</code> is the one to use. This site's own repository also
carries an action, for an Apple silicon macOS runner with a license key, that writes the SARIF or
JUnit file for you:</p>

<pre><code>      - uses: mattkerr09/docket-site@{RELEASE}
        env:
          DOCKET_LICENCE_KEY: ${{{{ secrets.DOCKET_LICENCE_KEY }}}}
        with:
          url: https://staging.example.com
          fail-on: critical
          format: junit          # or sarif, or text</code></pre>

<p>It checks the runner first and stops with a sentence you can act on if it is not Apple
silicon macOS. Full inputs and exit codes are in
<a href="https://github.com/mattkerr09/docket-site/blob/main/ACTION.md">ACTION.md</a>.</p>

<h2>What it costs to run</h2>

<p>On <code>ubuntu-latest</code> a run is billed at GitHub's Linux rate. GitHub
<a href="https://docs.github.com/en/billing/reference/actions-minute-multipliers">publishes</a>
{F.gh_linux_per_min()} per minute for Linux against {F.gh_macos_per_min()} for a standard macOS
runner (about {F.gh_macos_multiple()} times), and billed minutes round up. On macOS the measured
audit is well under a minute, so a run bills as one: roughly
<strong>{F.gh_gate_cost_cents()} cents per gate</strong>, or {F.gh_monthly_cost(200)} for two
hundred pull requests in a month.</p>

<p>Worth saying plainly: that is a recurring cost on a tool sold as a one-time
{PRICE_COMPACT}, and it is GitHub's, not ours. If it bothers you, gate on merges to main rather
than every push, or run the job on a computer you already own. There is no per-seat price, but a license
covers {F.licence_covers()}, and a runner that activates the key uses one of them: keep one self-hosted
runner, or deactivate the key when a runner is retired.</p>

<h2>Three things not to do</h2>

<p><strong>Do not gate on the score.</strong> It is a weighted composite and it moves when the
weighting changes. Gate on severities, which are defined per check and do not drift.</p>

<p><strong>Do not run it against production on every push.</strong> Point it at staging. Docket
backs off on 429 and 503 rather than hammering, but a crawl on every commit is still traffic
your own analytics has to explain, and if you are not sure your tracking is on every page in the
first place, that is <a href="/learn/marketing-tag-audit/">its own audit</a>.</p>

<p><strong>Do not assume the headers survived the deploy.</strong> Response headers are set by the
host, the CDN or the framework, and a platform change quietly rewrites them. Docket reads what was
actually served: <a href="/how-to/fix-missing-security-headers/">which headers matter to a crawler</a>
and which are for your users.</p>

<p><strong>Do not turn on <code>--render</code> and leave it.</strong> Rendering runs each page
through WebKit and it is much slower than the numbers above, which were measured without it.
Turn it on for the pages that need it, or on a nightly job rather than a per-PR one.</p>

<h2 id="mcp">Ask an AI assistant to run it</h2>

<p>Docket also speaks the Model Context Protocol, the standard AI assistants use to reach tools on
your own machine. It is served over stdio, so there is no server to run and no port to open: the
client starts Docket itself. In Claude Desktop, add this to
<code>~/Library/Application&nbsp;Support/Claude/claude_desktop_config.json</code> and restart it:</p>

<pre><code>{{
  "mcpServers": {{
    "docket": {{
      "command": "/Applications/Check Engine SEO.app/Contents/Resources/docket/docket",
      "args": ["mcp"]
    }}
  }}
}}</code></pre>

<p>On a copy updated from an earlier version the command is <code>/Applications/Docket.app/Contents/Resources/docket/docket</code>.</p>

<p>Any MCP client takes the same command and argument. There are five tools.
<code>audit_site</code> takes a <code>url</code> and optionally <code>max_pages</code>,
<code>max_seconds</code> and <code>offline</code>, crawls the site on your computer and returns the result as
JSON. Three read the audits Docket has kept, without crawling again: <code>get_last_report</code>
returns the most recent one, <code>explain_finding</code> returns one problem in full with its fix,
and <code>compare_audits</code> says what changed between two audits of the same site.
<code>list_checks</code> takes no arguments and lists the {N_CHECKS} checks without crawling anything.</p>

<p>What the assistant gets depends on the copy. An unactivated copy returns the free version: the
score, every problem by name, worst first, and the most important problem in full with
its fix. With a license the same call returns every finding and the ranked plan. There is no API key
and no per-call charge, because the audit runs in the app you installed.</p>

<p class="note"><strong>Checked on {MCP_CHECKED_HUMAN}</strong> against a notarized copy of the current download, by
speaking the protocol to it directly: the handshake names <code>docket</code> and the app's own version,
<code>tools/list</code> returns exactly these five tools, and an <code>audit_site</code> call on an
unactivated copy returned the score, the counts for all {N_LANES} areas and the top problem in full.
We did not run it inside any particular assistant, so if your client reads the config differently,
tell us. The <a href="/how-to/audit-your-site-from-an-ai-assistant/">full walkthrough</a> has the
rest, including what the tools do not do.</p>

<h2>Where this is thin</h2>

<p>SARIF gets findings onto the Security tab but not onto the pull request diff, for the reason above. That one is structural rather than unfinished. `docket diff` is not wired into
the action yet, so gating on what a deploy broke means running it as a plain step. Nothing
is cached between runs, so every job re-downloads {DMG_SIZE}. And the timings above are one
machine on home broadband on a single day, across {F.ci_sites()} sites. One of them swung
fifteen seconds between two consecutive runs. Treat them as an order of magnitude, not a
benchmark, and measure your own.</p>

<p><a class="btn" href="/download/">Download Docket</a></p>
"""
    return render(
        cat="for", slug="developers",
        title="SEO checks in your pipeline: a CLI gate and an MCP server",
        modified="2026-11-24",  # Linux runners via mattkerr09/docket-audit-action
        desc=(f"Docket's CLI exits 2 on a critical finding, so it gates a deploy. "
              f"{F.ci_page_cap()} pages in a median {F.ci_median_seconds()}s across "
              f"{F.ci_sites()} sites. It also serves MCP to AI assistants."),
        h1="SEO checks in your deploy pipeline",
        crumb='<a href="/">Docket</a> / <a href="/for/">For you</a> / Developers',
        body=body,
        published="2026-08-07",
        faq=[
            ("Can I run an SEO audit in CI?",
             "Yes, and it is the strongest use of one, because it catches a noindex before it "
             "ships rather than weeks later on a traffic graph. Docket's CLI exits 0 when "
             "clean, 2 when it finds something at or above your threshold, and 1 only when "
             "the tool itself could not run."),
            ("Does Docket run on GitHub Actions?",
             "Yes, on ubuntu-latest and macos-latest. mattkerr09/docket-audit-action installs the right "
             "build for the runner, runs the free version, which needs no key, and fails the job at the "
             "severity you set. There is no Linux ARM or Windows build of the command line yet."),
            ("How long does a Docket audit take in a pipeline?",
             f"A median of {F.ci_median_seconds()} seconds for {F.ci_page_cap()} pages across "
             f"{F.ci_sites()} real sites measured on {F.ci_measured()}, or roughly "
             f"{F.ci_seconds_per_page()} seconds per page. Process startup was "
             f"{F.ci_overhead_seconds()}s, so almost all of it is the crawl. Rendering with "
             f"--render is considerably slower and was not included."),
            ("Can Docket output SARIF for GitHub code scanning?",
             "Yes. docket audit -f sarif writes SARIF 2.1.0, which you can hand to "
             "github/codeql-action/upload-sarif. The findings appear as alerts on the "
             "Security tab with their severity and fix. They do not annotate the pull "
             "request diff: SARIF locations are files and lines, and an SEO finding is "
             "about a URL, which cannot generally be mapped back to a source file."),
            ("Does Docket have a GitHub Action?",
             "Yes. Reference mattkerr09/docket-site in a `uses:` step. It installs Docket, "
             "runs the audit and exits with the same codes as the CLI, and it checks the "
             "runner first so a Linux job fails with a sentence you can act on rather than a "
             "confusing disk-image error. It is not on the GitHub Marketplace; reference it "
             "by repository."),
            ("Can Docket write JUnit output for my CI test panel?",
             "Yes, with -f junit. One testcase per check, so the panel reads as a test run. A "
             "check that ran and found nothing passes; one that could not run is skipped, "
             "never passed; and if the crawl reached no pages, every check is skipped and "
             "none is green. A passing test report is read as a guarantee."),
            ("Should the build fail on the SEO score?",
             "No. The score is a weighted composite and moves when the weighting changes. "
             "Gate on severities with --fail-on, or better, use docket diff to fail only on "
             "findings this deploy introduced or made worse. Every real site carries standing "
             "findings, so an absolute threshold either fails every build or none of them."),
        ],
    )


def for_ecommerce() -> Path:
    """The audience page the /for/ hub had been promising.

    Written after measuring, not before, and the measurement contradicted the
    obvious pitch: large shops are mostly clean. The page leads with that.
    """
    body = f"""
<p class="lede">We audited {F.ecom_shops()} large online shops expecting to find broken product
markup, and did not find it: <strong>zero</strong> had missing or invalid Product schema and
zero had thin product pages, at a median score of {F.ecom_median_score()}. The problems that
did show up are narrower and more dangerous than the ones an SEO pitch usually promises, and
one of them can remove every rich result you have.</p>

<h2>What we actually found</h2>

<p>{F.ecom_shops()} of {F.ecom_attempted()} shops crawled cleanly on {F.ecom_measured()},
{F.ecom_page_cap()} pages each, mostly product pages. {F.ecom_unreachable()} refused the
crawler or timed out and are excluded from every count below. A site that could not be read
cannot fail a check, and counting it as a pass would flatter these numbers.</p>

<div class="wrap-tbl"><table class="cmp"><thead><tr>
<th>Checked</th><th>Shops affected</th></tr></thead><tbody>
<tr><td>Missing, invalid or incomplete Product schema</td>
<td><strong>{F.ecom_schema_problems()} of {F.ecom_shops()}</strong></td></tr>
<tr><td>Product pages with almost no content</td>
<td><strong>{F.ecom_thin()} of {F.ecom_shops()}</strong></td></tr>
<tr><td>Indexing problems (noindex, canonical conflicts)</td>
<td><strong>{F.ecom_indexing()} of {F.ecom_shops()}</strong></td></tr>
<tr><td>Star ratings Docket could not confirm were visible</td>
<td><strong>{F.ecom_rating_unconfirmed()} of {F.ecom_shops()}</strong></td></tr>
</tbody></table></div>

<p>Scores ran from {F.ecom_worst_score()} to {F.ecom_best_score()}. These are well-resourced
retailers with teams, so this is the easy case rather than a random sample of the web, but it is worth saying plainly that the standard pitch, that your product markup is quietly broken,
did not survive contact with ten real shops.</p>

<p>One thing we did not count in this sample, and which costs a shop more than a schema warning
usually does: a product shared into a chat or a feed with no Open Graph tags arrives as a bare link
with no image. It is not in the table above because we did not measure it here.
<a href="/how-to/fix-missing-open-graph-tags/">Why a shared link shows no image</a> covers what to
check.</p>

<h2>The one that carries real risk</h2>

<p>{F.ecom_rating_unconfirmed()} shops carry <code>AggregateRating</code> markup on pages where
Docket could not confirm, from the HTML alone, that a rating is actually shown to a visitor.
That is not an accusation. It is the check declining to make one. Google's
<a href="https://developers.google.com/search/docs/appearance/structured-data/review-snippet">review
snippet guidance</a> requires the rating to be visible on the page carrying the markup, and the
consequence of getting it wrong is a manual action that removes every rich result across the
whole site, not just the offending page.</p>

<p>Star widgets are very often drawn in JavaScript, so the served HTML has markup and no
visible rating while the rendered page is perfectly compliant. Docket used to call that a
violation and was wrong about a real shop; it now demands rendered evidence before it accuses,
and says "unconfirmed" otherwise. Run <code>--render</code> and the question is settled either
way.</p>

<h2>Where a competitor is better for this</h2>

<p>If what you need is to pull the price, the availability and the SKU off every product page
and diff them against your feed, <a href="/vs/screaming-frog-alternative/">Screaming Frog</a>
does that properly with custom extraction and Docket does not do it at all. We
<a href="/learn/audit-tool-accuracy/">decided against building it</a> rather than shipping a
worse version of a mature feature, and for inventory-scale auditing that decision means
Screaming Frog is the right tool. Its crawl has no page ceiling either, which matters when a
catalog runs to six figures.</p>

<p>For keyword and competitor product research, Ahrefs and Semrush own search-volume indexes
that Docket has no equivalent of and is not trying to build.</p>

<h2>What Docket is for, on a shop</h2>

<p>The four areas a crawler does not cover, which on an ecommerce site are: whether an AI
answer <a href="/learn/ai-substitution/">replaces the page</a> a customer would have visited;
whether your <a href="/learn/brand-consistency/">brand is consistent</a> across a catalog
built by several teams over several years; whether the checkout path's copy actually converts;
and whether your <a href="/learn/dead-contact-address/">contact address can receive mail</a>,
which for a shop taking returns is not a small thing.</p>

<p>Plus the deploy gate. A catalog site ships constantly, and
<a href="/for/developers/">a noindex reaching production</a> is the mistake that costs the most
and is noticed the latest.</p>

<p><a class="btn" href="/download/">Download Docket</a></p>
"""
    return render(
        cat="for", slug="ecommerce",
        title=(
            (f"Docket for ecommerce: what {F.ecom_shops()} real shops got wrong")
            if SITE_BRAND == "checkengine"
            else ("Docket for ecommerce: what 10 real shops actually got wrong")
        ),
        desc=(f"We audited {F.ecom_shops()} large online shops. Zero had broken Product "
              f"schema and zero had thin product pages. What did show up, and where "
              f"Screaming Frog is the better tool."),
        h1="Docket for online shops",
        crumb='<a href="/">Docket</a> / <a href="/for/">For you</a> / Ecommerce',
        body=body,
        published="2026-08-07",
        faq=[
            ("Do online shops usually have broken product schema?",
             f"Not in our sample. We audited {F.ecom_shops()} large retailers and none had "
             f"missing, invalid or incomplete Product schema, and none had thin product "
             f"pages. These are well-resourced companies rather than a random sample, but "
             f"the common claim that your product markup is quietly broken did not survive "
             f"contact with them."),
            ("What happens if my star ratings are not visible?",
             "Google requires the rating to be visible on the page carrying the "
             "AggregateRating markup, and a manual action for breaking that removes rich "
             "results across the entire site rather than just the page at fault. The common "
             "false alarm is a star widget drawn in JavaScript: the served HTML has no "
             "visible rating and the rendered page is fine. Check the rendered page before "
             "believing any tool that accuses you of this."),
            ("Can Docket extract prices from every product page?",
             "No. Screaming Frog does that with custom extraction and it is the right tool "
             "for auditing a catalog against a feed. Docket deliberately does not compete "
             "there. It also has a page ceiling per crawl, which matters for a large "
             "catalog."),
        ],
    )


def for_local() -> Path:
    body = """
<p class="lede">If you serve customers in a place, the map pack is your organic search. It is
decided by a small set of signals that are mostly under your control, and the most common
reason a business is missing from it is a schema mistake nobody has ever looked at.</p>

<p>Want to fix the pages on your own site? Start with the
<a href="/for/local-businesses/">business website audit guide</a>.</p>

<h2>The four things that decide local visibility</h2>

<h3>1. Your business type in schema</h3>
<p>The single most common error we see is a business that publishes a complete, correct address
in structured data while declaring itself a generic <code>Organization</code>. Local pack
results, map placement and the open/closed label are driven by <code>LocalBusiness</code> and
its subtypes: <code>Plumber</code>, <code>Dentist</code>, <code>Restaurant</code>,
<code>Attorney</code>. A plain <code>Organization</code> does not qualify for any of them.</p>
<p>It is a one-word fix and we have found it on national franchises.</p>

<h3>2. NAP consistency</h3>
<p>Name, address and phone have to be byte-identical everywhere they appear: on your site and
on your Google Business Profile. "St" on one and "Street" on the other, or two variations of
the same phone number, weakens the match between your website and your listing. Google is
trying to decide whether these two things describe one business, and every inconsistency makes
that harder.</p>

<h3>3. Location in the places that rank</h3>
<p>Local searches are overwhelmingly "&lt;service&gt; in &lt;place&gt;" or "&lt;service&gt;
near me". If no page title on your site names the place you serve, you are not competing for
those searches at all. The fix is unglamorous: put the city in the titles of your homepage and
main service pages.</p>
<p>Docket only gives this advice to businesses that actually compete locally. A software company
with a head office publishes an address too, and telling it to put a city in its titles would make them worse, so the check distinguishes a local <em>service</em> business from a company
that merely has premises.</p>

<h3>4. Reviews, and marking them up</h3>
<p>Review volume and recency are among the strongest local ranking factors, and increasingly
they are what an AI assistant leans on when it recommends a business. If you display reviews
without <code>Review</code> or <code>AggregateRating</code> markup they cannot appear as stars
in search results.</p>
<p>One warning: the markup has to match what the page actually shows. Rating markup on a page
with no visible reviews is a policy violation that can cost you every rich result on the site,
not just that one.</p>

<h2>The things people fix that do not matter much</h2>
<p>Meta keywords do nothing. Neither does keyword density. Submitting to a hundred directories
mostly generates inconsistent NAP data, which actively hurts. If you have limited time, the
four items above are where it goes.</p>

<h2>What to check today</h2>
<ol>
<li>Is your phone number a <code>tel:</code> link? Most local searches happen on a phone, and
plain text turns a one-tap call into a copy-and-paste.</li>
<li>Does your homepage carry <code>LocalBusiness</code> schema with the right subtype, an
address, opening hours and a <code>sameAs</code> link to your Google Business Profile?</li>
<li>Does any page title name your city?</li>
</ol>
<p>Docket checks all of these and tells you which of your business's specific signals are
missing. <a href="/download/">Download it</a> and run one audit. It takes a few minutes.</p>
"""
    return render(
        cat="for", slug="local-business",
        title="Local SEO audit: why you are not in the map pack (2026)",
        desc=("The four signals that decide map-pack visibility (LocalBusiness schema, NAP "
              "consistency, geo targeting and review markup), and the mistake franchises make."),
        h1="Why your business is not in the map pack",
        crumb='<a href="/">Docket</a> / <a href="/for/">For you</a> / Local business',
        body=body,
        faq=[
            ("Why is my business not showing in Google Maps?",
             "The most common technical causes are missing or incorrectly typed LocalBusiness "
             "schema, inconsistent name/address/phone data between your site and your Google "
             "Business Profile, no location named in page titles, and too few recent reviews."),
            ("What is the difference between Organization and LocalBusiness schema?",
             "LocalBusiness and its subtypes qualify for local pack results, map placement and "
             "the open/closed label. A generic Organization does not, even when it publishes a "
             "full address."),
        ],
    )


#: Somebody else's measurement, dated and linked, because we cannot reproduce
#: it. Docket sees what a crawler *would* be able to read on one site; Vercel
#: sees what crawlers actually did across its network. The SaaS page needs both
#: halves and they can only come from different places.
#:
#: Same rule as comparisons.VERIFIED: the figures live here with their source
#: rather than being typed into a sentence, so a correction is one edit and the
#: prose cannot drift away from what was read.
VERCEL_CRAWLER = {
    "url": "https://vercel.com/blog/the-rise-of-the-ai-crawler",
    # Re-read 2026-10-19: the Vercel post, figures and the list of crawlers that do not render. Unchanged. The post itself is dated 17 December 2024.
    "published": "17 December 2024",
    "read_on": "19 October 2026",
    "chatgpt_js": "11.50",
    "claude_js": "23.84",
}


def for_saas() -> Path:
    """The SaaS audience page the /for/ hub had been holding open.

    Written from the Index's own SaaS slice rather than from the pitch, and the
    slice contradicts the pitch: essentially nobody in it blocks an answer
    engine. So the page spends its length on the failure that is invisible in
    robots.txt (a marketing site that is empty until JavaScript runs), and
    says plainly that the scary version of the story is not what the data says.

    Deliberately shares no heading with the other /for/ pages. A SaaS site's
    problems are its own: rendering, a docs subdomain competing with marketing,
    and pages nobody links to any more.
    """
    v = VERCEL_CRAWLER
    body = f"""
<p class="lede">The story sold to SaaS marketers is that AI crawlers are being shut out of the
web and you are probably shut out too. Measured, that is not what is happening:
<a href="/index/">the Docket Index</a> holds {F.category_n('saas')} SaaS sites and
{len(F.category_citation_hosts('saas'))} of them block a crawler that feeds an answer engine.
The failure that actually costs you a citation is not in <code>robots.txt</code> at all. The
crawler is let in, it arrives, and the page is empty when it gets there.</p>

<h2>The blocking story, measured</h2>

<p>On {F.index_measured()} we read <code>robots.txt</code> for {F.category_n('saas')} SaaS
hosts as part of the Index. All {F.category_n('saas')} answered with a file our parser could
read. The Index chose well-known, high-traffic sites across categories where an AI assistant
might be asked for a recommendation; these are its SaaS slice.</p>

<div class="wrap-tbl"><table class="cmp"><thead><tr>
<th>Crawler</th><th>What it feeds</th><th>Disallowed by</th></tr></thead><tbody>
<tr><td>OAI-SearchBot</td><td>ChatGPT's index</td>
<td><strong>{F.category_blocked('saas', 'OAI-SearchBot')} of
{F.category_n('saas')}</strong></td></tr>
<tr><td>Claude-SearchBot</td><td>Claude's index</td>
<td><strong>{F.category_blocked('saas', 'Claude-SearchBot')} of
{F.category_n('saas')}</strong></td></tr>
<tr><td>PerplexityBot</td><td>Perplexity's index</td>
<td><strong>{F.category_blocked('saas', 'PerplexityBot')} of
{F.category_n('saas')}</strong></td></tr>
<tr><td>Google-Extended</td><td>Gemini grounding</td>
<td>{F.category_blocked('saas', 'Google-Extended')} of {F.category_n('saas')}</td></tr>
<tr><td>GPTBot</td><td>OpenAI training</td>
<td>{F.category_blocked('saas', 'GPTBot')} of {F.category_n('saas')}</td></tr>
<tr><td>ClaudeBot</td><td>Anthropic training</td>
<td>{F.category_blocked('saas', 'ClaudeBot')} of {F.category_n('saas')}</td></tr>
<tr><td>CCBot</td><td>Common Crawl</td>
<td>{F.category_blocked('saas', 'CCBot')} of {F.category_n('saas')}</td></tr>
</tbody></table></div>

<p>{F.category_mentions_ai('saas')} of the {F.category_n('saas')} name an AI crawler at all,
{F.category_sitemap('saas')} declare a sitemap, and four publish Content-Signal preferences.
These are large companies with people whose job this is, so it is the easy
case rather than a random sample of SaaS. A seed-stage site that inherited its
<code>robots.txt</code> from a boilerplate repo is a different risk, and that is the site
worth checking. But the pitch that everyone is pulling up the drawbridge, or that you are shut
out by accident, did not survive contact with these {F.category_n('saas')}.</p>

<p>The related failure is a rule aimed at a crawler retired years ago:
{F.directives_dead_pct()}% of the sites writing AI rules at all across the Tranco top 10,000
carry one, <code>anthropic-ai</code> alone sitting on {F.token_sites('anthropic-ai')} of them.
Docket reads both in the same pass as everything else: one check, not a strategy.</p>

<h2>What actually costs you the citation</h2>

<p>Vercel measured the other half on its own network:
<a href="{v['url']}" rel="nofollow noopener">none of the major AI crawlers render
JavaScript</a>. ChatGPT's crawler fetched JavaScript files in {v['chatgpt_js']}% of requests
and Claude's in {v['claude_js']}%, and neither executed them. Applebot and Gemini are the
exceptions, because both sit on infrastructure that already renders. That is their
measurement, published {v['published']} and read on {v['read_on']}; we cannot reproduce it, and if crawler behavior has
moved since, the argument below moves with it.</p>

<p>What Docket shows you is your own side of that. It fetched a large SaaS homepage twice, once as a
crawler and once through WebKit: the served HTML held 0 characters of text and 0 links, the
rendered page held 2,068 characters and 106 links.
<a href="/learn/javascript-rendering/">The full measurement is here</a>. This is not a badly
built site. It is a normally built one, and to a crawler that does not execute code it is a
blank sheet.</p>

<p>So if your marketing site is a React or Next.js app without server rendering on every
route: your <code>robots.txt</code> says yes and your framework says nothing. Docket reports
how much of each page's text and links exist before hydration, which is the number to take to
whoever owns the front end.</p>

<h2>What a first audit surfaces on a SaaS site</h2>

<p>A caveat, because the alternative is inventing a statistic: we have not audited a
representative sample of SaaS sites and cannot tell you how often each of these fires. What
follows is what the SaaS <em>shape</em> produces (a marketing site, a docs subdomain, a
changelog and a pricing page), roughly in the order the ranking puts them.</p>

<div class="wrap-tbl"><table class="cmp"><thead><tr>
<th>#</th><th>What turns up</th><th>Why it bites here</th></tr></thead><tbody>
<tr><td>1</td><td>Marketing copy absent from the served HTML</td>
<td>Your homepage and feature pages read as blank to everything that does not
render</td></tr>
<tr><td>2</td><td>Navigation that only exists after hydration</td>
<td>No links in the HTML means no discovery path, so everything below the nav goes
undiscovered</td></tr>
<tr><td>3</td><td>A pricing page with no structured data</td>
<td>Plan names and prices drawn client-side are invisible twice over: to the crawler, and to any rich result</td></tr>
<tr><td>4</td><td>Docs and marketing aimed at one query</td>
<td>Two hosts, two titles, one intent. Google picks, and it is usually not the page with the
trial button</td></tr>
<tr><td>5</td><td>Orphaned feature pages</td>
<td>Shipped for a launch, linked from one blog post, now at depth five or reachable from
nothing</td></tr>
<tr><td>6</td><td>Changelog and blog rot</td>
<td>Dead outbound links, 404s from renamed features, and no machine-readable date on
anything</td></tr>
<tr><td>7</td><td>Near-duplicate comparison pages</td>
<td>Forty pages off one template read as one page. Thinness is survivable; sameness is the
part that gets a set flagged</td></tr>
<tr><td>8</td><td>No entity definition</td>
<td>Nothing in the markup says which company you are. Organization plus
<code>sameAs</code> is the cheapest item on this list to fix</td></tr>
</tbody></table></div>

<p>Each finding arrives with the change rather than the category (the JSON-LD block, the tag, the header), because a ranked plan you still have to translate into a ticket is not a plan.
The CSV export drops into Linear or Jira without anyone retyping it.</p>

<h2>Two hosts, one query</h2>

<p>The most common structural problem on a SaaS site is not technical. It is that two teams
wrote a page about the same thing. Marketing owns <code>/pricing</code>, docs owns
<code>docs.example.com/billing</code>, and both answer "what does this cost". You do not get
to choose which one a search engine shows.</p>

<p>Docket audits one host per crawl, so this is two runs and a comparison you make yourself.
The duplicate check works inside a single crawl and not across two, and saying otherwise would
describe a feature that does not exist. What you get is every title and description in one
place per host, which is enough to see the collisions in a few minutes, and the docs run usually turns up auto-generated API pages nobody meant to index.</p>

<p>If either host serves more than one language, the declaration that catches people out is not
<code>hreflang</code> but the <code>html lang</code> attribute beside it. They answer different questions and only one of them is usually wrong.
<a href="/how-to/fix-lang-attribute-mismatch/">Which one you have</a>.</p>

<h2>What this will not do</h2>

<ul>
<li><strong>No search volumes, no backlinks, no rank tracking.</strong> There is no index
behind Docket and there will not be one.</li>
<li><strong>It does not measure Core Web Vitals.</strong> LCP, INP and CLS are field metrics
from real users on real connections, and one machine on a fast desk cannot produce them.
Docket flags the patterns that cause them (render-blocking resources, layout-shift risk, page weight, slow server response), and you confirm the numbers in Search Console. With your own
Google API key it will read Chrome UX Report data, which is Google measuring, not us.</li>
<li><strong>It does not see behind your login.</strong> The product is not audited. The
marketing site, docs, blog and pricing page are.</li>
<li><strong>It does not run prompts against models,</strong> so it cannot tell you whether
ChatGPT named you this morning. <a href="/vs/profound-alternative/">Profound</a>, Otterly and Peec do that.</li>
<li><strong>Rendering is a small sample by default,</strong> with more on request through
<code>--render</code>. It answers "is this client-rendered and what is it costing me".
It is not a full rendered crawl of a large application.</li>
{('<li><strong>It is macOS on ' + MAC_HW + ', or 64-bit Windows.</strong> No Linux desktop, no web version.') if WINDOWS else ('<li><strong>It is macOS on ' + MAC_HW + '.</strong> No Windows, no Linux desktop, no web version.')}
The CLI inside the bundle runs on <a href="/for/developers/">macOS CI runners</a>.</li>
</ul>

<h2>When Docket is the wrong tool for you</h2>

<p>Four cases, and it is cheaper for both of us if you find yours here.</p>

<p><strong>You need keyword research, backlink data or rank tracking.</strong> Those need an
index of the whole web and Docket has none. Buy the subscription; this does not replace
it.</p>

<p><strong>You need a multi-seat dashboard.</strong> There is no server, no account and no shared workspace. Audit history sits in <code>~/.docket/</code> as plain JSON on one Mac.
That is the point when a founder is auditing their own site, and a genuine problem for a
growth team of six who want one live view. Exports travel; state does not.</p>

<p><strong>Your site is one static landing page.</strong> Running {N_CHECKS} checks across
{N_LANES} areas against six pages is overkill, and a free single-page checker will tell you
the same three things in thirty seconds.</p>

<p><strong>You need rendered crawling at volume.</strong> A six-figure URL count with
JavaScript execution on every page is
<a href="/vs/screaming-frog-alternative/">Screaming Frog's</a> territory and has been for
years.</p>

<h2>Why the price is a number rather than a plan</h2>

<p>{_R.price_sentence()} {FREE_CLAUSE.capitalize()}. No per-seat price, no
crawl credits, no renewal date: one license covers {F.licence_covers()}. You price a SaaS product yourself, so you know what a
recurring line item does to a buying decision at a company that already has eleven of
them.</p>

<p>The rest follows from running on your own machine: no account, and
results that stay in <code>~/.docket/</code> as JSON you can read with <code>cat</code>. Save
the site and scheduled re-audits report what changed, regressions first, which is how you learn a <code>noindex</code> reached production on Tuesday rather than from a traffic graph
three weeks later. The schedule lives inside the app rather than in launchd, so it runs while
Docket is open and picks up anything overdue the next time you launch it; if you need the crawl
to happen whether or not anyone is at the machine, that is what a hosted crawler is for.</p>
<p>The app also sends three anonymous counts. They contain no site address or audit result.
The <a href="/legal/privacy/">privacy page</a> lists them and how to turn them off.</p>

<p><a class="btn" href="/download/">Download Docket</a></p>
"""
    return render(
        cat="for", slug="saas",
        title="Docket for SaaS: audit your marketing site and docs",
        desc=(f"The blocking scare is not the SaaS story: "
              f"{len(F.category_citation_hosts('saas'))} of {F.category_n('saas')} SaaS "
              f"sites in our Index shut an answer engine out. The problem is a page "
              f"that is blank until JavaScript runs."),
        h1="Docket for SaaS companies",
        crumb='<a href="/">Docket</a> / <a href="/for/">For you</a> / SaaS',
        body=body,
        published="2026-08-10",
        modified="2026-10-19",
        faq=[
            ("Will Docket tell me if ChatGPT mentions my product?",
             "No. Docket does not run prompts against any model, so it cannot see what an "
             "assistant told someone yesterday. It measures what decides whether you are "
             "eligible to be cited at all: whether AI crawlers are allowed in, whether your "
             "pages carry their content in the served HTML, and whether your entity markup "
             "makes it clear which company you are. Profound, Otterly and Peec track "
             "citations themselves."),
            ("Do AI crawlers read JavaScript-rendered pages?",
             f"Mostly not. Vercel measured this across its own network (post of {v['published']}) and found that none of "
             f"the major AI crawlers render JavaScript: ChatGPT's crawler fetched JavaScript "
             f"files in {v['chatgpt_js']}% of requests and Claude's in {v['claude_js']}%, and "
             f"neither executed them. Applebot and Gemini are the exceptions, because both "
             f"run on infrastructure that already renders. If your marketing pages are "
             f"client-rendered, the rest of them see whatever your server sent."),
            ("Can Docket audit my docs subdomain and my marketing site together?",
             "Not in one crawl. Point it at each host separately and read the two title lists "
             "side by side, because the duplicate check works inside a single crawl rather "
             "than across two. That comparison takes a few minutes by hand, and describing it "
             "as automatic would mean describing a feature that does not exist."),
            ("Does Docket measure Core Web Vitals?",
             "No. LCP, INP and CLS are field metrics that come from real users on real "
             "connections, and nothing running on one machine can produce them. Docket flags "
             "the markup and server patterns that cause bad vitals - render-blocking "
             "resources, layout-shift risk, page weight, slow server response - and you "
             "confirm the actual numbers in Search Console. It will read Chrome UX Report "
             "field data if you add your own Google API key, which is Google measuring rather "
             "than Docket measuring."),
            ("Is Docket really a one-time purchase?",
             "Yes. " + (founding_price_sentence() if FOUNDING_OPEN else f"{PRICE_COMPACT}.")
             + f" Every 1.x update is included. One license covers {F.licence_covers()}, and there is no "
             f"per-seat price, no crawl credits and no account. Audit history is stored on your computer in ~/.docket/ as "
             f"plain JSON. The app sends three anonymous counts, with no site address or audit result."),
        ],
    )


def howto_hub() -> Path:
    body = f"""
<p class="lede">Fix guides for the specific problems Docket reports. Each one explains what the
issue costs you, then gives the change to make.</p>

<p>Before any individual guide, the question that decides whether an audit is worth
anything: <strong>what do you do first?</strong> A list of {N_CHECKS} checks against a real
site produces dozens of findings, and the order you work them in matters more than any single
fix.</p>

<h2>The order to fix things in</h2>

<p>Docket ranks every finding by the same formula, and it is worth knowing because you can
apply it by hand to any tool's output:</p>

<pre><code>priority = severity x impact x reach / effort
           x{F.money_weight():g} if the finding is on a page that sells</code></pre>

<p>Three of those are obvious. The fourth is where most tools go wrong: <strong>reach grows
sub-linearly</strong> in the number of pages affected: a capped square root rather than a raw
count. Without that damping, a trivial nit on every page of a large site outranks a
<code>noindex</code> on your homepage, and the report becomes a list you scroll past. Sorting
by "number of pages affected", which is the default in several crawlers, is exactly that
failure.</p>

<p>In practice this collapses to a short rule. Fix anything that stops a page being indexed at
all, first and immediately. Those are rare and they are absolute. Then work down by
priority, which naturally puts small changes on important pages above large changes on
unimportant ones. A finding marked TRIVIAL or SMALL effort with HIGH severity is almost always
the best hour you will spend.</p>

<h2>What a fix guide here will not do</h2>

<p>None of these say "improve your content" or "build quality links". If a guide cannot name
the exact element to change, it has not earned the page. Where a change depends on something
only you know (whether you want AI engines training on your writing, for instance) the
guide sets out the decision rather than making it for you.</p>

<h2><a href="/how-to/fix-ai-crawler-access/">Fix AI crawler access in robots.txt</a></h2>
<p>How to let ChatGPT, Perplexity and Claude read your site without giving away training data.
They are separate decisions and need separate rules. Measured against
{F.directives_hosts()} sites' robots.txt files, most people who block AI crawlers get this
wrong in the same direction.</p>

<h2>Redirecting http:// to https://</h2>
<p>The 301 every host configures differently, and the certificate state that makes the
"Enforce HTTPS" setting refuse to turn on. Written from our own site failing this exact
check. <a href="/how-to/redirect-http-to-https/">How to redirect http:// to https:// →</a></p>

<h2>hreflang return tags</h2>
<p>The only common SEO tag that cannot be checked by reading the page it sits on: a
declaration that goes one way is ignored entirely, and every tag looks correct in isolation.
<a href="/how-to/fix-hreflang-return-tags/">How to fix hreflang return tags →</a></p>

<h2>Invalid hreflang codes</h2>
<p>A separate failure from the one above: the tag is present and points both ways, but the
value inside it is not a language code anyone recognizes. What the check really validates,
and the region codes it waves through.
<a href="/how-to/fix-invalid-hreflang-codes/">What is actually checked &rarr;</a></p>

<h2>hreflang and html lang mismatch</h2>
<p>The tag people confuse with the one above. <code>hreflang</code> tells search engines which
translation to serve; <code>html lang</code> declares what this page is written in, and only one of
them is usually wrong.
<a href="/how-to/fix-lang-attribute-mismatch/">Which one you have →</a></p>

<h2>Conflicting canonical tags</h2>
<p>Two canonicals on one page, a canonical pointing at a noindex page, and the section-wide
mistake that can cost a site its entire long tail while every page still returns 200.
<a href="/how-to/fix-conflicting-canonicals/">How to fix conflicting canonicals →</a></p>

<h2>The social links that are not yours</h2>
<p>A wrong <code>sameAs</code> entry is worse than a missing one: it asserts that your company and
somebody else are the same thing. Why a permalink is not a profile, and why repetition tells you
what your footer owns when position cannot.
<a href="/how-to/fix-sameas-that-claims-the-wrong-accounts/">What it must not claim &rarr;</a></p>

<h2>A rate limit is not a block</h2>
<p>An audit is traffic, and a crawl can trip the very rate limit it then measures. How to tell a
throttle from a refusal, the one-click test that says whether a 403 is about your identity or
your network, and why a re-run is the only thing that makes the finding real.
<a href="/how-to/tell-a-rate-limit-from-a-block/">Tell a wait from a refusal &rarr;</a></p>

<h2>When the finding is the mistake</h2>
<p>{len(CASES)} cases where an audit reported something that was not true of the site, or said nothing
about something that was: a count of the wrong thing, a phrase read as a review, markup about somebody
else, a policy called a defect, a fix that hid a real problem somewhere else. Each says what the report
claimed, what was true, and what to check on your own.
<a href="/learn/what-docket-got-wrong/#worked-cases">The worked cases &rarr;</a></p>

<h2>When the form is the call to action</h2>
<p>A page whose whole content is a quote form can be reported as having nothing to click,
because the tool was looking for buttons. Why a form counts, why a search box must not, and the
general fault behind half the findings phrased as an absence.
<a href="/how-to/cta-findings-that-miss-the-form/">Why a form counts &rarr;</a></p>

<h2>What your markup says you are called</h2>
<p>Nothing tells an audit your company's name, so it infers one, and four ordinary sites broke
that inference, including a logo link whose correct accessibility label was read as a brand and
then advised away.
<a href="/how-to/what-your-site-says-you-are-called/">Where the guess comes from &rarr;</a></p>

<h2>The pages an audit could not reach</h2>
<p>Four different causes come out as one line telling you to check DNS and TLS, and on a domain
that served the rest of the crawl, DNS and TLS are the one place nothing is wrong. Four questions
that tell slow from down in a minute.
<a href="/how-to/pages-an-audit-could-not-reach/">Before you touch DNS &rarr;</a></p>

<h2>The fix that deletes the evidence</h2>
<p>"Regenerate your sitemap" is right for a 404 and wrong for four other causes, and on one site
following it would have removed the only list pointing at a server fault. Why a subtractive remedy
needs a higher standard of proof.
<a href="/how-to/sitemap-urls-that-are-not-stale/">Before you regenerate &rarr;</a></p>

<h2>When the finding concedes your case and fires anyway</h2>
<p>Nearly every page an insurer was warned about was a confirmation page doing exactly the right
thing, and the warning's own advice said so. When an exception belongs in the rule, and when a
stated caveat is the honest answer instead.
<a href="/how-to/findings-that-flag-correct-pages/">Read the fix text first &rarr;</a></p>

<h2>Identical content that is not duplicate content</h2>
<p>Pages share a body for three reasons and only one of them is duplicate content. The case where
following the advice would have redirected a site's blog, press page and FAQs into a terms page,
and the two-minute check that tells them apart.
<a href="/how-to/identical-content-three-causes/">Check before you redirect &rarr;</a></p>

<h2>When a finished page is called unfinished</h2>
<p>A charity's housing policy was flagged for discussing homes under construction, and a wiki for
documenting the filler template it ships. Why both repairs replaced a question about meaning with
a question about the shape of the text.
<a href="/how-to/placeholder-text-findings/">Read the quoted sentence &rarr;</a></p>

<h2>What the JSON-LD error actually says</h2>
<p>A check that finds invalid markup has just parsed it and caught the exact reason, then prints
a list of likely causes instead. What each parser message means, and why a report can be right
that they all fail the same way while the pages stay broken.
<a href="/how-to/json-ld-parser-errors/">Read the message &rarr;</a></p>

<h2>The hreflang target that is not really dead</h2>
<p>Four reasons a target gets called broken, and on two of them the tool learned nothing. Plus the
redirect test that could only fire on sites already doing it right, and why that is worse than a
test that never fires at all.
<a href="/how-to/hreflang-targets-that-look-dead/">Read the reason, not the headline &rarr;</a></p>

<h2>"You have no analytics" is a claim about a list</h2>
<p>A tag in the HTML is evidence that a tag is in the HTML: nothing more. Two cases where a site
was measuring the whole time and was told it was not, and why a tag container turns "you have none"
into "this could not tell".
<a href="/how-to/analytics-findings-name-the-tag/">Check what it named &rarr;</a></p>

<h2>The type you declare is a claim</h2>
<p>A university is not a LocalBusiness in schema.org's hierarchy, so "add LocalBusiness or a
subtype" offered it plumber and dentist. And a pasteable block that carries your real domain will
carry somebody else's address just as confidently.
<a href="/how-to/schema-type-is-a-claim/">Check every value &rarr;</a></p>

<h2>When a field is there and still missing</h2>
<p>You search your own markup for the property a report called missing, and find it: holding an
empty value, which a search engine reads as nothing at all. The other half: the phone number
reported missing because the check read one of the two places it can live.
<a href="/how-to/when-a-field-is-there-and-still-missing/">Tell the two apart &rarr;</a></p>

<h2>Where a tool looks for your address</h2>
<p>Strip the page furniture and you strip the footer, which is where a business puts its address,
so the most semantic markup got the false positive. Then reading everything turned one address,
published identically, into dozens of variations.
<a href="/how-to/where-an-audit-looks-for-your-address/">Both failures, one cause &rarr;</a></p>

<h2>When a check cannot see the markup you wrote</h2>
<p>Schema types inherit, so a specific business type is an Organization, and a check comparing
type names misses every subtype. The finding that fires hardest on whoever marked their business
up most precisely, and how to tell two checks disagreeing from two checks overlapping.
<a href="/how-to/when-a-check-cannot-see-your-markup/">Look at the type first &rarr;</a></p>

<h2>When the site sounds like several companies</h2>
<p>Sentence length across your pages is a crude proxy for one voice, and it works better than it
deserves to. What it can see, why several voices are often correct, and why rewriting everything
to one length is a metronome rather than a voice.
<a href="/how-to/fix-a-site-that-sounds-like-several-companies/">What it refuses to judge &rarr;</a></p>

<h2>When the site stops saying one thing</h2>
<p>Read one page and it is fine; read twenty and you cannot say what the company does. The defect
does not live on a page, it lives between them, and you get there by shipping good pages one at
a time, not by being careless.
<a href="/how-to/fix-a-site-that-says-something-different-every-page/">Why good work causes it &rarr;</a></p>

<h2>Markup that says what the page does not</h2>
<p>A rating with no reviews behind it, or a price the page never shows, risks a manual action
rather than a missing star. Why it happens to careful people, what an audit can and cannot tell
you, and the three wrong fixes.
<a href="/how-to/fix-structured-data-that-does-not-match-the-page/">Check yours &rarr;</a></p>

<h2>The redirect your tools cannot see</h2>
<p>A meta refresh sends the visitor onward but answers 200, so link checkers call the link fine
and redirect reports never mention the hop. What that costs, why a delay above zero is worse, and
the case where it is the only option your hosting gives you.
<a href="/how-to/fix-meta-refresh-redirects/">Find yours in one command &rarr;</a></p>

<h2>Search and cart pages in the index</h2>
<p>Internal search results, carts and order confirmations get indexed because nothing about them
looks broken: they are working exactly as built. What that costs, the one directive that fixes
it, and why robots.txt is the wrong tool.
<a href="/how-to/stop-indexing-site-search-and-cart-pages/">Take them out &rarr;</a></p>

<h2>Pagination that hides half your site</h2>
<p>When pages two and beyond declare page one as their canonical, a crawler is told they are
duplicates, and everything only reachable from them goes too. The mistake looks like good
hygiene, which is why it survives.
<a href="/how-to/fix-paginated-pages-that-canonicalise-to-page-1/">Spot it in one command &rarr;</a></p>

<h2>Mobile, and what a crawl cannot see</h2>
<p>Google indexes the mobile page, not the desktop one. Which mobile faults a crawler can
genuinely prove (the viewport tag, weight, render-blocking, layout shift, numbers that will not
dial), and which ones still need you to pick up a phone.
<a href="/how-to/check-mobile-seo-from-a-crawl/">What a crawl can and cannot check &rarr;</a></p>

<h2>The pages that make you money</h2>
<p>Every ranking is built from how broken a thing is, never from which page it is on, so a
missing title on your pricing page sorts level with the same fault on a tag archive. How to
identify yours, and why page value should break ties rather than set the order.
<a href="/how-to/fix-your-money-pages-first/">Fix your money pages first &rarr;</a></p>

<h2>Pages competing for the same search</h2>
<p>Two of your own pages aiming at one query split the links and relevance that should back a
single page, and neither ranks as well as one would. Not duplicate content: genuinely
different pages, often both good, which is why nothing reports them.
<a href="/how-to/fix-pages-competing-for-one-search/">How to find and fix them &rarr;</a></p>

<h2>Soft 404s</h2>
<p>A missing page that answers 200 turns every mistyped URL into an indexable page. How to
check it in one command, and the fix for each cause.
<a href="/how-to/fix-soft-404s/">How to fix soft 404s →</a></p>

<h2>Heading structure</h2>
<p>Four findings, not one, and the check contradicts itself on the question everyone asks. What
Docket measures about headings, and where the one-H1 rule parts company with the HTML standard.
<a href="/how-to/fix-heading-structure/">Fix heading structure &rarr;</a></p>

<h2>Find broken links and SEO problems</h2>
<p>The steps from a crawl to a fixed site: crawl every page, read the problems in order, compare with what Google reports, then crawl again.
<a href="/how-to/find-broken-links-and-seo-problems/">How to find broken links and SEO problems &rarr;</a></p>

<h2>Broken outbound links</h2>
<p>A site that refuses an automated request is not a dead site, and Docket separates the two. Which
rows are rot, which are a fact about the crawl, and the one status that means the request never
finished at all.
<a href="/how-to/fix-broken-outbound-links/">How to fix broken outbound links &rarr;</a></p>

<h2>Compression and caching headers</h2>
<p>One of these is a genuine speed win and the other is quieter than it looks. Plus the case where
a site that compresses perfectly is reported anyway, and the one command that tells you which you
have.
<a href="/how-to/fix-compression-and-caching/">Fix compression and caching &rarr;</a></p>

<h2>Image problems worth fixing</h2>
<p>Docket reads image markup, never the picture, so it can tell you an image has no alt attribute
and never whether the alt describes anything. Which image advice is real, and the case where
reserving space correctly still leaves the finding standing.
<a href="/how-to/fix-image-seo-problems/">Which image SEO problems actually matter &rarr;</a></p>

<h2>Redirect problems</h2>
<p>Loops, chains, and internal links pointing at a redirect. Three findings at three severities,
and one thing the crawl records that cannot tell you whether a hop was permanent or temporary.
<a href="/how-to/fix-redirect-problems/">How to fix redirect problems &rarr;</a></p>

<h2>Navigation that needs JavaScript</h2>
<p>Google follows a link when it is an <code>a</code> element with an <code>href</code> in the
HTML your server sent. A menu assembled by a click handler is not one. What Docket counts, and
why the empty-shell app is often not the site this catches.
<a href="/how-to/fix-navigation-that-needs-javascript/">How to fix navigation that needs JavaScript &rarr;</a></p>

<h2>Phone links that will not dial</h2>
<p>A <code>tel:</code> link can look perfect on a desktop and dial nothing when it is tapped.
The shapes that fail, which of them Docket reports and at what severity, and the one it
deliberately says nothing about.
<a href="/how-to/fix-phone-links-that-will-not-dial/">How to fix phone links that will not dial &rarr;</a></p>

<h2>Structured data errors</h2>
<p>Invalid JSON-LD is discarded whole rather than partially read, so a page with complete
markup and one trailing comma is treated like a page with none. The five ways schema breaks,
and why a single-URL validator misses most of them.
<a href="/how-to/fix-structured-data-errors/">How to fix structured data errors →</a></p>

<h2>Layout shift (CLS)</h2>
<p>Almost always images with no width and height: the browser cannot reserve the space, so
content jumps as they load. The fix, the four other causes, and why a crawler can report the
risk but never the score. <a href="/how-to/fix-layout-shift/">How to fix layout shift →</a></p>

<h2>Render-blocking resources</h2>
<p>Scripts and stylesheets the browser must fetch before it paints anything. Defer the scripts,
load the CSS the first screen does not need after it, and see a real before and after from a
Docket audit, with what the check counts and what it cannot see.
<a href="/how-to/fix-render-blocking-resources/">How to fix render-blocking resources →</a></p>

<h2>Vague and empty link text</h2>
<p>"Click here", "read more" and icon links with no name tell a visitor, a screen reader and
Google nothing about where they go. The phrases Docket counts, the fix for each pattern, and a
real before and after from a Docket audit.
<a href="/how-to/fix-vague-and-empty-link-text/">How to fix vague and empty link text →</a></p>

<h2>Meta descriptions</h2>
<p>Google writes most snippets itself and uses yours only when it describes the page better. Write
a different one per page, put the point first, and see what Docket flags, with a real before and
after. <a href="/how-to/write-meta-descriptions/">How to write meta descriptions →</a></p>

<h2>Image formats</h2>
<p>JPEG and PNG files are bigger than WebP and AVIF versions of the same picture. Swap the file or
offer the modern one first with the JPEG as fallback, and see what Docket counts, including a bug in
its own count that is fixed, with a real before and after.
<a href="/how-to/serve-images-in-modern-formats/">How to serve images in modern formats →</a></p>

<h2>Thin content</h2>
<p>A short page is a candidate, not a verdict: Google says it has no preferred word count. Decide for
each page whether to write it out, merge it into a stronger one, keep it out of the index or leave it
alone, with a real before and after from a Docket audit.
<a href="/how-to/fix-thin-content-pages/">How to fix thin content pages →</a></p>

<h2>Server response time</h2>
<p>If the server is slow to start sending a page, nothing on the page can make it fast. Cache whole
pages, add a CDN, find what is slow behind the cache, and see what Docket measures and what it cannot,
with a real four-way before and after.
<a href="/how-to/reduce-server-response-time/">How to reduce server response time →</a></p>

<h2>Name, address and phone</h2>
<p>Pick one exact form of your business name, address and phone, print it from one place and match your
Google Business Profile. What Docket flags, what Google's local guidance does and does not say, and a real
before and after.
<a href="/how-to/fix-inconsistent-name-address-phone/">How to fix inconsistent name, address and phone →</a></p>

<h2>Favicon</h2>
<p>The small icon beside your name in search results needs a link tag on the home page, a file that loads and
crawlers that can reach both. What Google requires, what Docket checks, and a real four-way before and after.
<a href="/how-to/fix-favicon-not-showing-in-search/">How to fix a favicon that is not showing →</a></p>

<h2>Duplicate title tags</h2>
<p>Rarely a penalty and routinely misdiagnosed: what duplicate titles actually cost you, the
character limit that does not exist, and the fix by what caused them: pagination, facets,
product variants, near-identical location pages.
<a href="/how-to/fix-duplicate-title-tags/">How to fix duplicate title tags →</a></p>

<h2>Missing security headers</h2>
<p>HSTS, nosniff and Referrer-Policy, what each one actually does, and where to set them on
every common host. Written as a self-audit, because this site fails two of the three checks
it is describing and the reason is worth reading.
<a href="/how-to/fix-missing-security-headers/">How to fix missing security headers →</a></p>

<h2>Auditing from an AI assistant</h2>
<p>Docket speaks the Model Context Protocol over stdio, so an assistant can run an audit on
your own computer and read the findings back as structured data. No API key, no cloud, and the
same one-time license: the assistant is talking to the copy you own.
<a href="/how-to/audit-your-site-from-an-ai-assistant/">How to set it up &rarr;</a></p>

<h2>Gating a deploy on regressions</h2>
<p>Audit production against staging and fail the build on what the deploy introduced. The
case for diffing findings rather than a score: stripping every title tag from a test site
left the score unchanged and registered three improvements.
<a href="/how-to/gate-a-deploy-on-seo-regressions/">How to gate a deploy →</a></p>

<h2>Link previews with no image</h2>
<p>Three different faults look identical when you paste a link: no Open Graph tags, an
og:image pointing at a file that no longer exists, or an image a scraper cannot reach. The
dead image is the one nobody catches, because every platform caches the preview it scraped
first, so the person who broke it is the last to see it broken.
<a href="/how-to/fix-missing-open-graph-tags/">How to fix a broken link preview →</a></p>

<h2>Title tags that fit</h2>
<p>Search engines truncate by pixel width, not character count, which makes the usual "under
sixty characters" advice wrong on any site that is not entirely English.
<a href="/how-to/write-title-tags-that-fit/">How to write title tags that fit →</a></p>

<h2>Where a bigger competitor is beatable</h2>
<p>Authority is bought with time, and a site that has had more of it will win the
queries that authority decides. Some ranking surfaces are not sold that way, and
the openings are structural, which means you can find them by looking rather than
by guessing at rankings nobody outside Google can see.
<a href="/how-to/outrank-a-bigger-competitor/">How to find where a bigger competitor is beatable →</a></p>

<h2><a href="/how-to/test-a-page-as-googlebot/">Googlebot test: inspect a page or identify a visit</a></h2>
<p>Choose the test that answers your question, then read what its result can establish.</p>

<h2><a href="/how-to/check-a-page-for-noindex/">Meta noindex checker: tags and response headers</a></h2>
<p>Inspect both places a noindex directive can appear before changing the page.</p>

<h2>More coming</h2>
<p>Further guides are being written, one per issue Docket reports. They will appear as each is written properly rather than as
variations on a template.</p>
"""
    return render(
        cat="how-to", slug="",
        title="How to fix common SEO problems | Docket",
        desc=("Fix guides for the specific issues an audit reports, in the order "
              "worth doing them, with the exact change to make."),
        h1="Fix guides",
        crumb='<a href="/">Docket</a> / Fix it',
        body=with_next_step(body, "hub-how-to"),
        schema_type="CollectionPage",
    )


def howto_ai_access() -> Path:
    body = f"""
<p class="lede">To let AI assistants cite you while keeping your content out of model training,
you need separate robots.txt rules for the search crawlers and the training crawlers. Most
sites that try this end up blocking both, because the user-agent names do not make the
difference obvious.</p>

<h2>Which crawler does what</h2>
<p>Each AI company runs at least two, and they serve different purposes:</p>
<div class="wrap-tbl"><table class="cmp">
<thead><tr><th>Crawler</th><th>Purpose</th><th>Block it if…</th></tr></thead>
<tbody>
<tr><td><code>OAI-SearchBot</code></td><td>Builds ChatGPT Search's index</td><td>You do not want to appear in ChatGPT</td></tr>
<tr><td><code>GPTBot</code></td><td>Collects training data</td><td>You do not want your content in model weights</td></tr>
<tr><td><code>ChatGPT-User</code></td><td>Fetches a page when a user asks about it</td><td>Rarely: this is a user acting on your behalf</td></tr>
<tr><td><code>PerplexityBot</code></td><td>Builds Perplexity's index</td><td>You do not want to appear in Perplexity</td></tr>
<tr><td><code>Claude-SearchBot</code></td><td>Builds Claude's search index</td><td>You do not want to appear in Claude</td></tr>
<tr><td><code>ClaudeBot</code></td><td>Collects training data</td><td>You do not want your content in model weights</td></tr>
<tr><td><code>Google-Extended</code></td><td>Gemini training, and grounding in Gemini Apps</td><td>You do not want your content used for Gemini. It does not affect AI Overviews</td></tr>
</tbody></table></div>
<p><code>Google-Extended</code> is worth singling out. Blocking it has no effect on Google Search,
AI Overviews or AI Mode, which all follow your <code>Googlebot</code> rules. It controls whether
Gemini trains on your pages and grounds answers in Gemini Apps, and nothing else. People block it
fearing otherwise, and others leave it open thinking it is how they get into AI Overviews.</p>

<h2>Allow citation, refuse training</h2>
<p>This is the configuration most businesses actually want. Paste it above any existing rules:</p>
<pre><code># AI search crawlers: these decide whether we can be cited.
User-agent: OAI-SearchBot
Allow: /

User-agent: PerplexityBot
Allow: /

User-agent: Claude-SearchBot
Allow: /

# Training crawlers: opt out of model training.
# Google-Extended is Gemini training and Gemini Apps grounding. AI Overviews follow Googlebot.
User-agent: Google-Extended
Disallow: /

User-agent: GPTBot
Disallow: /

User-agent: ClaudeBot
Disallow: /

User-agent: CCBot
Disallow: /</code></pre>

<h2>The mistake that causes this</h2>
<p>A single blanket block:</p>
<pre><code>User-agent: GPTBot
User-agent: ChatGPT-User
User-agent: OAI-SearchBot
User-agent: PerplexityBot
Disallow: /</code></pre>
<p>Consecutive <code>User-agent</code> lines form one group, so the <code>Disallow</code>
applies to all four. This snippet circulated widely in 2024 as "block AI crawlers" and it
removes you from ChatGPT and Perplexity results as well as from training.</p>
<p>In our measurement of {F.index_n()} major sites, {F.index_conflated_pct()}% of those
blocking any AI crawler had also blocked the search crawlers, but reading the robots.txt of
the Tranco top 10,000 later showed the opposite at scale: of {F.directives_blocks_any():,}
sites blocking any AI crawler there, {F.directives_training_only_pct()}% blocked training and
left search alone. <a href="/index/">The data is here</a>.</p>

<h2>What allowing them does not do</h2>
<p>Allowing a crawler is necessary for citation. It is not sufficient, and it is worth setting
expectations before you go looking for results.</p>
<p>Two other things decide whether you actually get quoted. The first is rendering: most AI
crawlers do not execute JavaScript, so a page whose content appears only after hydration is an
empty document to them no matter what robots.txt says. The second is whether there is anything
quotable. A heading phrased as the question someone asked, followed by a direct answer in the
first two sentences, gets lifted; eight paragraphs of preamble do not.</p>
<p>There is also a timing reality. Search indexes refresh on their own schedule, so a robots.txt
change made today does not produce citations tomorrow. Allow the crawlers, then judge it over
weeks rather than days.</p>

<h2>Check it worked</h2>
<p>Rules resolve by longest match, not by order, so a later <code>Disallow: /</code> under
<code>User-agent: *</code> does not override an earlier specific <code>Allow</code>, but a
longer path pattern does. This is where hand-checking gets unreliable.</p>
<p>For one site and no download, the <a href="/tools/ai-crawler-checker/">free AI crawler
checker</a> reads your robots.txt and shows, crawler by crawler, which of the ones above may fetch
your page and which line decides.</p>
<p>Docket parses robots.txt the way Google does and tells you, per crawler, whether it can
reach your site and what blocking it actually costs. That check is one of {N_CHECKS} and runs in the
first few seconds of any audit.</p>
<p><a class="btn" href="/download/">Download Docket</a></p>
"""
    return render(
        cat="how-to", slug="fix-ai-crawler-access",
        title="Let ChatGPT and Perplexity read your site (robots.txt, 2026)",
        modified="2026-12-03",
        desc=("Search and training crawlers are separate decisions. The robots.txt that allows "
              "citation while opting out of training, and the snippet that gets it "
              "wrong."),
        h1="How to fix AI crawler access",
        crumb='<a href="/">Docket</a> / <a href="/how-to/">Fix it</a> / AI crawler access',
        body=body + crawler_links("/how-to/fix-ai-crawler-access/",
                                  "Which search and assistant names show up in robots.txt?"),
        faq=[
            ("How do I let ChatGPT read my website?",
             "Allow OAI-SearchBot in robots.txt. That is the crawler that builds ChatGPT "
             "Search's index. GPTBot is a separate crawler used for training and can be "
             "blocked without affecting whether ChatGPT can cite you."),
            ("Does blocking GPTBot stop ChatGPT citing my site?",
             "No. GPTBot collects training data. Citation in ChatGPT Search depends on "
             "OAI-SearchBot, which is a separate user-agent and needs its own rule."),
        ],
    )



def _windows_same_app() -> str:
    """Once WINDOWS: the Windows app is the same engine and makes the same requests (licence.py names a
    machine by socket.gethostname() on every system), so the policy says so once rather than twice."""
    if not WINDOWS:
        return ""
    return ("<p>Docket for Windows is the same application and makes the same requests. Where this "
            "policy says Mac, read the Windows PC you run it on.</p>\n")


def _pixel_history() -> str:
    """The dated line that says the advertising pixel is gone (git ceb00c24a, 2026-11-06). verify_pixel.py refuses the words
    'Meta pixel' here while the build carries none, so it says 'Meta's advertising pixel'."""
    return (f"<p><strong>No advertising pixel.</strong> Until {_human_date('2026-11-06')} every page here also loaded "
            "Meta&rsquo;s advertising pixel, a script loaded from Facebook&rsquo;s servers, which set a cookie named "
            "<code>_fbp</code> and told Meta that a page was viewed; the thank-you page also told Meta that a purchase had "
            "completed. All of it has been removed. A browser that visited before may still hold an old <code>_fbp</code> "
            "cookie until it expires; nothing on this site sets or reads it now.</p>")


def _agency_form_privacy() -> str:
    """The agency batch-edition interest form on /for/agencies/ (a page test, 24 Nov 2026)."""
    return ("<p>The agencies page has a one-field form, written into the page itself, for agencies who would like to "
            "hear if a batch edition is ever built. It makes no request unless you type an address and press the "
            "button; then it sends that address, and the name of that list, to "
            "<code>kerr-subscribe.kerrco.workers.dev</code>, a server we run. It stores nothing in your browser. "
            "We use the address once, to write to you the day the edition is ready, and for nothing else. If it is "
            "never built, we write nothing and delete the list. To be removed sooner, <a href=\"/contact/\">ask</a>.</p>")


def _windows_form_privacy() -> str:
    """The Windows waiting-list form, while there is one; afterwards what became of the addresses."""
    if WINDOWS:
        return ("<p>Until Docket for Windows was released, a form for visitors on Windows was written "
                "into this site's front page, download page and pricing page. It sent an address only "
                "when one was typed and the button pressed, to <code>kerr-subscribe.kerrco.workers.dev</code>, "
                "a server we run. The form is gone. The addresses it collected are used once, to say "
                "Docket for Windows is ready, and for nothing else.</p>")
    return ("<p>A form for visitors on Windows is written into this site's own pages, on the front page, the\n"
            "download page and the pricing page, rather than loaded from anywhere. It is shown only if your browser\n"
            "says it is running on Windows, and to nobody else. It makes no request unless you type an address and\n"
            "press the button; then it sends that address, and the name of this site's Windows list, to\n"
            "<code>kerr-subscribe.kerrco.workers.dev</code>, a server we run. It stores nothing in your browser. We\n"
            "use the address once, to write to you the day Docket for Windows is ready, and for nothing else.</p>")

#: The day the example card's audit was run (docket-app scripts/shot_score_card.mjs against the company site); the caption states it.
_CARD_DAY = _dt.date(2026, 11, 9)


def score_card() -> Path:
    """What a Docket score card is. The card the free version saves (docket-app ui/src/scorecard.js) prints this page's short
    address, docketseo.app/score-card, as its foot: a picture cannot carry a tracked link, so the visits to this page are the
    count of people the cards send. Matthew, 2026-11-05: "Yes, add the free score card" (relayed by the CEO)."""
    body = f"""
<p class="lede">A Docket score card is one picture that sums up an SEO audit of a website: the site's score, and how many
problems each area of the audit found. The free version of Docket makes one for any site you audit.</p>

<figure class="shot">
  <img src="/assets/score-card-example.webp" width="1200" height="630" loading="lazy" decoding="async"
       alt="A Docket score card for one of our own sites: score {_FREE_RUN['score']}, grade {_FREE_RUN['grade']}, {_FREE_RUN['problems']} problems found, {_FREE_RUN['pages']} pages checked, and the number of problems in each of the {N_LANES} areas, with the words Audited with Docket and a short link to the score card page at the foot.">
  <figcaption>A score card for kerrandcompanyholdings.com, the company site, from a real audit on {_CARD_DAY.day} {_CARD_DAY.strftime('%B %Y')}.
  It is the picture the app saves, not a mockup.</figcaption>
</figure>

<h2>What is on it</h2>
<ul>
<li>The site's name and address.</li>
<li>The score, out of 100, and its grade.</li>
<li>How many pages Docket checked, and the date.</li>
<li>Each of the {N_LANES} areas of the audit, with how many problems it found.</li>
</ul>
<p>That is all. It does not say what the problems are, which pages have them or how to fix them. Whoever makes the card
decides what else to share.</p>

<h2>How to read it</h2>
<p>Start with the grade, then the areas. An area with no problems is one where every check that applies to the site passed.
An area with a few is where the work is, and the count tells you how big the job is before you open anything. Two sites with
the same score can have very different cards: one with a single area full of problems, one with a small problem in every area.
The card is a summary for the people who need the number. The person who will fix the site needs the full report.</p>

<h2>Where the score comes from</h2>
<p>Docket crawls the site and runs {N_CHECKS} checks across the {N_LANES} areas, from indexing and page titles to speed,
structured data, security, local search and AI search visibility. The score is for the pages it crawled. What each check
looks at is on <a href="/learn/what-docket-checks/">the page that lists them</a>.</p>

<h2>Make your own</h2>
<p><a href="/download/">Download Docket</a> for a Mac or a 64-bit Windows PC, type a site's address and run the audit. When it
finishes, press <strong>Save score card</strong>. The audit runs on your own computer and there is no account to create.</p>

<h2>If someone sent you one</h2>
<p>They ran Docket on a site and sent you the picture. You can run the same audit on your own site in a few minutes and see
where it stands.</p>
"""
    return render(
        cat="score-card", slug="",
        title="The Docket score card: one picture of an SEO audit",
        desc="A score card is a one-picture summary of a Docket audit: the site, its score and how many problems "
             "each area has. What is on it, and how to make your own.",
        h1="The Docket score card",
        crumb='<a href="/">Docket</a> / Score card',
        body=with_next_step(body, "page-score-card"),
        faq=[
            ("Does the card say what is wrong with the site?",
             "No. It says how many problems each area found, and nothing about what they are, which pages have them or how to fix "
             "them. A card is safe to post or send: whoever reads it learns the score and where the work is, not the details."),
            ("Does saving a card send anything anywhere?",
             "No. The app draws the card on your own computer and saves it where you choose. Nothing about the audit or the card "
             "is sent to us or to anyone else. The only address on it is ours, at the foot."),
            ("Can I put my own logo on it?",
             "Not on the card. Agencies who want their own name on what a client sees use the white-label reports in the full "
             "version of Docket, which carry the agency's name and logo and no mention of Docket."),
            ("Why is the score not 100?",
             "The score is the weighted result of the checks that apply to the site, so a site with a few small problems in a few "
             "areas scores in the nineties, and one with a blocked homepage scores far lower. The grade is the letter for that score."),
        ],
        published="2026-11-06",
        modified="2026-11-06",
        schema_type="WebPage",
    )


def _privacy_after_the_sale(body: str) -> str:
    """The sale bar's script (founding.js) is not built once the sale is over (render.FOUNDING_MOUNT), so the privacy page
    stops describing it and the count of third-party scripts follows (found by the 3 December price-flip review: the page said
    "four" while the built site loaded three, and verify_privacy_scripts failed AFTER the push)."""
    body, removed = _re.subn(r"<p>The third is the sale bar across the top.*?</p>\n", "", body, flags=_re.S)
    assert removed == 1, "the sale bar paragraph moved: update _privacy_after_the_sale"
    for old, new in (("runs four third-party scripts", "runs three third-party scripts"),
                     ("The fourth is on every page", "The third is on every page")):
        assert body.count(old) == 1, old
        body = body.replace(old, new)
    return body


def privacy() -> Path:
    body = """
<p>Docket is desktop software that runs on your Mac or Windows PC. This policy covers both the application
and this website.</p>
<!-- windows-same-app -->

<h2>The application</h2>
<p>Nothing about the sites you audit reaches us, Kerr &amp; Company: the crawl and the report
stay on your computer. The requests that do leave it are listed below with who receives each one,
and the ones that come to us are anonymous app counts, requests for the public update, price and knowledge files on this
website and, on a copy with no license, a question to an offer server we run. What our payment
provider receives on our behalf is your license key and a name for each Mac you activate it on.
There is no account or crash reporting. The license key is checked with our
payment provider when you activate it and about once a day after that.</p>
<p>An earlier version of this policy said the only network requests the app makes are to the
website you ask it to audit, and the next one named three kinds of destination. Neither was
accurate, and a privacy policy is the last document that should be approximately true. This is
every request the shipped app makes, read from its code, starting with the ones it makes
unless you switch them off.</p>

<h3>What it does by default</h3>
<ul>
<li><strong>The license check, to Dodo Payments.</strong> Dodo handles our checkout and issues
the license keys. When you activate Docket, the app sends Dodo your license key and a name for
that activation: <code>Docket @</code> followed by the computer's hostname: on a Mac, the network name
macOS usually builds from the computer's name; on Windows, the computer name. After that it sends the key with that activation's
id about once a day, when the app opens or an audit starts, and again if you deactivate. None
of these requests carries anything about your audits, and no switch turns them off.</li>
<li><strong>The update check, to this website.</strong> When the app opens, and every thirty
minutes while it stays open, it asks <code>docketseo.app/updater.json</code> whether a newer
version exists; <code>Check for Updates…</code> in the Docket menu asks on demand. It sends
nothing but the request for that file. If you accept an update, the new build is downloaded
from this site's releases on GitHub, and nothing installs without you saying yes. No switch
turns the check off.</li>
<li><strong>The offer, to this website and to our offer server.</strong> Only on a copy with no
license key, and only while its activation screen is open, the app asks
<code>docketseo.app/offer.json</code> whether a sale is open, and asks
<code>kerr-lead-agent.kerrco.workers.dev</code>, a server we run, whether the sale is still
open, sending only this site&rsquo;s name. That is how it avoids showing an offer that has ended.
Nothing else is sent. With &ldquo;Keep it private&rdquo; ticked in the crawl settings it asks
neither, and shows the list price alone. Buy opens our buy page in your browser.</li>
<li><strong>Google PageSpeed Insights, for Core Web Vitals.</strong> The addresses of up to five
of your shallowest pages, homepage first, each sent to Google's PageSpeed Insights API, which
then measures that page. It works without an API key, and the desktop app never sends one.</li>
<li><strong>DNS, for email deliverability.</strong> The mail domains of the addresses your pages
publish, leaving out free providers such as Gmail. Docket looks up their mail-server (MX) and
address records, asking your computer's own DNS servers first and Cloudflare's and Google's public
resolvers if those do not answer. Where a domain has no MX record, it also opens a connection to
port 25 on that domain's server to see whether anything is listening, and closes it without
sending a message.</li>
<li><strong>Google's autocomplete, for topic suggestions.</strong> The topic you type in
&ldquo;What is this site about?&rdquo; or, if you leave it empty, up to three words that recur
in the titles, headings and descriptions of at least a quarter of your pages, leaving out the
site's own name unless nothing else recurs. Each is sent to Google's public autocomplete on its
own and with question and buying phrases added, such as &ldquo;how to&rdquo; and
&ldquo;cost&rdquo;. If you type nothing and no word recurs, nothing is sent.</li>
<li><strong>This website, for the knowledge file.</strong> The knowledge refresh fetches
<code>docketseo.app/data/knowledge.json</code>: the current AI crawler list, Core Web Vitals
thresholds and ranking notes. It is a plain request for one public file. Its user-agent says
Docket, and it carries nothing about you or what you are auditing.</li>
<li><strong>The site you asked it to audit.</strong> The crawl itself, from your machine,
naming itself as Docket, and the edge-access checks, which request your homepage again as
Docket and once as each of <!-- edge-probes -->, naming Docket in each, to see what your
server tells them.</li>
<li><strong>Other sites your pages point to.</strong> Docket checks that a sample of your links
to other sites still work, and that the share images your pages name load, with a request to
each address and a second if the first fails. It fetches the stylesheets your pages link,
including ones served from other hosts. And it renders a small sample of your pages in
<!-- render-engine -->,
which runs their scripts the way a browser would, so whatever those pages
load, such as analytics or advertising pixels, is requested too.</li>
</ul>

<h3>What turns each off</h3>
<p>The offline switch turns off five of these together: PageSpeed Insights, the deliverability
lookups, topic suggestions, the knowledge refresh and the edge-access checks. In the app it is
the box labelled &ldquo;Keep it private: only contact this site&rdquo;, and on the
command line it is <code>--offline</code>. It also keeps stylesheet fetches to the site you
audit. It does not turn off the license check, the update check, the link check or rendering.
Unticking &ldquo;Also check that links to other sites still work&rdquo; in the app, or
<code>--no-link-check</code>, turns off the link check, and rendering can be turned off only on
the command line, with <code>--render 0</code>. There is no separate switch for each of the
five: the offline switch is the one control. These runs ignore it, and always make the five
checks and render pages as usual: re-audits of the sites you save, whether on their schedule,
which runs only while Docket is open, or from &ldquo;Check now&rdquo;; <code>docket diff</code>;
and <code>docket logs --url</code>.</p>

<h3>What it does only when you ask</h3>
<ul>
<li><code>docket backlinks</code> and <code>docket attack</code> read Common Crawl's public link
graph from commoncrawl.org. Each download reads a public file from its beginning rather than
asking for your domain, so the request does not name the domain you are asking about.
<code>--referring</code> streams larger files the same way, and <code>--no-authority</code>
skips it in <code>docket attack</code>.</li>
<li><code>docket attack --demand</code> sends the phrase you give, or one Docket reads off the
site, to Google's autocomplete in the same way as topic suggestions.</li>
<li><code>docket logs --verify</code> looks up each address in your log file that claims to be
Googlebot in DNS, to confirm it is Google's.</li>
<li><code>--psi-key</code> on the command line sends your own PageSpeed Insights key to Google
with those requests.</li>
<li>An AI assistant you connect with <code>docket mcp</code> runs audits that make the same
requests as any other, and it can ask for offline mode.</li>
</ul>
<p>Audit results, your saved-site list and any crash reports are stored on your machine in
<code>~/.docket/</code> as plain JSON files. They are never transmitted. Deleting that folder
removes them permanently.</p>

<h2>What the app tells us, anonymously</h2>
<p>The app sends one count at each of these three moments:</p>
<ul>
<li><code>first_opened</code>: the first time the app is opened.</li>
<li><code>first_audit_finished</code>: the first time an audit finishes.</li>
<li><code>free_limit</code>: the first time the free version reaches its limit and shows the Buy panel.</li>
</ul>
<p>Each is sent once per copy and per event. Each sends only the event name, the app version
and the kind of computer: Mac, Windows or Linux. It is a single HTTPS GET, like a page request,
to <code>mcp.docketseo.app/app-event</code>, with a User-Agent header, no cookie and no body.</p>
<p>These counts never send any web address or the site you audit, results or reports, your license key,
any ID or name, or anything from your files. Like any page request, the receiving server sees your
internet address for the moment it answers. We store only a daily tally per event, version and system,
never who. We do not store the internet address or User-Agent with the counts.</p>
<p>Nothing is sent for these counts by source builds or by the engine's offline mode, and an audit run with
&ldquo;Keep it private: only contact this site&rdquo; switched on sends no count when it finishes. The first count,
<code>first_opened</code>, goes out the first time the app starts, before there is a chance to choose. To turn all
three counts off, set the environment variable <code>DOCKET_NO_COUNTS=1</code>, or create an empty file named
<code>no-counts</code> in the <code>.docket</code> folder in your home folder, before you first open the app.</p>

<h2>This website</h2>
<p>This site is static and runs four third-party scripts. The first is
<a href="https://plausible.io/privacy-focused-web-analytics">Plausible</a>, an open-source tool that counts page
views. We run it ourselves: Kerr &amp; Company hosts it on its own server in the United States, at
<code>stats.kerrandcompanyholdings.com</code>. Plausible states that it uses no cookies, collects no personal
data and does not track visitors across sites. Nothing about your audits reaches it.
Audits run on your computer and this website never sees them. Standard server logs may record IP
addresses and requested URLs, which are used only to keep the site running.</p>
<p>The second is the chat assistant in the corner of the page, which answers questions about
Docket. Its script is loaded from <code>kerr-lead-agent.kerrco.workers.dev</code>, a server we
run. The assistant stores nothing in your browser (no cookie of its own, no local
storage, no session storage), and it reads nothing about your device. It draws itself in
an isolated shadow root, so it cannot see or change the rest of the page. If you type a question
into it, that question is sent to that server so it can be answered; if you never open it,
nothing is sent. It knows only published facts about Docket, and the price it quotes comes from
the payment provider rather than from this page, so it cannot quote you a price the checkout
will not honor.</p>
<p>The third is the sale bar across the top of every page except the page shown after a
purchase, loaded from <code>kerr-lead-agent.kerrco.workers.dev</code>, the same server as the
assistant. When the page loads it asks that server whether the offer is still open, and the only
thing it sends is this site's name. If you close the bar, the time you closed it is kept in your
browser's local storage so the bar stays away for seven days; nothing else is stored and it sets
no cookie. It draws itself in an isolated shadow root, like the assistant.</p>
<p>The fourth is on every page: a small script loaded from
<code>kerr-affiliate-hub.kerrco.workers.dev</code>, a server we run, which is where our Download and
Buy links point. It does three things. When you click a Download or Buy link, it marks the click as made
by a person, because a crawler that only follows the address never makes a click, so we can count people
apart from crawlers. If you arrive through an affiliate or partner link, with an id such as
<code>ref</code> or <code>via</code> in the address, it keeps that id in this site's local storage for
thirty days and adds it to the Buy link, so the person who recommended Docket is credited if you buy; it
sets no cookie. It also keeps the landing word, such as <code>producthunt</code>, from the same short list
as below, in local storage for thirty days and adds it to Download and Buy links. It
sends nothing itself. The server it points at counts downloads and Buy clicks per day, per page tag and
country, and whether the click looked like a person; it stores no IP address and no user agent. If a
content blocker stops the script, the links still work.</p>
<!-- pixel-history -->
<!-- windows-form-privacy -->
<p>One more thing runs here, written into this site's own pages rather than loaded from
anywhere. If you arrive from a link that says where it was shared, such as
<code>?ref=producthunt</code>, <code>via</code> or <code>utm_source</code>, from a fixed list of names, such as
Product Hunt, Hacker News, Reddit, Claude, ChatGPT, a
newsletter and the like. The page keeps that one word in your browser's session storage for this visit and
adds it to its Download and Buy links, so we can count how many downloads came from a launch. It is
never an affiliate id, nothing else is stored, and it is gone when you close the tab. Arrive any
other way and it does nothing at all.</p>
<p>These paragraphs have been rewritten three times as the answer changed. They once said the
site &ldquo;sets no cookies&rdquo; and runs &ldquo;one third-party script&rdquo;; both were true
until Sled was added. The line calling Sled the only thing here that can set a cookie was true
until Meta's advertising tracker was added. The count said three until the chat assistant was added, and the description on this page still said three after the body said four. Our own audit caught that, and it was corrected to five, which is when the Windows form on the front page was counted too. It said five while the front page loaded six: the sale bar was missed until a count of every script on every built page was checked against this list, and that count now runs before every deploy. It said six
until the click-counting script was added on every page. It went back to five on 2 November 2026,
when Sled was retired; affiliate credit is kept by the click-counting script, without a cookie. It
went to four four days later, when Meta's advertising tracker was removed: it sent every visit
here to Meta and set a cookie to do it. This
paragraph is the reason that was noticed: each correction is made above rather than quietly
deleted. A privacy page that enumerates what a site does not do is only worth reading if the
enumeration stays complete.</p>
<p><strong>Changed 7 November 2026.</strong> From late August 2026 until 7 November 2026, when someone bought Docket,
our sales system sent Meta (Facebook) the price, the currency and a one-way coded copy of the buyer&rsquo;s email address
(a SHA-256 hash), so that Meta could count the sale for advertising. We switched it off on 7 November, and the code that
did it has been removed. Nothing about a purchase goes to Meta now.</p>
<p>If you would rather not be counted, any content blocker stops it, and nothing on this site
depends on it loading.</p>

<h2>Data you give us</h2>
<p>The <a href="/tools/">free checkers</a> send the address you type, and nothing else about you,
to <code>ai-crawler-check.kerrco.workers.dev</code>, a server we run. Nothing is sent until you press
the button. The AI crawler checker and the robots.txt tester make that server fetch the site's
robots.txt. The SEO checker, the title and meta tag checker and the JSON-LD checker make it fetch
the page at that address, read its title, meta tags, headings and structured data, and send back
only the result of the checks, not the page. The redirect checker and the HTTP header checker make
it follow the address hop by hop and send back each hop's address and status code and the final
page's headers, never its cookies. The search result preview sends nothing: it runs in your
browser.</p>
<p>The <a href="/tools/website-checker/">free website checker</a> sends the address you type, and nothing else about
you, to <code>site-check.kerrco.workers.dev</code>, a server we run, when you press the button. That server reads up
to 25 pages of the site as <code>CheckEngineBot</code> (it obeys robots.txt; see <a href="/bot/">the crawler page</a>)
and sends back only counts and example page paths, not the pages. It keeps a summary of the result for one hour so a
repeat check is quick. To keep the limits fair it also holds daily counts of checks per visitor, per site and in
total; the visitor count uses a one-way code made from your internet address and the date, never the address, and
all of it is deleted when the day ends. The checker sets no cookie and stores nothing in your browser. It runs on
Cloudflare, which hosts it.</p>
<p>The same checks are offered to AI assistants as a connector at <code>mcp.docketseo.app</code>, run by the same
server. When you ask an assistant such as Claude to use it, the assistant sends that server the tool's arguments: a
page address, or for the snippet preview a title and description. Nothing else about you or the conversation is sent.
The server fetches the page, its robots.txt or its headers, returns the result to the assistant, and keeps nothing
about the request or the site. A public file it fetches, such as robots.txt, can sit in an edge cache for up to ten minutes, and it
counts requests per connection for a minute and across all users per day, to stop floods; those counts hold no
address, page or result. The server also keeps daily counts by assistant family for conversations started,
tool calls and guide links, and by tool outcome, never an address, client name or session id. These daily counts
are kept for thirty-five days. The connector has no account and no key. The server runs on Cloudflare, which hosts it;
nobody else receives what an assistant sends it, apart from the site being checked, which sees an ordinary request
for its page. There is no saved site or conversation to delete. You can stop at any time by removing the
connector from the assistant. Questions go to <a href="mailto:support@checkengineseo.com">support@checkengineseo.com</a>.
The server names itself in each request. The checkers set no cookie and store nothing in your browser.</p>
<p>After a purchase, the page you return to asks <code>kerr-affiliate-hub.kerrco.workers.dev</code>,
a server we run, what that payment came to, sending only the payment&rsquo;s id, so our own sales
count shows what you actually paid rather than the list price. Nothing about
you is sent or returned.</p>
<p>The same page asks, once, how you found Docket. It is optional. If you tap an answer, the page sends that one
word, such as <code>google</code>, to the same server, which adds one to a daily count for that answer and the country
the request came from. Nothing else is sent or kept, nothing is stored in your browser, and nothing is sent if you
do not tap.</p>
<!-- email-privacy -->
<p>This section said &ldquo;there is no contact form and no mailing list&rdquo; until
2026-08-24. The field went live on 2026-08-18, so the denial stood for six days while addresses
were being collected. It is corrected here rather than quietly rewritten, for the reason given
two paragraphs above: an enumeration of what a site does not do is worth nothing unless it is
kept complete, and this is the enumeration failing.</p>
<p>If you open an issue on GitHub, that issue is public and GitHub's privacy policy applies to
it; we hold nothing separately.</p>

<h2>The Chrome extension</h2>
<p>Docket page check, the free Chrome extension, has its own short page: <a href="/legal/chrome-extension/">what it reads and what it sends</a>. It sends nothing to us.</p>

<h2>Changes</h2>
<p>If this policy changes, the updated version appears on this page.</p>

<h2>Contact</h2>
<p>Questions about privacy or anything else: <a href="/contact/">get in touch</a>.</p>
"""
    # The app's three retained addresses (updater, offer, knowledge) are NAMED here as plain text, not linked: this page is read by
    # people, and a link from this site to the old host fails the Quality Desk's sibling-link gate (21 Nov 2026). The addresses stay
    # in llms.txt and offer.json, where the installed apps and assistants read them.

    if not _R.FOUNDING_OPEN:
        body = _privacy_after_the_sale(body)
    body = (body.replace("<!-- pixel-history -->", _pixel_history())
            .replace("<!-- windows-form-privacy -->", _windows_form_privacy() + _agency_form_privacy())
                .replace("<!-- email-privacy -->", _email_privacy())
                .replace("<!-- windows-same-app -->\n", _windows_same_app())
                .replace("<!-- edge-probes -->", F.probe_names_html())
                .replace("<!-- render-engine -->", "WebKit on a Mac, or Microsoft&rsquo;s WebView2 (Chromium) on Windows"
                         if WINDOWS else "the WebKit engine macOS already ships"))
    return render(
        cat="legal", slug="privacy",
        title=(
            ("Privacy policy: what Docket collects and keeps private")
            if SITE_BRAND == "checkengine"
            else ("Privacy policy: what Docket collects, and what it does not")
        ),
        desc="Your audits stay on your computer. Anonymous app counts. "
             "Four third-party scripts and no advertising tracker. "
             "What each does and how to stop it.",
        h1="Privacy policy",
        crumb='<a href="/">Docket</a> / Privacy',
        body=body,
        # From git: 884a2caee, 2026-11-04 (the crawler names the edge-access check sends). Before this the page showed
        # only "Published 6 August 2026" over changes dated 2 November (Matthew's full audit, 2026-11-04, row 19).
        modified="2026-11-10",  # the dated "No advertising pixel" paragraph (Quality Desk; the CEO's 7 Nov item); was 2026-11-08
        schema_type="WebPage",
    )


def chrome_extension_privacy() -> Path:
    """What Docket page check, the free Chrome extension, reads and sends. The Chrome Web Store asks for a privacy page
    for an extension, and the claims here are the ones the extension's own tests pin (chrome-extension/ in docket-app:
    permissions activeTab and scripting only, one request, for the visited site's own /llms.txt, nothing stored)."""
    body = """
<p>Docket page check is a free Chrome extension from Kerr &amp; Company. It checks the web page you are
looking at for the SEO basics and shows the result in a small window. This page says what it can see,
what it sends and what it asks Chrome for. The privacy policy for the Docket app and for this website is
the <a href="/legal/privacy/">Docket privacy policy</a>.</p>

<h2>What it sends</h2>
<p>Nothing to us and nothing to anyone else. The checking happens inside your browser, on the page you
opened it on. There is no account, no sign-in, no analytics, no crash reporting and no advertising in
it, and it stores nothing on your computer.</p>
<p>It makes one network request. When you open it on a page, it asks that same site for its own
<code>/llms.txt</code> file, without cookies, to say whether the site has one. The request goes to the
site you are already on, as any visitor's would, and carries what any request carries, such as your IP
address and your browser's usual headers. Nothing about the page is sent anywhere.</p>

<h2>What it reads</h2>
<p>Only when you click its icon, and only the page that tab is showing: the title, the meta description,
the headings, the canonical link, the robots meta tag, structured data, Open Graph tags, the alt
attributes of images, hreflang links, and whether the site has an llms.txt. It reads them to work out the
result, and the result stays in the window until you close it. The text of the page is not copied, saved
or sent.</p>

<h2>What it asks Chrome for</h2>
<ul>
<li><strong>activeTab.</strong> Lets it look at the tab you are on, only after you click its icon. It has
no standing access to any site.</li>
<li><strong>scripting.</strong> Lets it run its checking code in that tab once you have clicked.</li>
</ul>
<p>It does not ask for access to all sites, your browsing history, your list of tabs, bookmarks, cookies
or downloads.</p>

<h2>The link to the whole-site audit</h2>
<p>The window has a link, &ldquo;Audit the whole site with Docket&rdquo;. It opens
<a href="/download/">the download page on this website</a> in a new tab when you click it, and not
before. The link carries a tag, <code>utm_source=chrome-ext</code>, so this website&rsquo;s analytics can
count that the visit came from the extension. What this website collects is in the
<a href="/legal/privacy/">privacy policy</a>.</p>

<h2>Changes</h2>
<p>If this page changes, the updated version appears here.</p>

<h2>Contact</h2>
<p>Questions about privacy or anything else: <a href="/contact/">get in touch</a>.</p>
"""
    return render(
        cat="legal", slug="chrome-extension",
        title="Privacy: Docket page check, the free Chrome extension",
        desc="The Chrome extension reads the page you are on, in your browser, and sends nothing "
             "anywhere. What it reads, what it asks Chrome for, and the request it makes.",
        h1="Docket page check: privacy",
        crumb='<a href="/">Docket</a> / <a href="/legal/privacy/">Privacy</a> / Chrome extension',
        body=body,
        published="2026-11-06",
        modified="2026-11-06",
        schema_type="WebPage",
    )


def terms() -> Path:
    """Terms of use, including the commercial terms of the sale.

    DRAFT, NOT REVIEWED BY A LAWYER. The product facts in it were read out of
    docket-app and out of this repository; the legal shape of it has had no
    professional eye on it, and the tax section is an open question rather than
    an answer.

    Before this rewrite the page described a free download and nothing else.
    A grep of the built file returned zero occurrences of refund, cancel,
    payment, VAT, tax, consumer, governing law, jurisdiction and termination,
    on the terms page of a product with a price on eleven other pages of the
    same site.

    The liability clause was one sentence excluding everything. That is
    unenforceable against a consumer almost everywhere it would be read, and an
    exclusion a court strikes out protects nobody, so it is now a cap at the
    amount paid with the usual carve-outs, which is both smaller and likely to
    survive.
    """
    if BETA_FREE:
        price_para = f"""
<p><strong>Today the price is nothing.</strong> {RELEASE} is a free beta. It downloads without
payment, it does not expire, and this site has no checkout, so no sale has taken place and the
commercial sections below describe terms that take effect when one can.</p>
<p>{_R.price_sentence()} Priced in US dollars. Not a subscription: there is no
renewal date and nothing to cancel, because nothing recurs. One license covers up to three
machines.</p>"""
    else:
        price_para = f"""
<p>{_R.price_sentence()}
Not a subscription: there is no renewal date and nothing to cancel, because nothing recurs.</p>
<p><strong>One license covers {F.licence_covers()}.</strong>
Activating Docket on a computer uses one of them; deactivate one to move it to another. The
limit is enforced by the payment provider, so an activation past it is refused.
If a Mac or PC is lost or dies before you deactivate it, email <a href="mailto:{SUPPORT_EMAIL}">{SUPPORT_EMAIL}</a>
and we release the seat.
This page said &ldquo;no seat count&rdquo; until 2026-08-23, which was wrong from the moment the
product was configured with a limit of three: the terms promised something the software
did not do. If you need more than three, ask and it will be sorted out.</p>"""

    # Same escape as on the refunds page, and the same reason.
    seller = SELLER.replace("&", "&amp;")
    # The Linux tarball is promised only when the release actually carries one.
    # The download page described one in detail for seven releases during which
    # none was published; a terms page is a worse place to repeat that.
    linux_clause = (", plus a Linux command-line tarball"
                    if LINUX_NAME else "")

    tax_para = f"""
<p>Prices are shown in US dollars. Whether sales tax or VAT is added at checkout, and which
party is responsible for remitting it, depends on {PROCESSOR or 'the payment processor'} and on
where you are buying from. That is not settled yet and this paragraph will say which it is
before a checkout opens, rather than leaving you to discover it on the payment
screen.</p>""" if not PROCESSOR else f"""
<p>Prices are shown in US dollars. {PROCESSOR}, as merchant of record, calculates any sales
tax or VAT due and shows it at checkout, before you pay.</p>"""

    body = f"""
<p>By downloading or using Docket you agree to these terms. If you buy a license, the sections
on price, delivery and refunds are part of that agreement.</p>

<h2>Who you are dealing with</h2>
<p>Docket is published by {seller}, of {seller_address()}, which licenses the software to you.
The software is written by Matthew Kerr. Licenses are sold through {PROCESSOR}, the reseller and
merchant of record for each sale. Correspondence about the software goes through
<a href="/contact/">the channels on the contact page</a>.</p>

<h2>What it costs</h2>
{price_para}
<p>One purchase covers you, the person or company that paid, on
{F.licence_covers()}: deactivate one to move it. You may audit any number of
websites with it, including on behalf of clients, and you may charge those clients for the work.
There is no per-seat price and no crawl allowance.</p>

<h2>What you may not do with it</h2>
<p>Do not resell, sublicense or redistribute the application itself, and do not offer it as a
hosted service to people who have not bought it. Reports it produces are yours: send them,
rebrand the CSV and JSON exports, bill for them.</p>

<h2>Delivery</h2>
<p>Delivery is a download. Docket ships as a notarized macOS disk image of {DMG_SIZE} from
<a href="https://github.com/mattkerr09/docket-site/releases">the releases page</a>{(f", a Windows installer of {WIN_SETUP_SIZE}" if WINDOWS else "")}{linux_clause}.
There is nothing to post. The license key arrives by email with your receipt,
which is the one thing worth waiting for. This sentence used to say there was no
activation email at all, and licensing made that false.</p>
<p>Two consequences of how this is sold, both stated because a buyer will meet them. The
download link is public, so payment is not the thing that makes the file reachable. What payment
buys is the license key that shows the full report and fix plan. And updates are published to every copy: while Docket
is on version 1.x, upgrades cost nothing and install through the app's own updater. Whether a
future 2.0 is a paid upgrade has not been decided; if it ever is, the copy you paid for keeps
working.</p>

<h2>Refunds</h2>
<p>Thirty days, no conditions. The full policy, including how to ask and what happens to your
copy afterwards, is on <a href="/legal/refunds/">the refund page</a> and forms part of these
terms.</p>

<h2>Tax</h2>
{tax_para}

<h2>Responsible use</h2>
<p>Docket crawls websites. You are responsible for the sites you point it at. Its defaults are
deliberately gentle: requests are rate-limited, it honors <code>robots.txt</code> unless you
turn that off, and it backs off when a server signals it is being asked for too much. Please do
not raise those limits on sites you do not own or have permission to crawl.</p>

<h2>No warranty</h2>
<p>Docket is provided as is. It reports what it can observe in the HTML and HTTP responses a
site returns. It cannot guarantee rankings, traffic or any commercial outcome, and its findings
are advice rather than a certification. Search engines change their behavior without notice.</p>
<p>The scope page in every report lists what was and was not measured. Please read it before
relying on an audit for a decision that matters.</p>

<h2>Liability</h2>
<p>If you are a consumer, nothing in these terms removes or reduces a right you have under the
law where you live, and the rest of this section applies only as far as that law allows.</p>
<p>Subject to that, and to the extent the law permits: the total liability of {seller}, as licensor of the software, arising
out of Docket or these terms is limited to the amount you paid for the license, and neither
lost traffic, lost revenue, lost rankings, lost profits nor loss of data is recoverable.
Liability for fraud, for fraudulent misrepresentation, and for death or personal injury caused
by negligence is not excluded, because it cannot be.</p>

<h2>Ending the license</h2>
<p>Your license ends if you take a refund (on the day it is issued) or if you break these
terms in a way you do not put right after being asked. In either case, delete the application.
Your license key stops validating in either case, and the application goes back to the free
version (the score and every problem by name, with only the top problem's fix) within about a day of that: the check is daily, and a revoked key is refused immediately
rather than being given the offline grace period. Deleting the application is still asked of
you, but it is no longer the only thing standing between a cancelled license and continued
use.</p>
<p>Your audit history in <code>~/.docket/</code> is yours in every case. It was never uploaded,
so there is nothing on our side to delete or withhold.</p>

<h2>Governing law</h2>
<p>These terms are governed by the law of {GOVERNING_LAW}, and any dispute goes to the courts
located there. If you are a consumer resident somewhere else, this does not deprive you of the
protection of any mandatory consumer law of the country you live in, or of the right to bring a
claim in your local courts where that law gives you one.</p>

<h2>Changes to these terms</h2>
<p>The version in force for a purchase is the one published on the day it was made. Changes
appear on this page and apply from the day they appear, not before.</p>

<h2>Contact</h2>
<p><a href="/contact/">Get in touch</a></p>
"""
    return render(
        cat="legal", slug="terms",
        title="Terms of use for Docket and docketseo.app",
        desc=("License, price, delivery, refunds, liability and governing law. Plus "
              "responsible crawling and the limits of what an audit can promise."),
        h1="Terms of use",
        crumb='<a href="/">Docket</a> / Terms',
        body=body,
        modified="2026-11-24",  # seller and Dodo merchant-of-record wording, tax line, Windows delivery, launch-price sentence (CEO 2026-11-09); was 2026-11-04: from git 82f9687e6, one licence covers up to 3 computers (audit row 19: read 08-11)
        schema_type="WebPage",
    )


def refunds() -> Path:
    """The refund and cancellation policy.

    DRAFT, NOT REVIEWED BY A LAWYER. Every fact in it was read out of this
    repository or out of docket-app rather than taken from a template, but that
    makes it accurate about the product, not compliant. It needs a lawyer's eye
    on the consumer-law paragraph in particular before it is published.

    Written because the page did not exist. `lint.py` has carried the sentence
    "a refund policy should be as short as it can be while staying complete"
    since legal pages were exempted from the word floor. The exemption was
    written for a page nobody had built, which is how a gap survives a year of
    linting.

    Three things in here are unusual and all three are deliberate:

    * **The window is derived, not chosen.** Thirty days is four runs of the
      default weekly cadence in `store.CADENCES`, which is the shortest span
      over which the monitoring feature can demonstrate the thing it is sold
      for. A fourteen-day window would expire before the product had shown its
      own headline capability.
    * **It states that the copy keeps working after a refund.** There is no
      license server (`home.py`, `pages.py` and `about.py` all promise there is
      not), so no revocation is possible. A policy that implied otherwise would
      be describing software that does not exist.
    * **It carries no conditions.** Anonymous app counts identify no copy, so "unused",
      "fewer than N audits" and "within reason" are all unverifiable. A
      condition the seller cannot check is one applied by mood.
    """
    if PROCESSOR:
        processor_name = PROCESSOR
        processor_ref = f"<strong>{PROCESSOR}</strong>"
    else:
        processor_name = "the payment processor"
        processor_ref = "the payment processor"

    reg_no = f", company number {SELLER_REG_NO}" if SELLER_REG_NO else ""
    # The legal name has an ampersand in it. SELLER stays plain text because it
    # is a name, not markup; the escape happens where it is written into HTML.
    seller = SELLER.replace("&", "&amp;")

    if BETA_FREE:
        beta = f"""
<div class="callout">
<div class="callout-title">There is nothing to refund today</div>
<p>{RELEASE} is free. It downloads without payment, it keeps working, and this site has no
checkout to pay through. This policy is published before there is a transaction behind it
because the {PRICE_COMPACT} is already written on this site, and a price with no refund terms
beside it is half a sentence.</p>
<p>If you have paid money for a copy of Docket, it did not reach us. Say so on
<a href="{ISSUES}">the issue tracker</a> and where it went will be written up in public.</p>
</div>"""
    else:
        beta = ""

    if BILLING_EMAIL:
        channel = f"""
<p>Refund requests go to <a href="mailto:{BILLING_EMAIL}">{BILLING_EMAIL}</a>, or as a reply to
the receipt {processor_name} sends you. Either arrives.</p>"""
    else:
        channel = f"""
<p>Reply to the receipt {processor_name} sends when you buy. That message comes from an address
that accepts replies and it quotes the order reference, which is the one detail needed to find
a payment.</p>

<p>There is no billing address at <code>docketseo.app</code> yet, and the reason is worth having
rather than hiding. Mail to a domain with no MX record does not bounce back to us: it bounces
to you, silently, and we never learn you wrote.
<a href="/learn/dead-contact-address/">That already happened here once</a>, to
<code>hello@docketseo.app</code>, on every page of this site. A build check now resolves the
MX of any address this site prints and refuses to publish one that cannot receive mail. It is
why you are not reading an invented address on this page.</p>

<p>What has changed since that was written: <code data-brand-history>docketseo.app</code> now publishes an MX
record and does accept mail. So the original obstacle is gone, and only a smaller one is left.
Delivery to the domain is not the same as a mailbox existing behind a particular name, and the
address we intend to publish has not yet had a real message sent to it and read. The moment it
has, it goes on this page. We would rather show you this sentence than an address nobody has
tested.</p>"""

    body = f"""
<p class="lede">Thirty days from the date of purchase, no conditions and no questions asked, on
any paid copy of Docket. What follows is how to ask, what happens to the copy on your computer
afterwards, and why the window is thirty days rather than a number picked because it sounded
generous.</p>
{beta}
<h2>The policy</h2>

<p>Ask within 30 days of the date on your receipt and the full purchase price goes back to the
payment method it came from, along with any tax charged on top of it. Docket is sold as one
item at one price, so there is no partial refund to calculate and none is offered.</p>

<p>You do not have to have stopped using it, give a reason, or send evidence of anything.</p>

<h2>Why thirty days</h2>

<p>Three reasons, and each is a fact about this product rather than a convention:</p>

<ul>
<li><strong>The free version shows everything that's wrong, and fixes the worst of it.</strong> It gives the score
and every problem by name, worst first, with the top problem in full and its fix, so the other fixes, the fix plan and
the markup come after the money does. Thirty days with no conditions is what makes that fair: run it on your own sites and your clients', and if it is
not worth the price to you, ask for it back.</li>
<li><strong>Monitoring needs weeks to say anything.</strong> The default re-audit cadence is
weekly, and the thing being sold (what changed on your site since last time) is empty on the
first run and thin on the second. Thirty days is four of them. A fourteen-day window would end
before the feature had demonstrated itself, which would make it a policy that quietly excluded
the reason some people bought.</li>
<li><strong>It can be honored by one person.</strong> Issuing a refund is one action in
the dashboard at {processor_ref}. Nothing has to be reclaimed, deactivated, closed or
chased, so the length of the window costs nothing but the money.</li>
</ul>

<h2>How to ask</h2>
{channel}
<p>Please do not open a GitHub issue about a refund. The tracker is the contact channel for
everything else here and it is deliberately public, which is right for a wrong finding and
wrong for a payment: a refund request carries your name, an order reference and sometimes the
reason you are unhappy, and none of the three belong on a page anyone can read.</p>

<h2>What happens to your copy</h2>

<p>It goes back to the free version. Taking a refund revokes the license key that came with your
purchase, and Docket re-checks that key about once a day, so within roughly a day of the refund
being issued, the copy on your computer goes back to the free version: the score and every problem by name, with only the top problem's fix. A revoked key is refused immediately and is not
given the offline grace period that a merely-unreachable license server would allow.</p>

<p>This changed when Docket became a licensed product in August 2026. Before that it had no
license server at all and a
refunded copy kept working indefinitely; that is no longer true, and it would be worse to leave
the old promise standing than to say so plainly. Your audit history is untouched either way: see
below.</p>

<p>What is asked is that you delete the application and stop using it. What that rests on is
that you will. The license granted by <a href="/legal/terms/">the terms of use</a> ends the day
the refund is issued; the enforcement of it is a sentence rather than a switch, and pretending
otherwise would describe software that was not built.</p>

<p>Your audit history is yours and stays yours. It lives on your machine in
<code>~/.docket/</code> as plain JSON: <code>sites.json</code> for the watchlist and
<code>history/</code> for the snapshots. Nothing there was ever uploaded, so nothing there is
deleted from our side, because there is no our side. Removing that folder removes it.</p>

<h2>Conditions that are deliberately absent</h2>

<p>None of these will be asked, because none of them could be checked. Docket has no account.
Its anonymous counts identify no copy and contain no audit result. The license key ties a payment to the Macs it is activated on and to nothing
else, so the seller has no way to know:</p>

<ul>
<li>how many sites you audited;</li>
<li>how many PDF or CSV reports you exported, or who you sent them to;</li>
<li>whether you are asking for the first time or the fourth.</li>
</ul>

<p>A refund policy conditioned on facts the seller cannot verify is one applied by mood, and
that is worse than having no condition at all. So there are none, and this paragraph exists so
that the absence reads as a decision rather than an oversight.</p>

<p>One correction to make in the same breath, because a page claiming perfect ignorance would
be exactly the sort of claim this tool exists to check. Docket makes two requests of its own
accord. It checks the license key with our payment provider when you activate it and about
once a day after that, which is how a refund reaches the copy on your computer. And when it opens,
and every thirty minutes while it stays open, it asks <code>docketseo.app/updater.json</code>
whether a newer build exists, and stays silent if there is none or there is no network. That
file is static and served by GitHub Pages. The log behind it records an address and a time,
the way any page fetch does, and it carries no identifier that could be matched against an
order, but it is named here rather than left out.</p>

<h2>When the money arrives</h2>

<p>The refund is issued to the original payment method, because that is what card rules
require and it is also the only route that reliably works. How long it takes to appear on your
statement sits between {processor_name} and your bank, and neither answers to us. No
number of days is promised here for the same reason no response time is promised on
<a href="/contact/">the contact page</a>: an invented figure is worse than an admitted
unknown.</p>

<h2>Chargebacks</h2>

<p>A chargeback and a refund move the same money in the same direction. Ask first: it is
faster for you, and a disputed charge is answered with the same refund plus a copy of this
page, several weeks later, after a fee. If a refund has been asked for and not answered, raise
the chargeback; that is what the mechanism is for.</p>

<h2>If you are buying from outside the United States</h2>

<p>Consumer law where you live may give you rights this policy cannot shorten, and nothing on
this page attempts to. In the UK and across the EU a distance sale of digital content carries a
14-day right to cancel, and a seller is allowed to ask you to give it up in exchange for an
immediate download. Docket does not ask you to give it up. The 30 days above are longer and
carry fewer conditions, so the waiver would buy the buyer nothing and cost the seller a
paragraph of small print.</p>

<h2>Changes to this page</h2>

<p>The version of this policy in force for a purchase is the one published on the day the
purchase was made. If it changes, the new version appears here and applies from that day
forward, not backwards.</p>

<h2>Who you are paying</h2>

<p>Licenses are sold through {processor_ref}, the reseller and merchant of record for the sale.
{seller}{reg_no}, of {seller_address()}, publishes Docket. To ask for a refund, write to us as described
above and we issue it through {processor_name}; support at {processor_name} can also help with a payment or
a receipt. The terms of the sale, including the governing law, are on
<a href="/legal/terms/">the terms of use page</a>.</p>
"""
    return render(
        cat="legal", slug="refunds",
        title="Refund policy: 30 days, no conditions",
        desc=("Thirty days from purchase, no conditions. Docket collects no usage data it "
              "could condition one on. How to ask, and what happens to your copy after."),
        h1="Refund and cancellation policy",
        crumb='<a href="/">Docket</a> / Refunds',
        body=body,
        published="2026-08-11",
        modified="2026-11-24",  # who you are paying: Dodo merchant of record and the publisher (CEO 2026-11-09); was 2026-11-02: the price it quotes became $59 (render.PRICE); audit row 19
        schema_type="WebPage",
    )


BUILDERS = [download, for_hub, for_agencies, for_developers, for_ecommerce,
            for_local, for_saas, howto_hub,
            howto_ai_access,
            score_card, privacy, chrome_extension_privacy, terms, refunds]


def build_all() -> list[Path]:
    return [b() for b in BUILDERS]


if __name__ == "__main__":
    for p in build_all():
        print(p)
