"""Guides to running a website audit for yourself or a client."""
from pathlib import Path

from home import HERO
from render import HAS_SAMPLE, SAMPLE_REPORT, buy_block, render, speed_words


def audit_any_website() -> Path:
    sample = (f'<p>Open the <a href="{SAMPLE_REPORT}">sample audit PDF</a> for a real report on '
              'our own site. Look at the scorecard, then find the pages and fixes behind it.</p>'
              if HAS_SAMPLE else '')
    body = f"""
<p class="lede">Run an audit when you want to know which pages need work and where to start.
Docket SEO reads the site from your Mac or Windows PC. You can enter your own site or a client's
public site and see the first results before you buy.</p>
{buy_block('audit-any-website', try_app='audit-any-website-mac', anchor=False, phone=False, sample=False)}

<h2>1. Download and open the app</h2>
<p>Use the download button above and open Docket on that computer. If you have an Intel
Mac, get its installer from the <a href="/download/">download page</a>. You can run the free
audit without an account or key. Start with a live site you know so you can check what the app
finds against pages you use.</p>

<h2>2. Enter the website address</h2>
<p>Paste the address people use to reach the home page, including <code>https://</code>, and start
the audit. Check the address in your browser first. A store may have a public site, a separate
account area and a preview site for drafts. Pick the public site if your question is what visitors
can find and use. If you are working for a client, check which address they want you to review.</p>

<h2>3. Let the app follow the site's links</h2>
<p>Leave the app open while it reads pages. This is the crawl. It follows links and checks what
it can reach, such as whether a linked page opens and whether pages have titles. The
<a href="/#hero-recording">screen recording on our home page</a> shows a run on this site that
took {speed_words(HERO['seconds'])}. Your run will depend on the site.</p>
<p>When the crawl ends, look at how many pages the app reached. Think of a page you expected it
to read, such as the contact page. If it is missing, check whether you can get there from the home
page and whether the page is open to crawlers. A score from part of a site describes the pages the
app reached. Read any notes about checks the app could not finish.</p>

<h2>4. Read the score, then the areas</h2>
<p>The score gives you a quick view of the result. The areas tell you where to look next. For
example, a problem with links might send a visitor to a page that no longer exists. A problem with
titles might make two different services look the same in search. Open the area that matters most
to the job you need the site to do. If the main goal is to get calls, start with the pages that lead
to the phone number.</p>
<p>The free version shows the score, counts by area and each problem by name, worst first. It
shows the top problem in full, with the fix. Use that first finding to see if the audit gives you
enough detail to act. Check the page yourself before you make a change.</p>

<h2>5. Take the fixes in order</h2>
<p>Buy opens the fix for each problem, the ranked plan, any markup supplied with the fixes and
the report exports. The key comes with your receipt. Paste it into the field the app shows to
open the full report and plan.</p>
<p>Start at the top of the plan. First read the finding, then open the affected page and check
the suggested change. A broken link to a booking form can stop someone from booking. If that
form moved, update the link where people click it. If the same link fails from several pages,
look for a shared menu or footer so you can fix it in one place. Leave smaller wording changes
until you can use the main pages again.</p>
<p>Write down what you changed and run the audit again after the new pages are live. Check the
same addresses and see whether the finding cleared. Look at crawl coverage before you compare
scores. A missing page can make the list look shorter even when the problem is still there.</p>
<p>If you share a site editor with someone else, put the page address in your note before you
send it. Add the text or link you want changed and where to find it. A note about one page is
easy to check when the work is done. If the finding spans the site, include an example from
each kind of page you want checked.</p>

<h2>6. Export the report</h2>
<p>Use Reports to export a PDF if you want one file to share. The scorecard gives the reader a
starting point, and the ranked fixes give the person who edits the site a list to work through.
Keep the first report with its date so you can compare it with the next run. If you need a list
for a spreadsheet or task tracker, the paid app also exports CSV.</p>
{sample}
<p>Sending the PDF to a client? <a href="/for/agencies/">Open a full audit with agency branding</a>.
For a client login or a custom domain, <a href="/best/white-label-seo-audit-tools/">compare reporting tools by delivery format</a>.</p>

<h2>What the audit covers</h2>
<p>Docket audits the website. It does not check or edit a Google Business Profile, build
citations, or do rank tracking.</p>
<p>If you look after one site, use the <a href="/for/local-businesses/">business website checklist</a>
to pick a repair you can make this week. If the work is for a client, read
<a href="/for/freelancers/">how to prepare an audit for a first call</a>.</p>
"""
    return render(
        cat="", slug="audit-any-website", title="How to audit any website yourself | Docket",
        desc="Audit your own website or a client's with Docket. Run a crawl, read the results, work through the fixes and export a report.",
        h1="How to audit any website yourself", crumb='<a href="/">Docket</a> / Website audit',
        body=body, published="", schema_type="",
    )


