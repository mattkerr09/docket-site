"""Check the four December page updates after an offline build."""

import json
import os
import re
import subprocess
import sys
from collections import Counter
from datetime import date
from html import unescape
from pathlib import Path
from tempfile import TemporaryDirectory
from unicodedata import category

import facts as F
from render import FREE_LINE

ROOT = Path(__file__).resolve().parent.parent
SITE = ROOT / "site"
BASE = "999d1f3779d02e2888bb8d76a26a2e6d9c5a2086"
CAPTURE = ROOT / "data/real-questions-2026-11-11"
AHREFS, ROBOTS, GUIDE, FREE = PAGES = (
    "vs/ahrefs-site-audit-alternative/index.html",
    "tools/robots-txt-tester/index.html",
    "learn/seo-audit/index.html",
    "best/free-seo-audit-tools/index.html",
)
CREDITS = "What spends an Ahrefs Site Audit crawl credit?"
FIRST_CRAWL = "How do I run a first crawl with Ahrefs Site Audit?"
PAID_LIMITS = "Read both paid crawl limits"
CONTENT_AUDIT = "Is Ahrefs content audit another tool?"
EXPORT = "What can Check Engine export?"
PASTE = "How do I test a robots.txt file before it goes live?"
GOOGLE = "Where did Google's robots.txt tester go?"
SAME_AUDIT = "Are an SEO audit, a site audit and a website audit the same?"
PARTS = "What are the parts of a technical SEO audit?"
REPORT = "What a good audit report looks like"
SUMMARY = "Which free SEO audit tool fits the job?"
MEANING = "What can a free SEO audit mean?"
FREE_REPORT = "What does a free SEO audit report show?"
HEADINGS = {
    AHREFS: (CREDITS, FIRST_CRAWL, EXPORT),
    ROBOTS: (PASTE, GOOGLE),
    GUIDE: (SAME_AUDIT, PARTS, REPORT),
    FREE: (SUMMARY, MEANING, FREE_REPORT),
}
H2 = re.compile(r"<h2\b[^>]*>(.*?)</h2>", re.S)
NON_PROSE = re.compile(r"<(script|style|template)\b[^>]*>.*?</\1>", re.S)
BUILD_ID = re.compile(rb'(<meta name="build-id" content=")[0-9a-f]{12}("\x3e)')
FIGURE = re.compile(r"\d[\d,]*(?:\.\d+)?M?(?<![,])")


def visible(raw):
    return " ".join(unescape(re.sub(r"<[^>]+>", " ", NON_PROSE.sub("", raw))).split())


def sections(raw, page):
    body = raw.split("<article>", 1)[1].split("</article>", 1)[0]
    body = NON_PROSE.sub("", body)
    body = re.sub(r'<aside class="buy-strip">.*?</aside>', '', body, flags=re.S)
    headings = list(H2.finditer(body))
    names = [visible(match[1]) for match in headings]
    for name in HEADINGS[page]:
        assert names.count(name) == 1, (page, name, names.count(name))
    ends = [match.start() for match in headings[1:]] + [len(body)]
    return {name: body[match.end():end] for name, match, end in zip(names, headings, ends)}


def table_rows(raw, table_id=None):
    attrs = r"[^>]*" if table_id is None else rf'[^>]*\bid="{table_id}"[^>]*'
    body = re.search(rf"<table{attrs}>.*?<tbody>(.*?)</tbody>\s*</table>", raw, re.S)[1]
    return [[visible(cell) for cell in re.findall(r"<t[dh]\b[^>]*>(.*?)</t[dh]>", row, re.S)]
            for row in re.findall(r"<tr\b[^>]*>(.*?)</tr>", body, re.S)]


def day(value):
    return date.fromisoformat(value.split("T")[0]).strftime("%-d %B %Y")


def no_sales_copy(text, heading):
    assert not any(category(char) == "Sc" for char in text), (heading, text)
    assert not re.search(r"[–—]|\b(?:cheaper|cheapest|save|discount)\b", text, re.I), (heading, text)


