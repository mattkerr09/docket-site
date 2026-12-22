#!/usr/bin/env python3
"""The share of Google clicks that came from AI answers on two sites, and how to read your own."""
from __future__ import annotations

import json
from pathlib import Path

from comparisons import source_link
from render import render

ROOT = Path(__file__).resolve().parents[2]
READING = json.loads((ROOT / "data" / "ai-answer-click-share-2026-12.json").read_text(encoding="utf-8"))
SHARE = READING["ai_share_of_google_clicks_percent"]
OUTLIER, CRISP = SHARE["Outlier"], SHARE["Crisp Video"]
WINDOW = "22 November to 19 December 2026"
READ = "21 December 2026"
DATA_STARTS = "18 May 2026"
SLUG = "google-ai-answer-clicks"
REPORT = "https://support.google.com/webmasters/answer/16984139"
API = "https://developers.google.com/webmaster-tools/v1/searchanalytics/query"
SOURCES = (f'{source_link("Google, Generative AI performance report", REPORT)}; '
           f'{source_link("Google, Search Analytics query", API)}. Read {READ}.')
ALL_CLICKS = """{
  "startDate": "2026-11-22",
  "endDate": "2026-12-19",
  "type": "web"
}"""
AI_CLICKS = """{
  "startDate": "2026-11-22",
  "endDate": "2026-12-19",
  "type": "web",
  "scope": "generativeAi"
}"""


def build() -> Path:
    body = f"""
<p class="lede">On two small software sites we measured, {OUTLIER}% and {CRISP}% of Google clicks came from Google's AI answers. Search Console now counts those clicks, so you can work out the same figure for your own site in a few minutes.</p>

<div class="wrap-tbl"><table class="cmp">
<thead><tr><th>Site</th><th>Share of Google clicks from AI answers</th></tr></thead>
<tbody>
<tr><td>Outlier, an app that runs AI on your own computer</td><td>{OUTLIER}%</td></tr>
<tr><td>Crisp Video, an app that restores old video</td><td>{CRISP}%</td></tr>
</tbody>
</table></div>
<p>Google Search, {WINDOW}, all countries and devices. Both apps are made by the company that makes Check Engine. We read the figures from Search Console on {READ}.</p>

<h2>What counts as a click from an AI answer</h2>
<p>Google counts clicks to your site from AI Overviews and AI Mode. It leaves out the Gemini app and Search Labs experiments. Clicks from ChatGPT, Claude or Perplexity are not Google clicks, so they are not here either.</p>
<p>These clicks are already inside your normal Search Console total. They are a part of it, not extra visitors.</p>
<p class="src">Sources: {SOURCES}</p>

<h2>Work out your own share in Search Console</h2>
<ol>
<li>Open the Performance report for Search results. Set the search type to Web and pick your dates. Write down total clicks.</li>
<li>Open the Generative AI performance report for Search. Set the type to Web: text-based and use the same dates. Write down total clicks.</li>
<li>Divide the second number by the first.</li>
</ol>
<p>If you do not see the second report, Google says the usual reason is too few showings in AI answers. It can also mean the site has been excluded from them.</p>

<h2>Or ask the Search Console API twice</h2>
<p>This is how we did it. Send both requests to <code>searchAnalytics.query</code> for the same property, then divide the clicks in the second reply by the clicks in the first.</p>
<p>All Google web clicks:</p>
<pre><code>{ALL_CLICKS}</code></pre>
<p>Clicks from AI answers only:</p>
<pre><code>{AI_CLICKS}</code></pre>
<p>Ask for totals with no dimensions. Grouping by page counts differently, so the rows can add up to another number. The data starts on {DATA_STARTS}.</p>

<h2>What these figures cannot tell you</h2>
<ul>
<li>Two sites are not an average. Both sell software, and yours may be very different.</li>
<li>Both are small. Crisp Video gets fewer clicks than Outlier, so its figure can move more from one month to the next.</li>
<li>They do not show whether AI answers cost a site clicks it would have had otherwise.</li>
<li>Google does not report which searches led to these clicks.</li>
</ul>
<p>We left out checkengineseo.com, because it had too few Google clicks in these weeks for a fair percentage.</p>

<h2>Next</h2>
<p>To see people who arrive from ChatGPT and Perplexity, use <a href="/how-to/see-ai-assistant-traffic-in-analytics/">the Google Analytics steps</a>. To see whether AI crawlers can read your pages at all, use the <a href="/tools/ai-crawler-checker/">free AI crawler checker</a>.</p>
"""
    return render(
        cat="learn", slug=SLUG,
        title="How many Google clicks come from AI answers? Two sites",
        desc=f"{OUTLIER}% and {CRISP}% of Google clicks on two small sites came from AI Overviews and AI Mode. See how we measured it and work out your own share.",
        h1="How many Google clicks come from AI answers?",
        crumb='<a href="/learn/">Learn</a> / Clicks from Google\'s AI answers',
        body=body, published="2026-12-21", modified="2026-12-21",
        faq=[
            ("Are clicks from AI Overviews included in total Search Console clicks?",
             f"Yes. Google's default total includes its AI features. Source: {source_link('Google, Search Analytics query', API)}, read {READ}."),
            ("Can Google Analytics show clicks from AI Overviews?",
             "Not in its AI Assistant channel, which leaves out AI Overviews and AI Mode. Use the Generative AI performance report in Search Console."),
        ],
    )


def build_all() -> list[Path]:
    return [build()]
