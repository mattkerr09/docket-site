#!/usr/bin/env python3
"""How to tell whether an audit tool is lying to you: four questions to ask of any finding."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
sys.path.insert(0, str(Path(__file__).resolve().parent))
from render import render  # noqa: E402


def audit_quality() -> Path:
    body = f"""
<p class="lede">An SEO audit is a pile of confident sentences about your site, and the useful
question is which of them the tool actually checked. Here are four questions to ask of any finding,
from any tool.</p>

<h2>Did it look at what it says it looked at?</h2>

<p>The tell is a total claim with no number in it. "No X anywhere", "no Y found", "the site
has no Z". Those are claims about every page, and a tool that read only some of them cannot make
them. Compare with "12 pages have no title tag", which says exactly what it counted.</p>

<p><strong>What to do with it:</strong> when a report tells you something is missing site-wide,
find out how many pages it read. If that number is smaller than your site, the finding is a
hypothesis. Check one page it did not visit before you act.</p>

<h2>Do the headline and the detail agree?</h2>

<p>A headline that says every link goes to one domain, above a detail line that says most do, has
two different claims in it. The fix for the first can send you hunting for a problem that is not
there.</p>

<p><strong>What to do with it:</strong> read the headline and the body of the same finding
against each other. They are computed from one set of numbers and there is no good reason for
them to differ. When they do, believe the one with the arithmetic in it.</p>

<h2>Was anything actually observed?</h2>

<p>A crawl that was blocked, rate-limited or pointed at a domain that does not exist has seen
nothing. "No robots.txt" and "no analytics" from such a crawl describe the crawl, not your site.
The same goes for the difference between the HTML your server sends and the page a visitor sees
after scripts run.</p>

<p><strong>What to do with it:</strong> when a tool reports an absence, ask what it saw. If the
crawl was blocked, rate-limited, or returned nothing, every "missing" finding in that report is
unsupported: not necessarily wrong, just unevidenced. And if a finding is about what a visitor
sees, ask whether the tool rendered the page or read the HTML. Those are different documents on
most modern sites.</p>

<h2>Would the tool have caught it, or did a person have to notice?</h2>

<p>A vendor that fixes a false positive can also add a test that fails if it comes back. Without
the test, the next change to the code can bring it back.</p>

<p><strong>What to do with it:</strong> ask a vendor what happens when they find a false
positive. "We fixed it" is a worse answer than "we fixed it and here is the test that fails if
it comes back".</p>

<h2>Where the older tools are better</h2>

<p><a href="https://www.screamingfrog.co.uk/about/">Screaming Frog</a> describes itself as an
agency founded in 2010, and <a href="/vs/sitebulb-alternative/">Sitebulb</a> has been at this for
years too. Both have had far longer on other people's sites than Docket has.</p>

<p>The same scepticism applies before you pay for anything at all. Several free tools answer a
narrow question well, and the useful judgment is knowing which question each one answers and where
it stops: <a href="/best/free-seo-audit-tools/">the best free SEO audit tools, and when to stop</a>.</p>

<h2>Before you automate an audit</h2>

<p>Docket's CLI exits non-zero on a critical finding so it can gate a deployment. That also means a
wrong critical finding would fail somebody's build. Before you wire any audit tool into CI, run it
against a hostname that does not resolve and read what it tells you. You will learn more about the
tool in that one run than in ten against a healthy site.</p>

<p><a class="btn" href="/download/">Download Docket</a></p>
"""
    return render(
        cat="learn", slug="audit-tool-accuracy",
        title="How to tell whether an audit tool is lying to you",
        desc="Four questions to ask before you act on any finding in an SEO audit, and how to spot a report that claims more than the tool read.",
        h1="How to tell whether an audit tool is lying to you",
        crumb='<a href="/">Docket</a> / <a href="/learn/">Learn</a> / Audit accuracy',
        body=body,
        published="2026-08-07",
        faq=[
            ("How do I know if an SEO tool's findings are accurate?",
             "Ask four things of any finding: how many pages it actually read before "
             "claiming something is missing site-wide, whether its headline and its detail "
             "report the same number, whether anything was observed at all when it reports "
             "an absence, and whether the vendor keeps a regression test when they fix a "
             "false positive."),
            ("What is a false positive in an SEO audit?",
             "A finding that is confidently stated and not true. The common causes are a "
             "tool sampling part of a site and reporting about all of it, a crawl that was "
             "blocked or returned nothing being read as evidence of absence, and pattern "
             "matches that fire on the wrong thing: an inline SVG label counted as the "
             "page title, for instance."),
            ("Why does a failed crawl produce false findings?",
             "Because 'we did not see it' and 'it is not there' are the same observation to "
             "a tool that is not careful. A rate-limited crawl that reads one error page "
             "has no evidence about analytics, phone numbers or anything else, but a naive "
             "check reports all of them as missing. Look for a line saying the crawl was "
             "degraded; if the report does not mention it, the silence is not reassurance."),
            ("Why does an SEO tool flag things that look fine in my browser?",
             "Usually because it read the HTML your server sent and you are looking at the "
             "page after JavaScript ran. On most modern sites those are different documents. "
             "Anything a tool says about what a visitor sees (visible prices, review stars, "
             "headings, body copy) is only trustworthy if it rendered the page. Ask whether "
             "the tool rendered, and if it did not, treat those findings as unconfirmed "
             "rather than wrong."),
            ("Should I run an SEO audit in CI?",
             "It is the strongest use of one, because it catches a noindex before it ships "
             "rather than weeks later on a traffic graph. Test it first against a hostname "
             "that does not resolve: a tool that invents findings about a site it never "
             "reached will fail your build with advice about a problem you do not have."),
        ],
    )


BUILDERS = [audit_quality]


def build_all() -> list[Path]:
    return [b() for b in BUILDERS]


if __name__ == "__main__":
    for p in build_all():
        print(p)
