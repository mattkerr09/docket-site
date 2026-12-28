#!/usr/bin/env python3
"""A claim about a rival must name its source and the day it was read.

Every `/vs/` page on this site quotes the vendor and links the page it came
from, under a "Checked 10 August 2026" note. The homepage did not. It said:

    "Four things crawler tools ignore."
    "Technical SEO is table stakes, and it is all most tools do. These four are
     where the money actually leaks — and each one is a separate subscription
     anywhere else."

Unsourced, undated, on the page with more traffic than every comparison page
combined — and wrong on its sharpest point. Screaming Frog's own user guide,
read 2026-08-13:

    "The user-agent configuration allows you to switch the user-agent of the
     HTTP requests made by the SEO Spider and which robots.txt directives are
     followed."

That is the AI-crawler question, answerable one agent at a time, in a tool we
told the reader ignores it. The homepage now concedes it and says what Docket
adds instead: every crawler in one pass, and the server's actual response
compared against the file — a CDN rule blocking GPTBot is invisible in a
robots.txt that permits it.

**What this gate checks**, on the built HTML rather than the generator, because
the built HTML is what a reader gets:

  1. Any page naming a rival in a comparative sentence carries a check date.
  2. Every claim recorded in `comparisons.VERIFIED` has a source URL.
  3. The homepage's four-lane section still concedes the user-agent capability.

It deliberately does NOT try to judge whether a claim is true — no gate can.
It enforces that a reader can go and check, which is the part that decays
silently.
"""
from __future__ import annotations

from brand import SHORT

import ast
import json
import re
import subprocess
import sys
import hashlib
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SITE = ROOT / "site"
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "scripts" / "articles"))

#: Rivals this site names. Kept here rather than derived from VERIFIED so a new
#: name appearing in prose without an entry is caught rather than excused.
RIVALS = ("Screaming Frog", "Sitebulb", "Ahrefs", "Semrush", "Lighthouse",
          "Search Console", "Sitechecker", "SEOptimer", "Ubersuggest", "Scrutiny",
          "Netpeak", "LibreCrawl")

#: Only the unambiguous superiority claims — an assertion that a named rival
#: LACKS something, or that Docket alone has it.
#:
#: The first version of this list also held "cannot", "does not", "never" and
#: "unlike". It failed 23 pages, and reading them showed why: most were
#: concessions. "Screaming Frog and Sitebulb are both better crawlers than
#: Docket by several measures" and "Docket does not attempt that scale" are
#: sentences this site should be proud of, and a gate that demands a citation
#: for praising a rival is a gate someone comments out on a Friday.
#:
#: What is left is the class that was actually wrong: "crawler tools ignore".
#: A reader cannot check "ignores" without being told where to look.
COMPARATIVE = re.compile(
    rf"\b(ignores?|ignored|no other tool|the only tool|only {re.escape(SHORT)}|"
    r"nothing else does|no one else)\b", re.I)

#: The concession that must survive. If someone tightens this sentence back
#: into "crawler tools ignore AI search", the gate says so.
CONCESSION = "switch agent and follow that agent"


def _text(html: str, *, chrome: bool = True) -> str:
    """Visible text. With `chrome=False`, the nav and footer are removed first.

    Every page on this site carries "Compare · vs Screaming Frog · vs Sitebulb ·
    vs Ahrefs · vs Semrush" in its footer. The first version of this gate read
    that as fifty pages making undated comparative claims, because a rival's
    name sat within 260 characters of an unrelated "does not" in the body.

    That is the same error this project just corrected in the product itself —
    a link's meaning read out of chrome rather than content — arrived at
    independently, in a gate written to catch exactly this class of mistake.
    """
    html = re.sub(r"<(script|style).*?</\1>", " ", html, flags=re.S | re.I)
    if not chrome:
        html = re.sub(r"<(nav|footer|header)\b.*?</\1>", " ", html,
                      flags=re.S | re.I)
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))



