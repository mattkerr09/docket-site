#!/usr/bin/env python3
"""About and Contact.

Docket audited docketseo.app and raised content.missing_trust_pages: no About, no
Contact. The check is right, and it is the one finding on our own site that a
buyer would care about more than any technical one. A tool that charges $149
and never says who wrote it is asking for trust it has not offered.

Writing the Contact page turned up something worse than the missing page. The
footer on all 25 pages advertised hello@docketseo.app, and docketseo.app has no
MX record. Under RFC 5321 §5.1 a sender with no MX falls back to the address
record, which here is GitHub Pages — port 25 closed. Every message anyone had
sent to that address bounced. A contact channel that silently fails is worse
than no contact channel, because the sender believes they reached someone.

Nothing on these pages is asserted that was not checked: the signing identity
comes from the certificate in the DMG, the channels are ones that resolve, and
the limits are the real ones.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import facts as F  # noqa: E402
from render import (
    FREE_CLAUSE,  # noqa: E402
    DMG_NAME, DMG_SIZE, MAC_HW, MACOS, ISSUES, N_CHECKS, N_LANES, PRICE_COMPACT, REFUND_DAYS, RELEASE, REPO,
    VOLUME, render, SELLER, SELLER_CITY, SUPPORT_EMAIL, buy_strip,
    WINDOWS, WIN_PUBLISHER,
)



def about() -> Path:
    from brand import HOST, LEGACY_HOST, SITE_BRAND
    knowledge_source = LEGACY_HOST + "/data/knowledge.json" if SITE_BRAND == "checkengine" else HOST
    body = f"""
<p class="lede">Docket is built by Matthew Kerr, in {SELLER_CITY}, and published by his
company, {SELLER}. It is {'an app for Mac and 64-bit Windows' if WINDOWS else 'a Mac app'} that
audits a site's SEO, copy and branding against {N_CHECKS} checks across {N_LANES} areas,
runs the crawl on your own machine, and costs {PRICE_COMPACT}, and {FREE_CLAUSE}.</p>

<p>Email <a href="mailto:{SUPPORT_EMAIL}">{SUPPORT_EMAIL}</a> and I answer it myself.</p>

<h2>Why it exists</h2>

<p>Every SEO tool worth using is a subscription to somebody's crawler farm. You paste in a
domain, a queue somewhere fetches it, and you pay monthly for the privilege of being told
what your own HTML says. The crawl is the cheap part. The recurring bill is for the servers,
and the servers exist because the tool was built as a service rather than as software.</p>

<p>Docket is the other shape. The audit engine is Python, frozen into the app, and it runs on
your own computer. The crawler and the checks are written on Python's own standard library, with one outside
package for the list of trusted certificates; the app's window talks to the engine through a small
web server on your computer, which brings its own few packages. There is no account, no crawl credit, no
per-seat price and no queue. Audit the same site forty times in an afternoon; nobody is
counting, because there is nobody to count.</p>

<h2>What that changes about the findings</h2>

<p>Running locally is not only a pricing decision. A crawler farm sees your site as an
anonymous datacentre IP; your computer sees it the way a person does. It also asks your homepage
once as each of the crawlers that matter, with Docket's name added to every request
(<a href="/bot/">the list</a>). That is how Docket can tell you what your CDN returns to
<code>GPTBot</code> specifically, rather than what your robots.txt claims it should.</p>

<p>It is also why the awkward findings are possible. Docket will tell you your AI opt-out is
unenforceable, that your directive names a crawler that has been retired, or that the
markup Google needs sits past the 2MB it will actually read. We publish those measurements
as datasets rather than as marketing: {F.directives_hosts()} sites' robots.txt files in
<a href="/index/ai-directives/">the directives survey</a>, {F.entity_n()} homepages in
<a href="/learn/sameas-entity-signals/">the entity survey</a>, {F.size_fetched()} in
<a href="/learn/googlebot-2mb-limit/">the page-weight survey</a>. The raw JSON for each is
in <a href="{REPO}">the site's repository</a>, next to the scripts that check every figure
on this site is derived from it rather than typed into a sentence.</p>

<p>Runs on Macs ({MACOS} or later, {MAC_HW}){' and 64-bit Windows' if WINDOWS else ''}, with a command-line build for Linux.</p>

<h2>How you can check any of this</h2>

<p>The Mac download is signed with an Apple Developer ID, which carries its holder's legal name,
and notarized by Apple. You do not have to take that on
faith. After downloading the {DMG_SIZE} disk image:</p>