def check_page(page, raw, old, seen):
    for field in (r'<link rel="canonical" href="([^"]+)"', r"<title>(.*?)</title>", r"<h1[^>]*>(.*?)</h1>",
                  r'Published <time datetime="([^"]+)"'):
        assert re.search(field, raw, re.S)[1] == re.search(field, old, re.S)[1], (page, field)
    assert re.search(r'"dateModified":\s*"2026-12-03"', raw), page
    body, previous = (value.split("<article>", 1)[1].split("</article>", 1)[0] for value in (raw, old))
    first_buy = r'<a\b[^>]*data-ev="Buy"[^>]*>.*?</a>'
    assert visible(re.search(first_buy, body, re.S)[0]) == visible(re.search(first_buy, previous, re.S)[0]), page
    assert re.search(r'href="(/buy/[^" ]*)"[^>]*data-ev="Buy"', body)[1] == re.search(
        r'href="(/buy/[^" ]*)"[^>]*data-ev="Buy"', previous)[1], page
    first_screen = lambda value: re.sub(r'<p class="byline">.*?</p>', '', H2.split(value, maxsplit=1)[0], flags=re.S)
    assert first_screen(body) == first_screen(previous), (page, "first screen")
    before, after = (len(visible(value).split()) for value in (previous, body))
    assert after - before >= 150, (page, before, after)
    for attrs, text in re.findall(r"<p\b([^>]*)>(.*?)</p>", NON_PROSE.sub("", body), re.S):
        # The byline and purchase terms are shared components, not article copy.
        if re.search(r"\b(?:byline|price-line|price-req|founding-note)\b", attrs):
            continue
        text = visible(text).casefold()
        if len(text.split()) >= 12:
            assert text not in seen, (page, seen.get(text), text)
            seen[text] = page
    return before, after


def check_ahrefs(raw, parts, audit):
    stored = F.ahrefs_credits()
    rules = stored["credit_rules"]
    help_article = stored["help_centre"][0]
    text = visible(parts[CREDITS])
    assert rules["spends_a_credit"].replace(" (OK)", " OK") in text
    assert all(item.casefold() in text.casefold() for item in rules["free_to_crawl"])
    assert rules["pay_as_you_go_off_by_default"] == ("off by default" in text)
    allowance = rules["free_credits_per_verified_project_per_month"]
    lifetime = str(rules["pay_as_you_go_credits_last_billing_months"])
    assert f"{allowance:,} credits per verified project each month" in text
    assert f"{lifetime} billing months" in text
    read, help_date = day(stored["read"]), help_article["dated_by_ahrefs"]
    assert help_article["url"] in parts[CREDITS] and help_date in text and read in text
    assert read in visible(parts[FIRST_CRAWL])
    pages = audit["stats"]["pages_crawled"]
    assert f"{pages:,} × 1 credit, or {pages * 1:,} credits" in text and "Our arithmetic" in text
    audit_date = day(audit["started_at"])
    assert audit_date in text
    fit = "fits within" if pages <= allowance else "exceeds"
    assert f"That count {fit} the free monthly allowance" in text and PAID_LIMITS in text
    plan_tables = [table for table in re.findall(r"<table\b[^>]*>.*?</table>", raw, re.S)
                   if ">Plan</th>" in table and "credits per month" in table.lower()]
    assert len(plan_tables) == 1 and plan_tables[0] in parts[PAID_LIMITS], plan_tables
    export_sentence = "The post describes using Site Audit to collect and export URLs."
    assert visible(raw).count(export_sentence) == 1 and export_sentence in visible(parts[CONTENT_AUDIT])
    # Each number is tied to a printed date, credit rule or the worked count.
    expected = (rules["spends_a_credit"], f"{allowance:,}", lifetime, help_date, read, audit_date,
                f"{pages:,}", "1", f"{pages * 1:,}")
    assert set(FIGURE.findall(text)) <= set(FIGURE.findall(" ".join(expected))), text
    assert set(FIGURE.findall(visible(parts[FIRST_CRAWL]))) == set(FIGURE.findall(read))
    cli = (CAPTURE / "cli-audit-help.txt").read_text(encoding="utf-8")
    cli_date = day(json.loads((CAPTURE / "read-times.json").read_text())["files"]["cli-audit-help.txt"]["read_at"])
    assert cli_date == audit_date
    assert set(FIGURE.findall(visible(parts[EXPORT]))) == set(FIGURE.findall(cli_date))
    formats = re.search(r"--format \{([^}]+)\}", cli)[1].split(",")
    assert all(f"<code>{name}</code>" in parts[EXPORT] for name in formats)