#: Where the dated facts live. Read out of git rather than off disk, because the
#: question is *when* a fact changed, and only the history knows that.
CLAIMS_SOURCE = "scripts/articles/comparisons.py"

# Pages outside /vs/ that require their own VERIFIED note, even when their
# comparison uses plain facts and does not match the superiority patterns.
VERIFIED_PAGES = {
    "ai-assistants-mcp": "ai-assistants/index.html",
    "audit-agency-prices-pricing": "pricing/index.html",
    "audit-agency-prices-checker": "tools/ai-crawler-checker/index.html",
}



#: A recurring charge, in any of the shapes these tables use.
_RECURRING = re.compile(r"/\s?(?:mo|yr|month|year)\b|per\s+(?:month|year)|billed\s+(?:month|year)", re.I)
#: Docket's model, stated the way the tables state it.
_ONE_TIME = re.compile(r"one[-\s]?time|paid once|\bonce\b", re.I)


def _rival_rows():
    """competitors.csv as {name: row}. Read here rather than imported so this gate
    does not depend on render.py having been loaded."""
    import csv as _csv
    path = ROOT / "data" / "competitors.csv"
    return {r["name"]: r for r in _csv.DictReader(path.open())}


def _cells(row_html: str) -> list:
    return [re.sub(r"<[^>]+>", "", c).strip()
            for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", row_html, re.S)]


def _cmp_tables(html: str):
    """(header cells, [row cells]) for every comparison table on a page."""
    for table in re.findall(r"<table[^>]*class=\"cmp\".*?</table>", html, re.S):
        rows = re.findall(r"<tr>(.*?)</tr>", table, re.S)
        if not rows:
            continue
        yield _cells(rows[0]), [_cells(r) for r in rows[1:]]


def _verified_at(src: str):
    """`VERIFIED` as it stood in one revision, or None if this revision predates it.

    `ast.literal_eval` rather than importing: an old revision may not import at
    all under today's interpreter, and running it would be worse than skipping.
    """
    try:
        tree = ast.parse(src)
    except SyntaxError:
        return None
    for node in tree.body:
        name = None
        if isinstance(node, ast.Assign) and isinstance(node.targets[0], ast.Name):
            name = node.targets[0].id
        elif isinstance(node, ast.AnnAssign) and isinstance(node.target, ast.Name):
            name = node.target.id
        if name == "VERIFIED" and node.value is not None:
            try:
                return ast.literal_eval(node.value)
            except (ValueError, TypeError):
                return None
    return None


def _wording(value):
    """What a fact SAYS, for comparing revisions: case and sentence punctuation
    dropped, numbers kept exactly.

    2026-10-05: a copy pass turned em-dashes into commas, colons and brackets
    across the comparison pages, and this gate read every vendor's facts as
    edited that day, after the date the page says they were read. Nothing a
    vendor states had changed. A change of word or number still counts:
    "1.5M" and "100,000" keep their dot and comma, because those sit between
    digits."""
    if isinstance(value, str):
        v = value.lower().replace("&mdash;", " ")
        v = re.sub(r"[—–:;()\[\]\"'“”‘’]", " ", v)
        v = re.sub(r"(?<!\d)[.,]|[.,](?!\d)", " ", v)
        return " ".join(v.split())
    if isinstance(value, (list, tuple)):
        return tuple(_wording(x) for x in value)
    if isinstance(value, dict):
        return {k: _wording(x) for k, x in value.items()}
    return value


#: Fact sets BUILT AT IMPORT TIME from a Python module (best_compared_sources.py: sf-alternatives, wl-tools,
#: wordpress-compared since 20 Nov 2026) have no literal in any past revision of CLAIMS_SOURCE and no data file to
#: replay, so the gate read them as "edited today" on every day after their read date and refused every deploy. Their
#: wording is fingerprinted here instead: while the fingerprint equals the recorded one, the last-edit day is the recorded
#: day; a changed wording is an edit today. Refresh after a REAL re-read or edit:
#:     python3 scripts/verify_competitive_claims.py --write-baseline YYYY-MM-DD
WORDING_BASELINE = ROOT / "data" / "claims-wording-baseline.json"


def _wording_hash(facts) -> str:
    return hashlib.sha256(json.dumps(_wording(facts), sort_keys=True, default=str).encode()).hexdigest()[:16]


def _write_baseline(day: str, keys) -> None:
    from articles import comparisons
    record = {k: {"hash": _wording_hash(comparisons.VERIFIED[k]), "day": day} for k in keys}
    WORDING_BASELINE.write_text(json.dumps(record, indent=1, sort_keys=True) + "\n", encoding="utf-8")


def _facts_last_edited(current, data_sets=None):
    """Per competitor, the day its fact list last changed. (edits, unreadable).

    A revision that cannot be read is *reported*, never skipped silently — an
    edit hiding in an unparsed revision is exactly the failure this rule is for,
    and a gate that finds nothing has to say how much it could see.
    """
    log = subprocess.run(
        ["git", "-C", str(ROOT), "log", "--format=%H %cI", "--reverse", "--", CLAIMS_SOURCE],
        capture_output=True, text=True)
    edits, unreadable, previous, seen = {}, [], {}, 0
    for line in log.stdout.strip().splitlines():
        sha, iso = line.split()
        blob = subprocess.run(["git", "-C", str(ROOT), "show", f"{sha}:{CLAIMS_SOURCE}"],
                              capture_output=True, text=True).stdout
        verified = _verified_at(blob)
        if verified is None:
            # Every revision before the table existed is a true no-op, not a hole.
            if "VERIFIED" in blob:
                unreadable.append(f"{sha[:8]} {iso[:10]}")
            continue
        seen += 1
        for key, facts in verified.items():
            if previous.get(key) != _wording(facts):
                edits[key] = iso[:10]
                previous[key] = _wording(facts)
    # An edit sitting in the working tree has not been committed yet, so its day
    # is today — which is the case a deploy is most likely to be publishing.
    data_sets = data_sets or {}
    if seen:
        baseline = json.loads(WORDING_BASELINE.read_text(encoding="utf-8")) if WORDING_BASELINE.is_file() else {}
        for key, facts in current.items():
            if key in data_sets:
                continue  # replayed from its data file below
            if key not in previous and key in baseline:
                # built at import time: dated by its recorded fingerprint, never by "no history, so today"
                rec = baseline[key]
                edits[key] = rec["day"] if rec.get("hash") == _wording_hash(facts) else date.today().isoformat()
                continue
            if previous.get(key) != _wording(facts):
                edits[key] = date.today().isoformat()
    for key, (path, build) in data_sets.items():
        revisions = subprocess.run(
            ["git", "-C", str(ROOT), "log", "--format=%H %cI", "--reverse", "--", path],
            capture_output=True, text=True).stdout.strip().splitlines()
        history = []
        for line in revisions:
            sha, iso = line.split(" ", 1)
            blob = subprocess.run(["git", "-C", str(ROOT), "show", f"{sha}:{path}"],
                                  capture_output=True, text=True).stdout
            history.append((iso[:10], blob))
        working = (ROOT / path).read_text(encoding="utf-8") if (ROOT / path).is_file() else None
        day, bad = _replay_data_set(history, working, build, date.today().isoformat())
        unreadable.extend(f"{path} {b}" for b in bad)
        if day:
            edits[key] = day
            seen += 1
    return edits, unreadable, seen


def _replay_data_set(history, working, build, today):
    """(day the claim list last changed, [unreadable revisions]) for a claim set built from a data file.

    `history` is [(committed day, file text)] oldest first and `working` the text on disk. Wording is
    compared the way the VERIFIED literal is, so a restyle is not an edit. A change sitting in the
    working tree has not been committed, so its day is today."""
    day, bad, previous = None, [], None
    for iso, blob in history:
        try:
            facts = _wording(build(json.loads(blob)))
        except (ValueError, KeyError, TypeError):
            bad.append(iso)
            continue
        if previous is not None and facts != previous:
            day = iso
        previous = facts
    if working is not None:
        try:
            if previous is not None and _wording(build(json.loads(working))) != previous:
                day = today
        except (ValueError, KeyError, TypeError):
            bad.append("working tree")
    return day, bad


def _stale_dates(verified, advertised, edited):
    """The rule, pure, so `--self-check` can plant a wrong date straight into it."""
    out = []
    for key in sorted(verified):
        adv, day = advertised.get(key), edited.get(key)
        if not adv or not day or day <= adv:
            continue
        out.append(
            f"{key}: the page tells a reader these facts were read on {adv}, but "
            f"the facts themselves were last edited on {day}. Move the date to the "
            f"day you actually re-read the vendor, or revert the edit. A date that "
            f"stays put while the sentence under it changes is a false date about "
            f"somebody else's product.")
    return out


def _self_check() -> int:
    """Plant a wrong date and require the rule to catch it.

    A gate whose whole output is "0 stale" is indistinguishable from a gate that
    cannot see, which is how a date check passes a site with 53 rotten dates on it.
    """
    one = [("a claim", "https://example.invalid/")]
    caught = _stale_dates({"planted": one}, {"planted": "2026-08-10"}, {"planted": "2026-08-24"})
    clean = _stale_dates({"planted": one}, {"planted": "2026-08-10"}, {"planted": "2026-08-10"})
    same_day = _stale_dates({"planted": one}, {"planted": "2026-08-24"}, {"planted": "2026-08-24"})
    # Punctuation and case are not a vendor's facts; a word or a number is.
    said = "plans are metered on crawled URLs per month — Lite 100,000, Advanced 1.5M"
    restyled = "Plans are metered on crawled URLs per month: Lite 100,000, Advanced 1.5M"
    renumbered = "plans are metered on crawled URLs per month — Lite 100,000, Advanced 15M"
    reworded = "plans are metered on crawled pages per month — Lite 100,000, Advanced 1.5M"
    wording_ok = (_wording(said) == _wording(restyled) and _wording(said) != _wording(renumbered)
                  and _wording(said) != _wording(reworded))
    # A claim set built from a data file: a changed fact is dated by the revision that changed it, a
    # restyle is not an edit, an untouched file is no edit however many days pass, and an uncommitted
    # change is today. The first of these is what a deploy a day after the read date used to get wrong.
    def _build(d):
        return [(f"{r['name']}: {r['price']}", "https://example.invalid/") for r in d["rows"]]

    def _txt(price, name="Tool"):
        return json.dumps({"rows": [{"name": name, "price": price}]})

    same, _ = _replay_data_set([("2026-10-01", _txt("$10 once")), ("2026-10-05", _txt("$10 once"))],
                               _txt("$10 once"), _build, "2026-10-20")
    changed, _ = _replay_data_set([("2026-10-01", _txt("$10 once")), ("2026-10-05", _txt("$12 once"))],
                                  _txt("$12 once"), _build, "2026-10-20")
    restyled, _ = _replay_data_set([("2026-10-01", _txt("$10 once")), ("2026-10-05", _txt("$10 Once."))],
                                   _txt("$10 once"), _build, "2026-10-20")
    pending, _ = _replay_data_set([("2026-10-01", _txt("$10 once"))], _txt("$15 once"), _build, "2026-10-20")
    _, bad = _replay_data_set([("2026-10-01", "not json")], None, _build, "2026-10-20")
    replay_ok = (same is None and changed == "2026-10-05" and restyled is None
                 and pending == "2026-10-20" and bad == ["2026-10-01"])
    ok = len(caught) == 1 and not clean and not same_day and wording_ok and replay_ok
    print("SELF-CHECK " + ("ok — a fact edited after its date fails; edited on or "
                           "before it passes" if ok else "FAIL — the rule does not fire"))
    return 0 if ok else 1


def _agency_rows_are_sourced(home_html: str) -> list:
    """Rule 7: every agency figure on the page is a dated, sourced row.

    ⚠️ WRITTEN AFTER SHIPPING THE BUG IT CATCHES, WHICH IS THE POINT. Adding a
    thousands separator to `data/agencies.csv` put a COMMA INSIDE AN UNQUOTED
    CSV FIELD. The column split: `checked` became "000)" and `source` became
    the note. The homepage would have published "published 000)" where a date
    goes — and `build.py` exited 0, `verify_numbers` passed, and this file
    passed, because agencies are not in `competitors.csv` and no rule had ever
    looked at them.

    A price beside our own price reads as current forever, which is why the
    competitor rows have carried a date for weeks. These now carry one too, and
    the check is on the PARSED row rather than the file's text, so a shifted
    column fails instead of being read as a value.
    """
    import csv
    bad = []
    path = ROOT / "data" / "agencies.csv"
    with path.open() as fh:
        reader = csv.DictReader(fh)
        expected = list(reader.fieldnames or [])
        rows = list(reader)
    if not rows:
        return ["agencies.csv has no rows"]
    for row in rows:
        slug = row.get("slug") or "?"
        if row.get(None):
            bad.append(f"{slug}: more fields than the {len(expected)} declared columns — "
                       f"an unquoted comma has shifted every value after it")
            continue
        if any(row.get(c) is None for c in expected):
            bad.append(f"{slug}: fewer fields than columns")
            continue
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", (row.get("checked") or "").strip()):
            bad.append(f"{slug}: 'checked' is {row.get('checked')!r}, not an ISO date")
        if not (row.get("source") or "").startswith("http"):
            bad.append(f"{slug}: 'source' is {(row.get('source') or '')[:40]!r}, not a URL")
        if not (row.get("amount") or "").strip().isdigit():
            bad.append(f"{slug}: 'amount' is {row.get('amount')!r}, not a bare integer")

    # Any agency amount printed on the homepage must come from a row above.
    text = _text(home_html)
    known = {"${:,}".format(int(r["amount"])) for r in rows
             if (r.get("amount") or "").strip().isdigit()}
    if known and not any(k in text for k in known):
        return bad  # the block is not on this page; nothing further to check
    for row in rows:
        if not (row.get("amount") or "").strip().isdigit():
            continue
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", (row.get("checked") or "").strip()):
            continue  # already reported above
        money = "${:,}".format(int(row["amount"]))
        day = date.fromisoformat(row["checked"])
        shown = {day.isoformat(), f"{day:%B} {day.day}, {day.year}", f"{day.day} {day:%B} {day.year}"}
        if money in text and not any(words in text for words in shown):
            bad.append(f"{row['slug']}: the homepage prints {money} without its "
                       f"{row.get('checked')!r} date anywhere on the page")
    return bad


def main() -> int:
    if "--self-check" in sys.argv:
        return _self_check()

    failures: list[str] = []

    try:
        import comparisons
    except Exception as exc:                      # pragma: no cover - import guard
        print(f"COMPETITIVE FAIL — cannot import comparisons: {exc}", file=sys.stderr)
        return 1

    # 2. Every recorded claim has a source.
    for key, claims in comparisons.VERIFIED.items():
        for claim, source in claims:
            if not source.startswith("http"):
                failures.append(f"{key}: claim has no source URL — {claim[:60]}")
            if not claim.strip():
                failures.append(f"{key}: empty claim against {source}")

    home = SITE / "index.html"
    if not home.exists():
        print("COMPETITIVE FAIL — site/index.html not built", file=sys.stderr)
        return 1
    home_html = home.read_text()

    # 3. The concession survives.
    if CONCESSION not in _text(home_html):
        failures.append(
            "the homepage no longer concedes that a crawler can check robots "
            "directives per user-agent — Screaming Frog's user guide says it "
            "can, and saying otherwise is the error this gate exists for")

    # 7. Agency figures are dated and sourced like every other outside price.
    failures.extend(_agency_rows_are_sourced(home_html))

    # 1. Comparative sentences carry a date.
    checked = comparisons.HOME_CLAIM_CHECKED_HUMAN
    pages = sorted(SITE.rglob("index.html"))
    unsourced: list[str] = []
    for page in pages:
        text = _text(page.read_text(), chrome=False)
        # Sentence, not proximity. A ±260-character window failed a page whose
        # only "ignore" was "saying so would train you to ignore the check",
        # 300 characters from a paragraph headed "Where someone else's data is
        # better" that concedes Ahrefs has a dataset we cannot match — and
        # dates it. The verb has to be in the same sentence as the name, or the
        # gate is measuring adjacency rather than a claim.
        sentences = re.split(r"(?<=[.!?])\s+", text)
        for rival in RIVALS:
            for sentence in sentences:
                if rival not in sentence or not COMPARATIVE.search(sentence):
                    continue
                dated = ("Checked" in text or checked in text
                         or comparisons.CHECKED_ON_HUMAN in text)
                if not dated:
                    rel = page.relative_to(SITE)
                    unsourced.append(f"{rel}: compares against {rival} with no check date")
                break

        # Every /vs/ page, whatever verb it uses.
        #
        # `COMPARATIVE` matches superiority words — "ignores", "the only tool",
        # "no other tool". A page written entirely in concessions and plain
        # facts matches none of them, so it was never asked for a date. Found
        # 2026-08-15 while adding a comparison against a paid Mac competitor:
        # the page states that rival's price, its operating system and its
        # published feature list, and the break test — deleting every source —
        # left the gate printing "ok".
        #
        # Those are the claims that rot. A superiority claim is wrong the day
        # somebody argues with it; a price is wrong quietly, months later, and
        # a stale price about a named third party is the worst thing on this
        # site to get wrong.
        #
        # Scoped to /vs/ rather than to a wider verb list, because widening the
        # pattern is what produced 23 false failures the first time: most
        # sentences naming a rival elsewhere on this site are concessions, and a
        # gate that demands citations for praise teaches people to route around
        # it. A page under /vs/ exists to compare; there is no case where it
        # should carry no date.
        rel = page.relative_to(SITE)
        if str(rel).startswith("vs/") and str(rel) != "vs/index.html":
            named = [r for r in RIVALS if r in text]
            dated = ("Checked" in text or checked in text
                     or comparisons.CHECKED_ON_HUMAN in text)
            if named and not dated:
                unsourced.append(
                    f"{rel}: names {', '.join(named)} and carries no check "
                    f"date. Every fact on a /vs/ page about somebody else's "
                    f"product — price, platform, feature list — needs a date "
                    f"beside it, whether or not the page claims to be better.")

    failures.extend(sorted(set(unsourced)))

    # 4. every claim set's date is real, and the page says the same one.
    #
    # The note carried one shared date for the whole site, which was true while
    # every claim had been read on one afternoon. Adding a page whose facts were
    # read five days later published "Checked 10 August 2026" above figures
    # nobody had looked at that day — wrong in the safe direction and still a
    # false date about somebody else's product.
    #
    # Found by fetching the deployed page and reading it. The source looked
    # fine, because the source never named a date at all.
    from datetime import date as _date
    today = _date.today().isoformat()
    for key in comparisons.VERIFIED:
        iso = comparisons.CHECKED_ISO.get(key, comparisons.CHECKED_ON)
        human = comparisons.CHECKED_HUMAN.get(key, comparisons.CHECKED_ON_HUMAN)
        if iso > today:
            failures.append(
                f"{key}: claims to have been checked on {iso}, which is in the "
                f"future. A date nobody could have read on is worse than none.")
        # The two forms are written by hand and must agree, or the page says one
        # thing and the dataset another.
        year, month, day = iso.split("-")
        if not (human.startswith(str(int(day))) and human.endswith(year)):
            failures.append(
                f"{key}: CHECKED_ISO {iso!r} and CHECKED_HUMAN {human!r} are "
                f"different dates. The page prints the human one.")

    for key, relative in VERIFIED_PAGES.items():
        page = SITE / relative
        raw = page.read_text() if page.is_file() else ""
        note = re.search(r'<p class="verified-note">.*?</p>', raw, re.S)
        human = comparisons.CHECKED_HUMAN.get(key, comparisons.CHECKED_ON_HUMAN)
        if not note or f"Checked {human}." not in _text(note.group(0)):
            failures.append(f"{relative}: requires a VERIFIED note dated Checked {human}.")
        if note:
            for _, source in comparisons.VERIFIED[key]:
                if f'href="{source}"' not in note.group(0):
                    failures.append(f"{relative}: VERIFIED note is missing source {source}")



    # 5. the date moves when the facts move.
    #
    # Rule 4 catches a date in the future and the two spellings disagreeing.
    # Neither catches the ordinary way one of these rots: somebody corrects a
    # quoted fact, the note above it keeps yesterday's date, and the page now
    # tells a reader that sentence was read on a day nobody read it. Nothing on
    # disk records when a fact changed, so this reads git.
    #
    # Prompted by Crisp, whose date audit read JSON-LD and passed a site with
    # visible "Updated" lines it could not see. Here the dates are generated
    # rather than typed, so the equivalent blind spot is not the markup — it is
    # the gap between the date and the data it dates.
    advertised = {
        key: comparisons.CHECKED_ISO.get(key, comparisons.CHECKED_ON)
        for key in comparisons.VERIFIED
    }
    if hasattr(comparisons, "HOME_CLAIM_CHECKED") and "home-four-lanes" in advertised:
        # The homepage prints its own constant; rule 4's pair is not what a
        # reader sees there.
        advertised["home-four-lanes"] = comparisons.HOME_CLAIM_CHECKED
    edited, unreadable, revisions = _facts_last_edited(
        comparisons.VERIFIED, getattr(comparisons, "DATA_CLAIM_SETS", {}))
    failures.extend(_stale_dates(comparisons.VERIFIED, advertised, edited))
    if unreadable:
        failures.append(
            "could not read VERIFIED in " + ", ".join(unreadable) +
            " — an edit in a revision this gate cannot parse is the thing it is "
            "looking for, so it fails rather than reporting a clean run")
    if not revisions:
        failures.append(
            f"no revision of {CLAIMS_SOURCE} could be read from git — this rule "
            f"found nothing because it saw nothing, which is not a pass")

    # 6. the price attributed to Docket is Docket's price — BOTH AXES.
    #
    # Every gate above reads a page as visible TEXT, so "Sitebulb costs $18-$42/mo"
    # and "Docket costs $18-$42/mo" are the same page to all of them: the figure is
    # present either way. Proved by planting the swap on /vs/sitebulb-alternative/
    # on 2026-09-08 — Docket's cell reading "$18-$42/mo" and Sitebulb's reading
    # "One-time" passed ALL FIVE gates. That page would have told a buyer our
    # one-time licence is a subscription and the subscription is bought once.
    #
    # ⚠️ TWO ORIENTATIONS, AND CHECKING ONE REPORTS CLEAN ON THE OTHER. The /vs/
    # tables are column-per-product ("", Docket, Sitebulb). The homepage and
    # /download/ are ROW-per-product (Tool, Price, ...), so a column-only pass
    # never enters them and says nothing while looking thorough. Outlier hit
    # exactly this from the other side: three rivals carried Outlier's own price
    # because Outlier was a row and the gate read columns.
    #
    # ⚠️ AND LOCATE DOCKET BY NAME, NEVER BY POSITION. It is the second column on
    # four /vs/ tables and the THIRD on /vs/google-search-console/, whose header is
    # ["The question", "Search Console", "Docket"].
    rivals = _rival_rows()
    price_headers = ("price", "cheapest tier")
    cols_checked = rows_checked = 0

    def _judge(where, label, cell, is_docket):
        if is_docket:
            if _RECURRING.search(cell):
                failures.append(
                    f"{where}: the price attributed to Docket reads {cell!r}, which is a "
                    f"recurring charge. Docket is sold once — this is a rival's price in "
                    f"our place.")
            elif not _ONE_TIME.search(cell):
                failures.append(
                    f"{where}: the price attributed to Docket reads {cell!r}, which does "
                    f"not say the licence is bought once.")
            return
        row = next((r for r in rivals.values()
                    if label and (label in r["name"] or r["name"] in label)), None)
        if row and row.get("model") == "subscription" and _ONE_TIME.search(cell):
            failures.append(
                f"{where}: the price attributed to {label} reads {cell!r}, but "
                f"competitors.csv records {label} as a subscription. That is our model "
                f"in their place.")

    for page in pages:
        where = str(page.relative_to(SITE))
        for header, rows in _cmp_tables(page.read_text()):
            names = {h for h in header if h}
            # COLUMN-PER-PRODUCT: Docket names a column.
            if SHORT in header:
                ours = header.index(SHORT)
                for cells in rows:
                    if not cells or cells[0].strip().lower() not in price_headers:
                        continue
                    if len(cells) <= ours:
                        failures.append(f"{where}: the price row is shorter than its header")
                        continue
                    cols_checked += 1
                    for i, cell in enumerate(cells):
                        if i == 0 or not cell:
                            continue
                        _judge(where, header[i] if i < len(header) else "?", cell, i == ours)
                continue
            # ROW-PER-PRODUCT: a row is named for a product and a column for price.
            price_col = next((i for i, h in enumerate(header)
                              if h.strip().lower() in price_headers), None)
            if price_col is None:
                continue
            for cells in rows:
                if not cells or len(cells) <= price_col:
                    continue
                label = cells[0].strip()
                known = label == SHORT or any(
                    label in r["name"] or r["name"] in label for r in rivals.values() if label)
                if not known:
                    continue
                rows_checked += 1
                _judge(where, label, cells[price_col], label == SHORT)

    if not cols_checked or not rows_checked:
        failures.append(
            f"only one orientation was inspected ({cols_checked} column-per-product "
            f"price row(s), {rows_checked} row-per-product entr(y/ies)) — a pass on one "
            f"axis says nothing about the other, which is the bug this rule exists for")


    if failures:
        print("COMPETITIVE FAIL", file=sys.stderr)
        for f in failures:
            print(f"  {f}", file=sys.stderr)
        return 1

    total = sum(len(v) for v in comparisons.VERIFIED.values())
    print(f"COMPETITIVE ok — {total} sourced claim(s) across "
          f"{len(comparisons.VERIFIED)} rival(s); every comparative page dated; "
          f"every date at or after its facts across {revisions} revision(s); "
          f"{cols_checked} column-wise and {rows_checked} row-wise price attribution(s); "
          f"the homepage concedes what a crawler can do")
    return 0


if __name__ == "__main__" and len(sys.argv) == 3 and sys.argv[1] == "--write-baseline":
    _write_baseline(sys.argv[2], ("sf-alternatives", "windows-crawlers", "wl-tools", "wordpress-compared"))
    print(f"baseline written for {sys.argv[2]}")
    sys.exit(0)

if __name__ == "__main__":
    raise SystemExit(main())
