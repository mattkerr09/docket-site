#!/usr/bin/env python3
"""/tools/ai-crawler-checker/: the free AI crawler checker.

Matthew, 2026-09-28: "look at the top performing pages for outlier and see
what we can use to help the other pages and other sites". Outlier's traffic
comes from plain questions about giant brands; Docket's version of that ends
in something a visitor can use without buying anything, which is this page.

HOW IT WORKS. The browser cannot read another site's robots.txt, so the form
asks our Worker (workers/ai-crawler-check/ in this repo, deployed from the Mac)
to fetch it and evaluate it with a port of Docket's own RFC 9309 parser. The
crawler list, owners, purposes and impacts are the engine's own table
(data/ai-agents.json, collected from seo_engine.robots.AI_USER_AGENTS), so the
free tool and the product cannot disagree about who is checked or what a block
costs. Two search crawlers are added here because the questions people ask
about AI Overviews and Copilot are answered by them, not by an AI token.

HONEST LIMITS are on the page, not in a footnote: it reads robots.txt and
nothing else. A CDN or firewall that refuses crawlers is invisible to it, and
the survey figure below says how often that happens.
"""
from __future__ import annotations


import html
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import facts as F  # noqa: E402
from tools_free import audit_next, how_it_works  # noqa: E402
from crawler_fix import FIX_JS, search_names as _search_names  # noqa: E402
from brand import SHORT  # noqa: E402
from comparisons import CHECKED_HUMAN, SEO_AUDIT_RANGE, _verified_note, source_link  # noqa: E402
from render import (BASE, DATA, HAS_SAMPLE, N_CHECKS, PRICE_COMPACT, SAMPLE_REPORT, price_req_html,  # noqa: E402
                    buy_block, checkout_url, render)

#: The Worker the form calls. `workers/ai-crawler-check/wrangler.toml` names it.
CHECKER_ENDPOINT = "https://ai-crawler-check.kerrco.workers.dev/check"
#: A shared result (CEO, 2026-10-21: a free tool earns links when a result can be passed on): this page with
#: ?d=<host>, which runs the check again in the visitor's browser. Nothing is stored to make it work; the
#: canonical stays the bare page, and the Worker's own per-IP limit and ten-minute cache apply as for any check.
SHARE_BASE = BASE + "/tools/ai-crawler-checker/"
SURVEYED_HUMAN = "August 2026"

#: The two search crawlers that decide the AI-feature questions. Worded from
#: what this site already publishes: Google's AI features follow Googlebot
#: (the engine's Google-Extended entry, quoting Google), and Copilot crawls as
#: Bingbot (/index/ai-directives/).
SEARCH_CRAWLERS = {
    "Googlebot": {"owner": "Google", "purpose": "search index",
                  "impact": "Google Search, including AI Overviews and AI Mode, which follow "
                            "your Googlebot rules rather than any AI-specific token."},
    "Bingbot": {"owner": "Microsoft", "purpose": "search index",
                "impact": "Bing search. Microsoft's Copilot assistant crawls as Bingbot, so "
                          "this is the rule it reads."},
}

#: Purposes that decide whether an assistant can find and cite a page, as
#: opposed to learning from it.
CITATION_PURPOSES = {"search index", "live fetch", "grounding"}


def _crawlers() -> list[dict]:
    table = json.loads((DATA / "ai-agents.json").read_text())["agents"]
    rows = [{"name": k, **v} for k, v in {**SEARCH_CRAWLERS, **table}.items()]
    for r in rows:
        r["side"] = "cite" if r["purpose"] in CITATION_PURPOSES else "train"
    order = {"Google": 0, "Microsoft": 1, "OpenAI": 2, "Anthropic": 3, "Perplexity": 4}
    rows.sort(key=lambda r: (r["side"] != "cite", r["name"] not in SEARCH_CRAWLERS,
                             order.get(r["owner"], 9), r["owner"], r["name"].lower()))
    return rows


def _table(rows: list[dict], side: str) -> str:
    out = ['<div class="wrap-tbl"><table class="cmp checker-table">',
           '<thead><tr><th>Crawler</th><th>Who</th><th>What a block costs you</th>'
           '<th>Your site</th></tr></thead><tbody>']
    for r in rows:
        if r["side"] != side:
            continue
        out.append(f'<tr data-agent="{html.escape(r["name"])}"><td><code>{html.escape(r["name"])}</code></td>'
                   f'<td>{html.escape(r["owner"])}</td><td>{html.escape(r["impact"])}</td>'
                   f'<td class="verdict"></td></tr>')
    out.append('</tbody></table></div>')
    return "".join(out)