<pre><code>codesign -dv --verbose=4 "/Volumes/{VOLUME}/Check Engine SEO.app"
spctl -a -t open --context context:primary-signature -v {DMG_NAME}</code></pre>

<p>The first prints the authority chain, ending at Apple's root. The second should say
<code>accepted</code> and <code>source=Notarized Developer ID</code>.</p>
{('<p>On Windows, the installer is signed by ' + WIN_PUBLISHER + '. Right-click it, choose Properties, and '
  'the Digital Signatures tab names the signer; in PowerShell, <code>Get-AuthenticodeSignature</code> '
  'followed by the file name should report <code>Valid</code>.</p>') if WINDOWS else ''}

<h2>What to do if a finding is wrong</h2>

<p>Send us the page address and we'll check it. If the finding is wrong, we fix the check in the next update.</p>

<h2>Who else is behind it</h2>

<p>Kerr &amp; Company also makes Outlier, Crisp Video, AdPlaybook and Bookbreaker. They are
separate products with their own sites, and none of them shares code or data with Docket.</p>

<h2>Writing or making videos about Docket?</h2>
<p>Kerr &amp; Company, the company that sells Docket, runs an affiliate program that pays a
commission on each sale, using a personal code the buyer enters at checkout instead of a tracking
link. The rates, the payout terms and the disclosure you owe your readers are on
<a href="https://kerrandcompanyholdings.com/affiliates/">the affiliates page</a>.</p>

{buy_strip("about-page")}

<p><a class="btn" href="/contact/">How to get in touch</a></p>
"""
    return render(
        cat="about", slug="",
        title="About Docket and who makes it",
        desc=(f"Docket is an SEO audit app for {'Mac and Windows' if WINDOWS else 'Mac'} with {N_CHECKS} checks, built in "
              f"Grand Rapids, Michigan. How it works, and how to check the download."),
        h1="About Docket",
        crumb='<a href="/">Docket</a> / About',
        body=body,
        published="2026-08-07",
        modified="2026-12-22",  # notarised by Apple, not "checked" by Apple (CEO copy rule); was 2026-11-05 for the data FAQ
        schema_type="AboutPage",
        faq=[
            ("Who makes Docket?",
             f"Matthew Kerr, in {SELLER_CITY}. The publisher is his company, {SELLER}. "
             "The macOS download is signed with an Apple Developer ID and notarized, so "
             "the legal name on the certificate can be checked with codesign before you "
             "install anything."),
            ("Does Docket send my site data anywhere?",
             "The audit and its results stay on your computer, in ~/.docket/ as plain JSON. "
             f"{F.optional_connectors_word().capitalize()} optional checks, on by default, do "
             "reach out: Docket asks your own server what it tells AI crawlers, refreshes its "
             f"crawler knowledge file from {knowledge_source} (which learns nothing about what you "
             "audit), checks whether the email addresses your site publishes can receive mail, "
             "sends Google PageSpeed Insights the address you are measuring (no API key needed), "
             "and asks Google's public autocomplete for topic suggestions. --offline, or "
             "\"Keep it private\" in the app, turns all of them off and the audit still completes. "
             f"{F.speed_reader().capitalize()} then measures page speed itself."),
        ],
    )


def contact() -> Path:
    body = f"""
<p class="lede">Email <a href="mailto:{SUPPORT_EMAIL}">{SUPPORT_EMAIL}</a> for anything private: your license, a refund, a billing question. For a finding you think is wrong, a
bug or a feature, use the public issue tracker,
<a href="{ISSUES}">github.com/mattkerr09/docket-site/issues</a>: it is read by the person who
writes the code, and the answer helps whoever asks next.</p>

<h2>Get help with Check Engine</h2>
<p><strong>Moving to a new computer?</strong> If you still have the old Mac or PC,
deactivate it before activating the new one. If the old computer is lost or broken,
email <a href="mailto:{SUPPORT_EMAIL}">{SUPPORT_EMAIL}</a> and ask us to release
that seat. Replying to your receipt keeps the order reference with the request.
The <a href="/legal/terms/">license terms</a> explain how activations work.</p>
<p><strong>Need a refund?</strong> Reply to your receipt and say you want a refund.
Use the purchase date on that receipt to check the
<a href="/legal/refunds/">{REFUND_DAYS}-day refund window</a>. The policy also explains
when the app goes back to the free version. Keep your key and receipt private.</p>
<p><strong>Stuck on an audit?</strong> Start with the <a href="/help/">setup and audit guides</a>.
If a result still looks wrong, copy these lines into a
<a href="{ISSUES}/new">public issue</a> and fill in what you can share.</p>
<ul>
<li>Public URL where I started the audit and page named in the result</li>
<li>Check ID and exact wording of the finding</li>
<li>What I expected and the source that supports it</li>
<li>Steps that produce the result again</li>
</ul>
<p>For a crash, replace the finding details with your app version, macOS or Windows
version and last action before the crash. Remove private addresses and account details
from screenshots. If the problem could expose private data, use the
<a href="{REPO}/security/advisories/new">private security advisory form</a> instead.</p>