def check_robots(raw, sections):
    matcher = ROOT / "workers/ai-crawler-check/src/robots.js"
    file = unescape(re.search(r'<textarea id="robots-example-file"[^>]*>(.*?)</textarea>', raw, re.S)[1])
    module = re.search(r'<script type="module" id="robots-example-matcher">(.*?)</script>', raw, re.S)[1]
    assert matcher.read_text(encoding="utf-8") in module
    rows = table_rows(raw, "robots-example-results")
    assert 4 <= len(rows) <= 5 and len({row[0] for row in rows}) == len(rows), rows
    assert re.findall(r"^User-agent: (.*)$", file, re.M) == ["Googlebot", "GPTBot"]
    js = f"""import {{ parseRobots, evaluate }} from {json.dumps(matcher.as_uri())};
import {{ readFileSync }} from 'node:fs';
import assert from 'node:assert/strict';
const [file, module, rows] = JSON.parse(readFileSync(0, 'utf8'));
const agents = ['Googlebot', 'GPTBot'];
const match = (rules, address, agent) => {{
  const url = new URL(address);
  const verdict = evaluate(parseRobots(rules), agent, url.pathname + url.search);
  return (verdict.allowed ? 'Allowed' : 'Blocked') + (verdict.rule ? ' by ' + verdict.rule : ', no rule matches');
}};
for (const [url, ...answers] of rows) {{
  assert.deepEqual(answers, agents.map(agent => match(file, url, agent)), url);
}}
assert(rows.some(([, google, ai]) => google.startsWith('Allowed by Allow:') && ai.startsWith('Blocked')));
const input = {{value: file + '\\nAllow: /drafts/preview/'}};
const status = {{}};
let submit;
const form = {{addEventListener: (event, fn) => {{ assert.equal(event, 'submit'); submit = fn; }}}};
const cells = rows.map(row => ({{cells: row.map(textContent => ({{textContent}}))}}));
globalThis.document = {{
  getElementById: id => ({{'robots-example-file': input, 'robots-example': form, 'robots-example-status': status}})[id],
  querySelectorAll: () => cells,
}};
await import('data:text/javascript;base64,' + Buffer.from(module).toString('base64'));
submit({{preventDefault() {{}}}});
assert(cells.some((row, i) => row.cells[2].textContent !== rows[i][2]));
for (const {{cells: [url, ...answers]}} of cells) {{
  assert.deepEqual(answers.map(cell => cell.textContent), agents.map(agent => match(input.value, url.textContent, agent)));
}}
"""
    subprocess.run(["node", "--input-type=module", "-e", js], input=json.dumps([file, module, rows]),
                   text=True, check=True)
    facts = F.robots_txt_facts()
    assert day(facts["read"]) in visible(sections[PASTE])
    assert facts["sources"]["rfc9309"] in sections[PASTE] and facts["sources"]["google_spec"] in sections[PASTE]
    report = json.loads((ROOT / "data/gsc-robots-report.json").read_text())
    assert report["claims"][1][1] in sections[GOOGLE] and day(report["read"]) in visible(sections[GOOGLE])
    assert set(FIGURE.findall(visible(sections[GOOGLE]))) == {str(report["top_hosts"]), *FIGURE.findall(day(report["read"]))}


def check_guide(parts, audit):
    counts = Counter(row["lane_label"] for row in F.check_pages()["rows"])
    assert table_rows(parts[PARTS], "seo-audit-check-counts") == [[area, str(n)] for area, n in sorted(counts.items())]
    assert 'href="/checks/"' in parts[PARTS]
    assert day(audit["started_at"]) in visible(parts[REPORT]) and audit["version"] in visible(parts[REPORT])
    findings = [row for row in audit["plan"] if row["check_id"] in {"ai.weak_sameas", "cvr.message_mismatch"}]
    assert table_rows(parts[REPORT], "seo-audit-report-example") == [
        [row["title"].replace("recognised", "recognized"), row["detail"], ", ".join(row["urls"])] for row in findings
    ]