def local_businesses() -> Path:
    body = f"""
<p class="lede">Use Docket SEO to find problems on the site you run. Start with the pages
people use to find a service, get directions or call you. This guide walks through ten fixes you
can make on those pages.</p>
<p>Here to work on your Google listing? See the <a href="/for/local-business/">guide to the Google
map pack</a>.</p>
{buy_block('for-local-businesses', try_app='for-local-businesses-mac', anchor=False, phone=False, sample=False)}

<h2>Start with the pages customers need</h2>
<p>Copy your home page address into the app and run the audit. Keep your home, main service and
contact pages in mind as you read the findings. A visitor may land on any of them. If you only
have time for one change today, choose a page that helps someone take the next step. The free app
shows your score, names the problems and gives you the first fix. Buy opens the rest of the fixes,
the order to do them in and the report you can share.</p>

<h2>Ten fixes to make on your site</h2>
<h3>1. Name each page for the job it does</h3>
<p>The title check flags missing titles and ones that are too short or too long. Open the title
field in your site editor. A bakery's page about ordering a birthday cake should have a title
about cake orders. Give the hours page its own title so someone looking for today's opening time
can pick it out in search.</p>

<h3>2. Fill in the search description</h3>
<p>Look for missing or poorly sized descriptions. In your site editor this field may be called
the meta description. Write a short sentence about what is on that page. For a booking page,
explain what someone can book and what details they will need. Read it back on its own to see if
it makes sense without the page around it.</p>

<h3>3. Check a slow page first</h3>
<p>Docket measures how long it takes for a page to start answering and can flag heavy
pages. If the page is heavy, check whether the lead photo is much bigger than it needs to be.
Try a smaller copy and check the page again. If the first reply itself stays slow, give your host
the page address and the timing from the report.</p>

<h3>4. Let the page fit a phone screen</h3>
<p>The app can spot a missing viewport setting. This is the setting that tells a browser on a
phone how to size the page. If it is missing across several pages, check the shared theme. After
the change, open the site on your phone. Make sure the menu opens and you can reach the booking
form without sliding the screen sideways.</p>

<h3>5. Repair a link people use</h3>
<p>The crawl can find broken links. If an old appointment link opens a missing page, use the
report to find the page that links to it. Replace the link with the current appointment address,
then click it yourself. If it appears in the shared menu, fix the menu and check it from more than
one page.</p>

<h3>6. Pick the page you want people to keep</h3>
<p>The duplicate check can flag pages with matching text, titles or descriptions. Suppose an
old menu and a new menu still have the same text at two addresses. Check which address customers
should use and point your own links there. If both pages should serve different needs, give each
one its own text and title.</p>

<h3>7. Put your phone and address where people can read them</h3>
<p>For sites that qualify as local businesses, the app looks for phone and address details and
can flag missing or mixed details. Check the contact page and footer. If visitors come to your
shop, write out the address in text. If they call first, make the phone number a link they can tap
and check that it dials the right number.</p>

<h3>8. Check the business details in the page code</h3>
<p>The local schema check looks for <code>LocalBusiness</code> markup and can flag problems with
its details. Schema is a way to label business facts in the page code. If your site editor has
business fields, check the type, phone and address there. The values should agree with what a
customer sees on the page.</p>

<h3>9. Use HTTPS for the site</h3>
<p>The HTTPS check looks at how the site serves pages. If the report shows an insecure page,
ask your host to enable HTTPS and send the old HTTP address to it. Then open the old home page
address and check where it lands. If you have a form, check that its page uses HTTPS too.</p>

<h3>10. Check what crawlers can reach</h3>
<p>The sitemap check can flag a missing or unreadable list of page addresses. A separate robots
check can warn when the site's rules block a search crawler. If a public service page is hard to
find, look at your site editor's sitemap and search settings. Check that each page you want
people to find uses its live address and that rules for draft pages stay in place.</p>

<h2>Check the repair and save the result</h2>
<p>Publish the change and run the same audit again. Check the page address and the finding you
worked on. If a web designer handles your site, send the page address and the relevant finding
from the report. Agree which page you will both check after the work is live.</p>
<p>This is a website audit. Docket does not check or edit a Google Business Profile,
build citations, or provide rank tracking.</p>
<p>For help getting that first result, follow the
<a href="/audit-any-website/">steps for running a website audit</a>.</p>
"""
    return render(
        cat="for", slug="local-businesses", title="Audit your own business website | Docket",
        desc="Use Docket to audit your small business website. Find ten practical fixes for pages, links, speed, contact details and crawl access.",
        h1="Audit your own business website",
        crumb='<a href="/">Docket</a> / <a href="/for/">For you</a> / Business website audit',
        body=body, published="", schema_type="",
    )


