#!/usr/bin/env python3
"""White-label reporting from the vendor readings dated by best_compared_sources.READ_WL."""
from html import escape
import json
from pathlib import Path

import facts as F
from best_compared_layout import checked, method, sections, table
from best_compared_sources import OWNERSHIP, READ, READ_WL, WHITE_LABEL
from comparisons import source_link
from render import DATA, REFUND_DAYS, _human_date, buy_block, checkout_url, render, speed_words

_RUN = json.loads((DATA / 'sample-run.json').read_text())


def white_label_tools() -> Path:
    br = _RUN['branded_image']
    # Give checkout its own source tag and keep the existing download tags.
    offer = buy_block('wl-tools-page', try_app='wl-tools-page-try-free', anchor=False)
    offer = offer.replace(checkout_url('wl-tools-page'), checkout_url('best-white-label')).replace(
        'data-ev-button="wl-tools-page">Buy Docket', 'data-ev-button="best-white-label">Buy Docket')
    body = f'''
<aside class="ownership">{OWNERSHIP.replace(READ, READ_WL)}</aside>
<p id="measured-answer">We found no ongoing free plan among these tools that includes a branded audit report you can send to clients.
White-label SEO audit tools differ in what carries your name: a PDF, an online report or a client portal.
{source_link('SEO PowerSuite Enterprise', 'https://www.link-assistant.com/pricing.html')} lists white-label reports at $599.00 a year for the suite.
Check which plan includes branding, and the report format you will send, before buying.</p>
<p>A white-label SEO audit report lets you share audit results with clients under your agency's name.
First, ask for a sample from the plan you want. Check whether you can add your logo and remove the vendor's.
Then check how many URLs you can crawl and whether you pay per client or per report.</p>
<p>In the plans we read on {READ_WL}, SEOPress lets you change the free plugin's branding with code,
while Netpeak's free crawl covers 500 URLs and its branded PDF requires Pro.</p>
<p>Open the <a href="{br['src']}">branded Check Engine sample report cover</a> to see where your agency name and logo appear above the audit results.</p>
{checked('SEO PowerSuite', ('Enterprise plan', 'https://www.link-assistant.com/pricing.html'), read=READ_WL)}
{method('the stated white-label feature and the plan that includes it', 'SEOPress offers white label with code in its free plugin. Free audit tiers and trials are shown separately from paid branding.', read=READ_WL)}
<h2>Which tool fits the way you deliver reports?</h2>
<p>Start with the thing the client will open. Use the plan details we read on {READ_WL}
to narrow the list, then ask for that exact output before comparing annual costs.</p>
<ul>
<li><strong>A PDF with your logo.</strong> Netpeak Spider Pro specifies a technical
audit PDF and accepts PNG, JPG or SVG logos. Sitebulb Pro describes a PDF without
its own name. We could not confirm logo upload there. If a clean PDF is enough,
keep both on the list. If your logo is required, ask to see it on a Sitebulb export.</li>
<li><strong>A report you can redesign and schedule.</strong> Start with SEO PowerSuite
Enterprise. Its reporting details cover custom templates, a logo and scheduled
delivery. Ask for a second sample using your preferred section order to see how
much of the layout you can change.</li>
<li><strong>A login on your domain.</strong> AgencyAnalytics lists a branded client
portal. Budget separately for the crawl. If you also need to put your name on
the SEO platform, compare SE Ranking with the Agency Pack and include the underlying plan.</li>
<li><strong>Reports from an existing Semrush account.</strong> Count the reports that
need branding. My Reports Pro charges per report. Compare that total with the
per-client cost of a portal, especially when a client gets several reports.</li>
</ul>
<h2>Report branding and plan limits</h2>
<p>The table includes audit crawlers, a WordPress plugin and reporting platforms, with the type labelled.
The annual comparison is for the stated branding plan. AgencyAnalytics is per client, and Semrush My Reports is per report with any toolkit cost separate.
For Sitechecker, the amount is twelve monthly payments rather than a quoted annual plan. SE Ranking includes Core plus the Agency Pack.
Netpeak uses its regular price. SEOmator is listed as a planned feature, not an available white-label report.</p>
{table(WHITE_LABEL, 'White-label tools, formats and yearly cost basis', read=READ_WL)}
{sections(WHITE_LABEL, read=READ_WL)}
<h2>Ask for the report you will actually send</h2>
<p>Send the maker a short brief with your logo, the file format you need and whether clients must log in.
Ask for a sample from the same plan you would buy. A PDF without a vendor's name does not by itself promise a custom web address or a client portal.</p>
<p>Count the reports, clients and websites you expect to use. A per-report price can grow with delivery volume; a per-client plan grows with your client list.
A plugin's white-label setting may solve a WordPress task without covering the same handoff as a cloud reporting tool.</p>
<div class="callout" id="check-engine"><h2>Check Engine: our branded report exports</h2>
<p>The paid app replaces Check Engine's name and logo with your agency's name and logo on PDF and HTML reports, with a Prepared by line.
A license covers {F.licence_covers()}, and the refund period is {REFUND_DAYS} days.
It has no client portal, custom report domain, editable report templates or rank tracking.</p>
<figure class="shot"><img src="{br['src']}" width="{br['width']}" height="{br['height']}" loading="lazy" decoding="async"
alt="A real audit report with a placeholder logo and the name {escape(br['name'])}.">
<figcaption>A real Check Engine report on our own site, with Report branding set to a placeholder.</figcaption></figure>
<p>This report is dated {_human_date(_RUN["report_date"])}. It was recorded on {_human_date(_RUN["recorded"])}.
It covers {_RUN['pages']} pages, took {speed_words(_RUN['seconds'])} and lists {_RUN['issues']} issues.
It is our own recorded result, not a test of the other tools. Nothing here measures whose report is more useful.</p>
<p>Scheduled re-audits run only while the app is open and the computer is awake.
If clients need a login or an always-available report address, include that requirement in your search.</p>
{offer}</div>
<h2>Keep the audit and the handoff together</h2>
<p>Agree on which pages the audit covers and how a client will receive it.
After a repair, save the next result with its date so both of you can follow what changed.
Branding should make the report clear about who prepared it without hiding the scope or the limits of the audit.</p>
<p>For crawl coverage, compare <a href="/best/screaming-frog-alternatives/">Screaming Frog alternatives</a>.
For our report setup, see <a href="/for/agencies/">Check Engine for agencies</a>.</p>
<p>See <a href="/pricing/">Check Engine pricing</a>. For a first run, follow the
<a href="/audit-any-website/">website audit walkthrough</a>. There are also guides to
<a href="/for/local-businesses/">auditing your business website</a> and
<a href="/for/freelancers/">auditing a client's site before a first call</a>.</p>
'''
    return render(cat='best', slug='white-label-seo-audit-tools',
                  title='White-label SEO audit tools compared', h1='White-label SEO audit tools compared',
                  desc=f'Compare white-label SEO audit tools by report branding, plan limits and annual cost. Vendor sources read on {READ_WL}, with planned features labelled.',
                  crumb='<a href="/best/">SEO tools compared</a> / White-label SEO audit tools',
                  body=body, modified='2026-12-21',
                  faq=[
                      ('What should a white-label report sample show before I pay?',
                       'Ask for a sample from the plan you would buy. Check your logo, the vendor marks, the file format and any client login or report address you need.'),
                      ('Should I budget white-label reports by client or by file?',
                       'Use the unit the plan charges for. Count expected clients and reports separately, then include any base subscription or branding add-on.'),
                      ('Does removing a vendor logo provide a client portal?',
                       'A report without a vendor logo is a branding feature. Ask separately about client access, custom domains and report storage.'),
                      ('How should I treat a report feature described as after launch?',
                       'Treat it as planned. Confirm that it is available on the plan you need before making a purchase depend on it.'),
                  ])


if __name__ == '__main__':
    print(white_label_tools())