def checker() -> Path:
    rows = _crawlers()
    n = len(rows)
    agents = ",".join(r["name"] for r in rows)
    search_names = _search_names(rows)
    surveyed = F._d()["attempted"]
    edge_denied = F.directives_edge_denied()
    edge_pct = round(100 * edge_denied / surveyed, 2)
    next_step = audit_next("tools-checker-result", what="one file, read for one page")
    next_step = next_step.replace("</p>", f"""</p>
  <p>Save thousands by doing it yourself: an audit is quoted at {SEO_AUDIT_RANGE} ({source_link("SEOProfy", "https://seoprofy.com/blog/seo-audit-pricing/")}, read {CHECKED_HUMAN['audit-agency-prices-checker']}). Check Engine is {PRICE_COMPACT}.</p>
  {_verified_note("audit-agency-prices-checker", closing="Prices vary with the work and the site.")}""", 1)

    body = f"""
<p class="lede">Type your address. The checker reads your robots.txt the way the crawlers do and
shows, for each of the {n} crawlers below, whether it may fetch your page. The ones that decide
whether ChatGPT, Claude, Perplexity, Google's AI Overviews and Copilot can find and quote you come
first, and the ones that only collect training data come second.</p>

<form class="checker-form" id="checker" autocomplete="off" novalidate>
  <label for="checker-url">Website address</label>
  <div class="checker-row">
    <input id="checker-url" name="url" type="text" inputmode="url" placeholder="yourbusiness.com"
           spellcheck="false" required>
    <button class="btn" type="submit">Check my site</button>
  </div>
  <p class="checker-status" id="checker-status" role="status" aria-live="polite"></p>
</form>

<div class="checker-share" id="checker-share" hidden>
  <p><strong>Share this result.</strong> The link runs the check again when it is opened, so it shows your
  file as it is that day.</p>
  <div class="checker-share-row"><input id="share-url" type="text" readonly aria-label="Link to this result">
    <button class="btn-ghost" type="button" data-copy="share-url" data-what="link">Copy link</button></div>
  <p><strong>Show visitors you checked.</strong> Paste this on your site. It links to the live result and says
  only that the check was made with Docket, not what it found.</p>
  <textarea id="share-badge" readonly rows="3" aria-label="Badge code to paste on your site"></textarea>
  <div class="checker-share-row"><button class="btn-ghost" type="button" data-copy="share-badge"
    data-what="badge">Copy badge code</button><span id="share-preview"></span></div>
</div>

{how_it_works([
    f"Each of the {n} crawlers, allowed or blocked, with the ones that let an assistant quote you first",
    "The robots.txt line behind each answer",
    "A link to share the result, and a badge for your site that links to it",
], free="Nothing to install, and no account to make.",
   steps=["Type your website's address, or any page on it.", "Press <strong>Check my site</strong>.",
          "Read which crawlers may fetch it, the ones that let assistants quote you at the top."],
   step_up=(f'Your rules, read once. <a href="/download/">Docket</a> checks robots.txt rules for '
            f"{F.ai_agents()} AI crawlers across your site. A separate check requests your homepage as "
            f"{len(F.probes()['ai'])} AI crawlers plus {F.probes()['search']} to find server refusals "
            f"the file cannot show, among its {N_CHECKS} checks."))}
<div id="checker-fix" hidden>
  <h2>How to fix it</h2>
  <p id="checker-fix-google" hidden>Your robots.txt blocks Googlebot as well, so start there: removing that block lets these crawlers in too. Then, if you want to refuse model training, add Disallow groups for the training crawlers only.</p>
  <div id="checker-fix-wildcard" hidden>
    <p>These crawlers are blocked by your * rule. Add these lines to your robots.txt. A group that names a crawler beats the * rule for that crawler.</p>
    <pre id="checker-fix-snippet"></pre>
    <button class="btn-ghost" type="button" data-copy="checker-fix-snippet" data-what="fix">Copy</button>
  </div>
  <p id="checker-fix-name" hidden></p>
  <p id="checker-fix-server" hidden></p>
  <p>This reads your robots.txt only. A firewall or CDN can still refuse a crawler that robots.txt allows, and no robots.txt check can see that.</p>
</div>
{next_step}

<h2>Crawlers that decide whether AI can cite you</h2>
<p>Block one of these and that assistant cannot read your pages when it answers a question, so it
cannot quote or link you. The exception is a fetch a user starts: some operators say those may not
follow robots.txt, and each row says which. For most businesses these should be open.</p>
{_table(rows, "cite")}

<h2>Crawlers that collect training data</h2>
<p>These gather text to train future models. Blocking them is a reasonable choice for many
publishers, and it does not stop an assistant from finding and citing you through the crawlers
above.</p>
{_table(rows, "train")}

<h2>What this checker cannot see</h2>
<p>It reads one file, and robots.txt is a request, not a lock. Four things it cannot tell you:</p>
<ul>
<li><strong>Whether your server or CDN lets the crawler in.</strong> A firewall, a bot-protection
setting or a CDN rule can refuse a crawler that robots.txt welcomes. In Docket's {SURVEYED_HUMAN}
survey of the Tranco top {surveyed:,}, <strong>{edge_denied:,} hosts ({edge_pct}%)</strong> refused a
self-identifying bot outright before any robots rule applied.</li>
<li><strong>Tags on the page itself.</strong> A <code>noindex</code> or <code>nosnippet</code> in the
page or its headers limits what a search engine may show, and robots.txt says nothing about it.</li>
<li><strong>Pages that need JavaScript to show their text.</strong> Most AI crawlers do not run it, so a
page can be open to them and still look empty.</li>
<li><strong>What a crawler actually does.</strong> The file asks; well-behaved crawlers obey. It is not
enforcement.</li>
</ul>
<p>It checks the path you type, or your homepage if you type none. Rules for other sections of your
site can differ.</p>
<p>To identify a visitor in your logs, see <a href="/ai-crawlers/exasearchbot/">what an ExaSearchBot header can prove</a>.</p>

<h2>How it reads the file</h2>
<p>The rules follow RFC 9309, the robots.txt standard, and match the parser inside Docket, so the
two give the same answer for the same file. A crawler obeys every group that names it; only if none
does, it obeys the <code>*</code> groups. The longest matching rule wins, and <code>Allow</code>
wins a tie. If your server answers robots.txt with a server error, crawlers stay out entirely; if
it answers "not found", they may crawl everything.</p>
<p>Before writing a named group, <a href="/ai-crawlers/keenablebot/">check the difference between KeenableBot and Keenable-User</a>.</p>
<p>The checker fetches only your robots.txt, names itself in the request, keeps a copy for a few
minutes so repeated checks do not hit your server, and stores nothing about you or your site.</p>

<h2>Sharing a result</h2>
<p>After a check, the page gives you a link to it, such as
<code>/tools/ai-crawler-checker/?d=yourbusiness.com</code>. Opening the link runs the check again, so the
person you send it to sees your robots.txt as it is when they look, not a saved copy. The link carries only
the address, and nothing is kept on our side to make it work.</p>
<p>It also gives you a small badge to paste on your own site. The badge says your AI crawler access was
checked with Docket and links to the live result. It does not say what the check found, so it cannot go
out of date.</p>

<h2>Checking your rules and homepage access</h2>
<p>Docket checks robots.txt rules for {F.ai_agents()} AI crawlers across your site. A separate check
requests your homepage as {len(F.probes()['ai'])} AI crawlers plus {F.probes()['search']} from your computer
and reports server refusals the file cannot show. It reads tags across the pages it crawls and
flags text that only appears after JavaScript runs. It then ranks what to fix first, next
to {F.optional_connectors_word()} optional outside checks and the rest of the audit.</p>
{buy_block("tools-ai-crawler-checker")}

<h2>Related</h2>
<ul>
<li><a href="/learn/ai-crawler-directives/">Which AI crawlers to block and which to keep</a></li>
<li><a href="/how-to/fix-ai-crawlers-blocked-by-your-cdn/">When your CDN blocks AI crawlers robots.txt allows</a></li>
<li><a href="/learn/does-noindex-stop-ai-crawlers/">Does noindex stop AI crawlers?</a></li>
<li><a href="/index/">The Docket Index: who blocks AI search crawlers</a></li>
</ul>

<script>
(function () {{
  {FIX_JS}
  var ENDPOINT = {json.dumps(CHECKER_ENDPOINT)};
  var AGENTS = {json.dumps(agents)};
  var SEARCH_NAMES = {json.dumps(search_names)};
  var SHARE = {json.dumps(SHARE_BASE)};
  var form = document.getElementById('checker');
  var input = document.getElementById('checker-url');
  var status = document.getElementById('checker-status');
  var shareBox = document.getElementById('checker-share');
  var fixBox = document.getElementById('checker-fix');
  var request = 0;
  if (!form || !window.fetch) return;
  function cells() {{ return document.querySelectorAll('tr[data-agent] .verdict'); }}
  function say(text) {{ status.textContent = text; }}
  // A shareable result is the address and nothing else: ?d=<host>, re-checked when opened.
  // Only a plain host name is accepted, so nothing a link carries reaches the page as markup.
  var HOST = /^(?=.{{1,253}}$)[a-z0-9](?:[a-z0-9-]*[a-z0-9])?(?:\.[a-z0-9](?:[a-z0-9-]*[a-z0-9])?)+$/;
  function badge(url) {{
    return '<a href="' + url + '" style="display:inline-block;padding:5px 10px;border:1px solid #14b8a6;' +
      'border-radius:6px;background:#f0fdfa;color:#115e59;font:600 13px/1.3 system-ui,-apple-system,sans-serif;' +
      'text-decoration:none">AI crawler access checked with {SHORT}</a>';
  }}
  function share(host) {{
    if (!shareBox || !HOST.test(host)) return;
    var url = SHARE + '?d=' + host;
    document.getElementById('share-url').value = url;
    document.getElementById('share-badge').value = badge(url);
    document.getElementById('share-preview').innerHTML = badge(url);
    shareBox.hidden = false;
    try {{ history.replaceState(null, '', location.pathname + '?d=' + host + location.hash); }} catch (e) {{}}
  }}
  [].forEach.call(document.querySelectorAll('[data-copy]'), function (b) {{
    b.addEventListener('click', function () {{
      var el = document.getElementById(b.getAttribute('data-copy'));
      var value = el.value === undefined ? el.textContent : el.value;
      var done = function () {{ var t = b.textContent; b.textContent = 'Copied'; setTimeout(function () {{ b.textContent = t; }}, 1500); }};
      if (navigator.clipboard && navigator.clipboard.writeText) navigator.clipboard.writeText(value).then(done, function () {{}});
      else {{
        if (el.select) el.select();
        else {{
          var range = document.createRange();
          range.selectNodeContents(el);
          var selection = window.getSelection();
          selection.removeAllRanges();
          selection.addRange(range);
        }}
        try {{ document.execCommand('copy'); done(); }} catch (e) {{}}
      }}
      if (b.getAttribute('data-what') === 'fix') {{
        if (window.plausible) window.plausible('fix_copied');
      }} else if (window.plausible) window.plausible('Checker share', {{ props: {{ what: b.getAttribute('data-what') }} }});
    }});
  }});
  form.addEventListener('submit', function (e) {{
    e.preventDefault();
    run();
  }});
  var asked = (new URLSearchParams(location.search).get('d') || '').trim().toLowerCase();
  if (HOST.test(asked)) {{ input.value = asked; run(); }}
  function run() {{
    var current = ++request;
    fixBox.hidden = true;
    document.getElementById('checker-fix-snippet').textContent = '';
    document.getElementById('checker-fix-name').textContent = '';
    document.getElementById('checker-fix-server').textContent = '';
    var v = (input.value || '').trim();
    if (!v) {{ say('Enter your website address.'); return; }}
    [].forEach.call(cells(), function (c) {{ c.textContent = '…'; c.className = 'verdict'; }});
    say('Reading robots.txt…');
    fetch(ENDPOINT + '?url=' + encodeURIComponent(v) + '&agents=' + encodeURIComponent(AGENTS))
      .then(function (r) {{ return r.json().then(function (j) {{ return {{ ok: r.ok, j: j }}; }}); }})
      .then(function (res) {{
        if (current !== request) return;
        var j = res.j;
        var missing = j.error ? '' : noSite(j);
        if (!res.ok || j.error || missing) {{ say(j.error || missing || 'That address could not be checked.'); [].forEach.call(cells(), function (c) {{ c.textContent = ''; }}); return; }}
        var by = {{}};
        (j.results || []).forEach(function (r) {{ by[r.agent] = r; }});
        [].forEach.call(document.querySelectorAll('tr[data-agent]'), function (tr) {{
          var r = by[tr.getAttribute('data-agent')];
          var c = tr.querySelector('.verdict');
          if (j.state === 'unavailable' && (j.status === 401 || j.status === 403)) {{ c.className = 'verdict'; c.textContent = 'Unknown: the site refused this checker'; return; }}
          if (!r) {{ c.textContent = ''; return; }}
          c.className = 'verdict ' + (r.allowed ? 'yes' : 'no');
          var how = r.governedBy === 'name' ? 'named in your file' : r.governedBy === 'wildcard' ? 'by your * rules' : r.governedBy === 'status' ? 'by the server’s answer' : 'no rule applies';
          c.textContent = (r.allowed ? 'Allowed' : 'Blocked') + ': ' + how + (r.rule ? ' (' + r.rule + ')' : '');
        }});
        var fix = buildCrawlerFix(j.results || [], SEARCH_NAMES);
        fixBox.hidden = !(fix.byWildcard.length || fix.byName.length || fix.byServer.length);
        document.getElementById('checker-fix-google').hidden = !fix.googleBlocked;
        document.getElementById('checker-fix-wildcard').hidden = !fix.snippet;
        document.getElementById('checker-fix-snippet').textContent = fix.snippet;
        var named = document.getElementById('checker-fix-name');
        named.hidden = !fix.byName.length;
        named.textContent = fix.byName.length ? "Your robots.txt names these crawlers and disallows them, so this reads as a decision: " + fix.byName.join(', ') + ". If you want them to read your site, delete that crawler's Disallow line, or change it to Allow: /." : '';
        var server = document.getElementById('checker-fix-server');
        server.hidden = !fix.byServer.length;
        server.textContent = fix.byServer.length ? 'These crawlers were blocked by the way your server answered for robots.txt, not by a rule: ' + fix.byServer.join(', ') + '. Make /robots.txt answer 200 or 404.' : '';
        var msg = {{ parsed: 'Read ' + j.robots_url + '.', unavailable: (j.status === 401 || j.status === 403) ? j.robots_url + ' refused this checker (HTTP ' + j.status + '). The site may send crawlers it trusts a file this checker cannot see, so the answer is unknown.' : j.robots_url + ' was not found (HTTP ' + j.status + '), so every crawler may crawl.', unreachable: j.robots_url + ' could not be read' + (j.status ? ' (HTTP ' + j.status + ')' : '') + ', so crawlers stay out until it can.', blocked: j.note || 'That address could not be checked.' }}[j.state] || '';
        if (j.note && j.state !== 'blocked') msg += ' ' + j.note;
        if (j.warnings && j.warnings.length) msg += ' ' + j.warnings[0];
        say(msg);
        var next = document.getElementById('checker-next');
        if (next) next.hidden = false;
        if (j.state !== 'blocked' && j.robots_url) {{ try {{ share(new URL(j.robots_url).hostname); }} catch (e) {{}} }}
        if (window.plausible) window.plausible('Checker', {{ props: {{ state: j.state }} }});
      }})
      .catch(function () {{ if (current === request) say('The checker could not be reached. Try again in a minute.'); }});
  }}
}})();
</script>
"""
    return render(
        cat="tools", slug="ai-crawler-checker",
        title="AI crawler checker: can ChatGPT read your site?",
        desc=(f"Free check of your robots.txt against {n} crawlers: which let ChatGPT, Claude, "
              "Perplexity, AI Overviews and Copilot read and cite you, and which only train."),
        h1="Can AI crawlers read your site?",
        crumb='<a href="/">Docket</a> / Tools / AI crawler checker',
        body=body,
        published="2026-09-28",
        schema_type="WebPage",
        faq=[
            ("Is ChatGPT allowed to crawl my website?",
             "Check OAI-SearchBot and ChatGPT-User in the table above. OAI-SearchBot builds the "
             "index ChatGPT Search cites from, and ChatGPT-User fetches a page when someone asks "
             "about it. GPTBot is OpenAI's training crawler; blocking it does not remove you from "
             "ChatGPT's answers."),
            ("Does blocking Google-Extended keep me out of AI Overviews?",
             "No. Google-Extended governs Gemini training and grounding in Gemini Apps and Vertex "
             "AI. AI Overviews and AI Mode follow your Googlebot rules."),
            ("My robots.txt allows every AI crawler. Am I visible?",
             "Not necessarily. A CDN, firewall or bot-protection setting can refuse a crawler "
             "that robots.txt allows, and this checker cannot see that. Docket checks robots.txt "
             f"rules for {F.ai_agents()} AI crawlers. A separate check requests your homepage as "
             f"{len(F.probes()['ai'])} AI crawlers plus {F.probes()['search']} from your computer. "
             "A firewall can treat the real, verified crawler differently, so your server's own "
             "logs settle whether it was allowed through."),
        ],
    )


BUILDERS = [checker]


def build_all() -> list[Path]:
    return [b() for b in BUILDERS]


if __name__ == "__main__":
    for p in build_all():
        print(p)