<h2>Where to send what</h2>

<div class="wrap-tbl"><table class="cmp"><thead><tr>
<th>If you want to</th><th>Use</th></tr></thead><tbody>
<tr><td>Ask about your license, a refund or a payment</td>
<td>Email <a href="mailto:{SUPPORT_EMAIL}">{SUPPORT_EMAIL}</a>, or reply to your receipt.
These carry an order reference and a name, so never a public issue</td></tr>
<tr><td>Report a wrong or confusing finding</td>
<td><a href="{ISSUES}/new">Open an issue</a> with the URL you audited and the check ID. It is printed next to every finding, like <code>index.byte_cap</code></td></tr>
<tr><td>Report a crash or a bug</td>
<td><a href="{ISSUES}/new">Open an issue</a> with your app version, your macOS or Windows version, and what you were
doing just before the problem</td></tr>
<tr><td>Ask whether Docket does something</td>
<td>Check <a href="/learn/what-docket-checks/">the full check list</a> first, then
<a href="{ISSUES}/new">ask</a></td></tr>
<tr><td>Request a feature</td>
<td><a href="{ISSUES}/new">Open an issue</a></td></tr>
<tr><td>Report a security problem</td>
<td>Please do not open a public issue. Use GitHub's
<a href="{REPO}/security/advisories/new">private advisory form</a></td></tr>
</tbody></table></div>

<h2>What a good bug report contains</h2>

<p>A finding you disagree with is the most valuable thing you can send, and the difference
between a report that can be acted on and one that cannot is usually one line:</p>

<ul>
<li><strong>The URL you audited.</strong> Not a description of it: the address, so the same crawl can be run.</li>
<li><strong>The check ID.</strong> Every finding carries one. It names the exact function
that produced the output, which turns a search into a lookup.</li>
<li><strong>What you expected instead, and why.</strong> If a specification or a vendor's own
documentation says otherwise, a link to it settles the question immediately. Docket's checks
cite their sources for the same reason.</li>
</ul>

<p>For license rules, including moving to another computer, see the
<a href="/legal/terms/">license terms</a>. The <a href="/legal/refunds/">refund policy</a>
explains how to ask for a refund and what happens to your copy. The <a href="/help/">help guides</a>
cover setup and reading an audit. The <a href="/faq/">FAQ</a> covers buying and getting started.</p>

<h2>What to expect back</h2>

<p>I read every email myself. Send the page address and the check ID and you'll get a specific answer.</p>

<p><a class="btn" href="{ISSUES}/new">Open an issue on GitHub</a></p>
"""
    return render(
        cat="contact", slug="",
        title="Contact Docket",
        desc=(f"Email {SUPPORT_EMAIL} about your license or a refund; use the GitHub "
              "issue tracker for bugs, wrong findings and feature requests."),
        h1="Contact",
        crumb='<a href="/">Docket</a> / Contact',
        body=body,
        published="2026-08-07",
        modified="2026-12-22",
        schema_type="ContactPage",
        faq=[
            ("How do I report a finding I think is wrong?",
             "Open an issue on GitHub with the URL you audited and the check ID printed "
             "beside the finding. Those two things let the same crawl be reproduced, which "
             "is the difference between a report that can be fixed and one that cannot."),
            ("Is there a support email address?",
             f"Yes: {SUPPORT_EMAIL}, for your license, a refund or a payment. Bugs and wrong "
             "findings are better on the public issue tracker, where the answer helps "
             "the next person too."),
            ("How do I report a security issue?",
             "Not in a public issue. Use GitHub's private security advisory form on the "
             "repository so the problem can be fixed before it is described publicly."),
        ],
    )


BUILDERS = [about, contact]


def build_all() -> list[Path]:
    return [b() for b in BUILDERS]


if __name__ == "__main__":
    for p in build_all():
        print(p)