def check_free(raw, parts):
    rows = table_rows(parts[SUMMARY], "free-audit-summary")
    tools = ["Screaming Frog", "Ahrefs Free", "Semrush free account", "Google URL Inspection live test",
             "Check Engine desktop app", "Check Engine SEO checker", "Check Engine SEO Chrome add-on",
             "Seobility SEO Checker", "SEOptimer", "PageSpeed Insights"]
    assert [row[0] for row in rows] == tools and all(len(row) == 5 and all(row) for row in rows), rows
    sys.path.insert(0, str(ROOT / "scripts/articles"))
    from best_free import FREE_CREDITS, READ, READINGS, _MORE_FREE

    assert [row[-1] for row in rows[:4]] == [READ] * 4
    assert [row[-1] for row in rows[-3:]] == [item[-1] for item in _MORE_FREE]
    assert rows[0][2] in READINGS["rq-screaming-frog"][0][0]
    assert f"{FREE_CREDITS:,}" in rows[1][2]
    assert rows[2][2].split(".")[0] in READINGS["rq-semrush"][1][0]
    free = FREE_LINE.partition(". Pro:")[0].removeprefix("Free: ")
    assert rows[4][2] == f"{free[0].upper()}{free[1:]}. The full plan needs a license."
    trial = re.search(r"\d+-day free trial", _MORE_FREE[1][1])[0]
    assert trial in rows[8][2]
    run = json.loads((ROOT / "data/free-run.json").read_text())
    example, description, _ = parts[FREE_REPORT].split("</p>", 2)
    result = visible(example)
    assert day(run["date"]) in rows[4][-1] and day(run["date"]) in result
    assert run["target"] in result and str(run["score"]) in result and run["shown"] in result
    assert set(FIGURE.findall(result)) == set(FIGURE.findall(f'{day(run["date"])} {run["score"]}'))
    current = FREE_LINE.replace("top problem", "main problem")
    assert visible(description).endswith(f"{current} The free result is a starting point, not the full paid report.")
    assert not re.search(r"<blockquote\b", raw, re.I)
    no_sales_copy(result, FREE_REPORT)


def check_other_outputs():
    # The pinned checkout's generated files predate the search exclusions and check merges.
    # Replay the base build so these existing changes do not look like edits from this job.
    with TemporaryDirectory(prefix="earners-base-") as tmp:
        scratch = Path(tmp)
        archive = scratch / "base.tar"
        subprocess.run(["git", "archive", "--output", str(archive), BASE, "data", "scripts", "site", "workers"],
                       cwd=ROOT, check=True)
        subprocess.run(["tar", "-xf", str(archive), "-C", str(scratch)], check=True)
        env = dict(os.environ, DOCKET_SKIP_BRAND_ASSETS="1")
        result = subprocess.run([sys.executable, "-B", "scripts/build.py"], cwd=scratch, env=env,
                                capture_output=True, text=True)
        assert result.returncode == 0, result.stderr
        baseline = scratch / "site"
        files = {path.relative_to(SITE).as_posix() for path in SITE.rglob("*") if path.is_file()}
        assert files == {path.relative_to(baseline).as_posix() for path in baseline.rglob("*") if path.is_file()}
        changed = []
        for name in sorted(files - set(PAGES) - {"sitemap.xml"}):
            before = (baseline / name).read_bytes()
            after = (SITE / name).read_bytes()
            if name.endswith(".html"):
                before, after = (BUILD_ID.sub(rb"\g<1>BUILD\2", value) for value in (before, after))
            if before != after:
                changed.append(name)
        assert not changed, ("other built output changed", changed)
        sitemap_pattern = rb"(<loc>[^<]*/(?:" + b"|".join(
            name.removesuffix("index.html").encode() for name in PAGES) + rb")</loc><lastmod>)[^<]+"
        before, after = (re.sub(sitemap_pattern, rb"\1DATE", (folder / "sitemap.xml").read_bytes())
                         for folder in (baseline, SITE))
        assert before == after, "sitemap changed outside the four existing entries"


if __name__ == "__main__":
    audit = json.loads((CAPTURE / "audit.json").read_text())
    seen = {}
    counts = []
    built, parts = {}, {}
    for page in PAGES:
        built[page] = (SITE / page).read_text(encoding="utf-8")
        old = subprocess.check_output(["git", "show", f"{BASE}:site/{page}"], cwd=ROOT, text=True)
        counts.append(check_page(page, built[page], old, seen))
        parts[page] = sections(built[page], page)
        for heading in HEADINGS[page]:
            if heading != FREE_REPORT:  # The existing paid offer follows the new report example.
                no_sales_copy(heading + " " + visible(parts[page][heading]), heading)
    check_ahrefs(built[AHREFS], parts[AHREFS], audit)
    check_robots(built[ROBOTS], parts[ROBOTS])
    check_guide(parts[GUIDE], audit)
    check_free(built[FREE], parts[FREE])
    stale = "how many problems in each category"
    for path in SITE.rglob("*.html"):
        raw = path.read_text(encoding="utf-8")
        assert stale not in raw.casefold() and stale not in visible(raw).casefold(), path.relative_to(SITE)
    check_other_outputs()
    print("DEEPEN EARNERS 2026-12 ok: word counts " + ", ".join(f"{old} to {new}" for old, new in counts))