def freelancers() -> Path:
    body = f"""
<p class="lede">Before you talk to a new client, run Docket SEO on their public site.
Bring a short list of pages to discuss. You can show them where something breaks, ask what the
page should do and agree what to fix first.</p>
{buy_block('for-freelancers', try_app='for-freelancers-mac', anchor=False, phone=False, sample=False)}

<h2>Pick the site and the task</h2>
<p>Start from the public site address the client sent you. If they have a shop on a separate
address or an old site that still opens, write down which one you will cover. Think about a task
a visitor might try, such as finding out if the business serves their town and then asking for a
quote. Visit the pages a person would use for that task. Save their addresses so you can find the
same pages in the audit.</p>
<p>Paste the home page address into Docket and let it crawl. Once it finishes, check how
many pages it reached. If the quote page is absent, try the link yourself and ask the client
which page should receive requests. A page behind a login or outside the site you entered is
outside the public crawl you agreed to review.</p>

<h2>Bring evidence the client can see</h2>
<p>Start with the issues the audit puts near the top. Find an example you can open while you
talk. Say the audit flags a broken link. Show the page where you found the link, explain what a
visitor was trying to do and open the page it leads to. Ask the client where that link should go.
You can write the repair as one task with the old link and the new destination.</p>
<p>Group repeat findings when they have the same cause. A wrong link in the shared footer can
appear on several pages. The person doing the work needs to know which footer to edit and which
pages to check when it goes live. A separate page with a different broken link gets its own task.
That gives the client a clearer view of the work involved.</p>
<p>Ask the client which pages they most want people to use. You might have started with the
home page and found out that most of their sales calls begin on a service page. That changes
which example is worth opening first. Note any page you would like to review once the client
confirms the right address or explains how customers reach it.</p>

<h2>Put the decision near the front of your report</h2>
<p>Open with the website address, the date and what you set out to check. Put the score beside
the crawl coverage. Then show the areas that help explain what needs work. If the report says
the crawl stopped before reaching every page, include that note so the client knows how much the
result covers.</p>
<p>For each fix you plan to discuss, include the page address, what you saw and the next step.
Add who can make the change and how you will check the work. For a missing page title, the site
editor might add it and then open the page to see the new title in the browser tab. If a fix needs
the web host, say so before the client sets a date. Keep the full list in the export so the reader
can review the rest later.</p>
<p>The free app shows the score, counts by area and the problem names. It gives the top problem
and its fix in full. Buy unlocks the ranked plan, the remaining fixes and the exports. If you
will hand off the work to another person, a PDF gives them the scorecard and the plan in one
file. A CSV can go into a tracker if they work from a list of tasks.</p>

<h2>Put your name and logo on the report</h2>
<p>In the paid app, open Reports, then Report branding. Add the name and logo you use for your
work. The PDF and HTML exports carry your name and logo in place of Docket's, and the
Prepared by line names you. Open the export before you send it and check that the name and logo
are right. The CSV and JSON exports have no branding, so you can use those in your own document
or task list.</p>
<p>For a real branded example, see the report cover on the
<a href="/for/agencies/">agency audit page</a>. If a client has asked for a portal or a report on
their own domain, the <a href="/best/white-label-seo-audit-tools/">white-label report comparison</a>
explains how report formats differ.</p>

<h2>End the call with the first repair</h2>
<p>Agree on the change and who will make it. If you are fixing a link, have the person who owns
the site confirm the new address. Once the work is live, check the link by hand and run the audit
again with the same starting address. Keep both reports so you can show what changed and which
findings still need a decision.</p>
<p>Send a short note with the report. Name the page you agreed to fix and include the next step.
If the client has a web editor, ask them to pass along the finding with the page address. Give
the person doing the work enough detail to open the page and see the problem without having to
read the whole report first.</p>
<p>Docket audits the client's website. It does not check or edit their Google Business
Profile, build citations, or offer rank tracking.</p>
<p>If you want to see the full process before a call, follow the
<a href="/audit-any-website/">website audit walkthrough</a>.</p>
"""
    return render(
        cat="for", slug="freelancers", title="Audit a client's website before the first call",
        desc="Run a website audit before a client call. Know what to check, how to explain the fixes and how to export a report with your name and logo.",
        h1="Audit a client's website before the first call",
        crumb='<a href="/">Docket</a> / <a href="/for/">For you</a> / Freelancers',
        body=body, published="", schema_type="",
    )


def build_all() -> list[Path]:
    return [audit_any_website(), local_businesses(), freelancers()]
