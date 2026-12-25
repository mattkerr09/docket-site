#!/usr/bin/env python3
"""Offline, aggregate-only crawler pages from the stored October readings.

Naming is an exact, case-insensitive match of the stored user-agent tokens,
with reference aliases merged. Blocking uses access for probes and the stored
ext_blocked_by_name list for other tokens. No robots.txt is parsed here.
"""
from __future__ import annotations

import gzip
import json
import re
import sys
from collections import defaultdict
from datetime import date
from functools import lru_cache
from html import escape
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import facts as F
from render import render, with_next_step

ROOT = Path(__file__).resolve().parents[2]
OUTPUT = ROOT / "data" / "ai-crawler-pages-2026-10.json"
REFERENCE = "https://github.com/ai-robots-txt/ai.robots.txt"
EXISTING = {
    "claudebot": "/learn/what-is-claudebot/",
    "claude-searchbot": "/learn/claude-search-crawlers/",
    "claude-user": "/learn/claude-search-crawlers/",
}


@lru_cache(maxsize=None)
def token_key(token: str) -> str:
    """Only case, trailing versions, and the explicitly identified aliases."""
    key = re.sub(r"(?:/|\s)\d+(?:\.\d+)*$", "", token.casefold())
    return {"terra cotta": "terracotta", "panscient.com": "panscient",
            "quillbot.com": "quillbot"}.get(key, key)


def reference_words(value: str) -> str:
    """Quote reference link labels and retain bare operator identifiers."""
    value = re.sub(r"\[([^]]+)\]\([^\s]+\)", r"\1", value)
    value = re.sub(r"More info can be found at https?://\S+", "", value)
    return value.replace("\u2014", ", ").replace("\u2013", "-").strip()


def _share(count: int, base: int) -> float:
    return round(100 * count / base, 1) if base else 0.0


def _operator_group(operator: str) -> str | None:
    """Group explicit operator wording variants without filling unknown owners."""
    if operator.startswith(("Unclear", "Unknown")):
        return None
    name = re.split(r", | that | to download ", operator, maxsplit=1)[0].casefold()
    return {"mistral ai": "mistral", "meta/facebook": "meta",
            "the chinese company huawei": "huawei"}.get(name, name)


def _counts(records: list[dict], key: str, probes: list[str]) -> dict:
    named = blocked = named_blocked = 0
    for record in records:
        has_name = any(token_key(t) == key for t in record["ua_tokens"])
        is_blocked = (any(record["access"][p] is False for p in probes) if probes else
                      any(token_key(t) == key for t in record["ext_blocked_by_name"]))
        named += has_name
        blocked += is_blocked
        named_blocked += has_name and is_blocked
    base = len(records)
    return {"readable": base, "named": named, "named_pct": _share(named, base),
            "blocked": blocked, "blocked_pct": _share(blocked, base),
            "named_blocked": named_blocked, "named_unblocked": named - named_blocked,
            "blocked_unnamed": blocked - named_blocked,
            "unnamed": base - named, "unblocked": base - blocked}


def _probe_changes(august: dict, october: dict, probes: list[str]) -> dict:
    """Use the published method: saved August-parser access, on a fixed panel.

    October's records already contain the 308 reread replacements. The `was`
    records in its reread log are the superseded readings, not extra samples.
    """
    aug = {r["host"]: r for r in august["records"]}
    oct_ = {r["host"]: r for r in october["records"]}
    if aug.keys() != oct_.keys():
        raise ValueError("August and October must contain the same hosts")
    aug_ok = [r for r in aug.values() if r["state"] == "ok"]
    oct_ok = [r for r in oct_.values() if r["state"] == "ok"]
    panel = [(a, oct_[host]) for host, a in aug.items()
             if a["state"] == "ok" and oct_[host]["state"] == "ok"]
    result = {}
    for bot in probes:
        def blocked(record):
            return (record.get("access") or {}).get(bot) is False

        gained = sum(not blocked(a) and blocked(o) for a, o in panel)
        lost = sum(blocked(a) and not blocked(o) for a, o in panel)
        both = sum(blocked(a) and blocked(o) for a, o in panel)
        result["bot:" + bot] = {
            "gained": gained, "lost": lost, "both": both,
            "neither": len(panel) - gained - lost - both,
            "shares": {
                "aug": sum(blocked(r) for r in aug_ok),
                "oct": sum(blocked(r) for r in oct_ok),
                "aug_panel": sum(blocked(a) for a, _ in panel),
                "oct_panel": sum(blocked(o) for _, o in panel),
                "oct_current_parser": sum(
                    (r.get("access_cur_diff") or {}).get(bot, (r.get("access") or {}).get(bot)) is False
                    for r in oct_ok),
            },
            "panel": len(panel), "aug_readable": len(aug_ok),
        }
    return result


def _published_changes_match(changes: dict, blocking: dict) -> bool:
    """Do not fill any missing comparison unless every published bot matches."""
    for metric, expected in blocking["change"].items():
        if not metric.startswith("bot:"):
            continue
        got = changes.get(metric, {})
        if (any(got.get(field) != value for field, value in expected.items())
                or got.get("shares") != blocking["shares"][metric]
                or got.get("panel") != blocking["panel"]["n"]
                or got.get("aug_readable") != blocking["aug"]["readable"]):
            return False
    return True


def derive_data() -> dict:
    """Rebuild eligible crawler rows deterministically from saved readings."""
    with gzip.open(ROOT / "data" / "ai-directives-survey-2026-10.json.gz", "rt") as handle:
        survey = json.load(handle)
    with gzip.open(ROOT / "data" / "ai-robots-txt-reference-2026-10.json.gz", "rt") as handle:
        reference = json.load(handle)
    blocking = json.loads((ROOT / "data" / "ai-crawler-blocking-2026-10.json").read_text())
    with gzip.open(ROOT / "data" / "ai-directives-survey-2026-08.json.gz", "rt") as handle:
        august = json.load(handle)
    changes = _probe_changes(august, survey, survey["probe_bots"])
    changes_verified = _published_changes_match(changes, blocking)
    groups = defaultdict(list)
    for token in sorted(reference, key=lambda t: (t.casefold(), t)):
        groups[token_key(token)].append(token)
    readable = [r for r in survey["records"] if r["state"] == "ok"]
    top_limit = 1000
    top = [r for r in readable if r["rank"] <= top_limit]
    method = {
        "population": len(survey["records"]), "readable": len(readable),
        "top_limit": top_limit, "top_readable": len(top),
        "collected": survey["collected"], "month": F.blk_month("oct"),
        "collected_day": F.blk_date("oct"),
        "reread_days": sorted({r["at"][:10] for r in survey.get("reread", [])}),
        "parser": survey["method"]["parser"],
        "timeout_s": int(survey["method"]["timeout_s"]),
        "oversize_bytes": survey["method"]["oversize_bytes"],
        "minimum_named": 10,
        "probe_count": len(survey["probe_bots"]),
        "august_changes_verified": changes_verified,
    }
    cloudflare = {token_key(t) for t in survey["method"]["cloudflare_agents"]}
    rows = []
    for key, spellings in sorted(groups.items()):
        probes = [p for p in survey["probe_bots"] if token_key(p) == key]
        # Prefer the unversioned reference spelling and a documented operator.
        canonical = min(spellings, key=lambda t: (bool(re.search(r"(?:/|\s)\d", t)), len(t), t))
        entries = [{"token": t, **{field: reference_words(reference[t][field])
                    for field in ("operator", "function", "frequency", "respect", "description")}}
                   for t in spellings]
        primary = next((e for e in entries if "Unclear at this time" not in e["operator"]), entries[0])
        row = {"token": canonical, "slug": re.sub(r"[^a-z0-9]+", "-", key).strip("-"),
               "spellings": spellings, "operator": primary["operator"],
               "operator_group": _operator_group(primary["operator"]),
               "function": primary["function"], "frequency": primary["frequency"],
               "respect": primary["respect"], "description": primary["description"], "reference_entries": entries,
               "cloudflare_managed": key in cloudflare, "probe_tokens": probes,
               "overall": _counts(readable, key, probes), "top": _counts(top, key, probes),
               "existing_page": EXISTING.get(key), "method": method}
        row["rest"] = {
            name: row["overall"][name] - row["top"][name]
            for name in ("readable", "named", "blocked")}
        for name in ("named", "blocked"):
            row["rest"][name + "_pct"] = _share(row["rest"][name], row["rest"]["readable"])
        row["change"] = None
        if probes:
            metric = "bot:" + probes[0]
            if metric in blocking["change"]:
                row["change"] = {**blocking["change"][metric],
                                 "shares": blocking["shares"][metric],
                                 "panel": blocking["panel"]["n"],
                                 "aug_readable": blocking["aug"]["readable"],
                                 "source": "ai-crawler-blocking-2026-10.json"}
            elif changes_verified:
                row["change"] = {**changes[metric],
                                 "source": "ai-directives-survey-2026-08.json.gz + ai-directives-survey-2026-10.json.gz"}
            if row["change"] is not None:
                row["change"]["net"] = row["change"]["gained"] - row["change"]["lost"]
        row["publish"] = row["overall"]["named"] >= method["minimum_named"] and not row["existing_page"]
        rows.append(row)
    for row in rows:
        row["shared_description_count"] = sum(other is not row and other["description"] == row["description"]
                                               for other in rows)
    rows = [r for r in rows if r["overall"]["named"] >= method["minimum_named"]]
    eligible = sorted(rows, key=lambda r: (-r["overall"]["named"], r["token"].casefold()))
    for position, row in enumerate(eligible, 1):
        row["naming_position"] = position
        row["eligible_count"] = len(eligible)
        # A measured neighbour gives each row context without publishing hosts.
        peer = eligible[position if position < len(eligible) else position - 2]
        row["comparison"] = {"token": peer["token"], "url": _url(peer),
                             "relation": "next" if position < len(eligible) else "previous",
                             "named": peer["overall"]["named"],
                             "blocked": peer["overall"]["blocked"],
                             "blocked_pct": peer["overall"]["blocked_pct"]}
    return {"method": method, "reference_url": REFERENCE, "rows": rows}


def write_data() -> dict:
    data = derive_data()
    OUTPUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    F.ai_crawler_pages.cache_clear()
    return data


def _url(row: dict) -> str:
    return row["existing_page"] or f"/ai-crawlers/{row['slug']}/"


def _n(value: int) -> str:
    return f"{value:,}"


def _ordinal(value: int) -> str:
    suffix = 'th' if 11 <= value % 100 <= 13 else {1: 'st', 2: 'nd', 3: 'rd'}.get(value % 10, 'th')
    return f'{value}{suffix}'


def _files(value: int) -> str:
    return f"{_n(value)} file" + ("" if value == 1 else "s")


def _p(value: float) -> str:
    return f"{value:.1f}%"


def _table(headers: list[str], rows: list[list[str]]) -> str:
    head = "".join(f'<th scope="col">{h}</th>' for h in headers)
    body = "".join("<tr>" + "".join(f"<td>{v}</td>" for v in row) + "</tr>" for row in rows)
    return f'<div class="wrap-tbl"><table class="cmp"><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table></div>'


def _role(row: dict) -> str:
    purpose = row["function"].lower()
    if row["respect"] == "No":
        return "ignores"
    if "prompt" in row["frequency"].lower() or "user-initiated" in purpose:
        return "user"
    if "search" in purpose or "index" in purpose:
        return "search"
    if "train" in purpose:
        return "training"
    if "assistant" in purpose:
        return "assistant"
    return "other"


def _opening(row: dict) -> str:
    token, operator = escape(row["token"]), escape(row["operator"])
    owner = ("its operator is unclear in the community reference" if "Unclear at this time" in row["operator"]
             else f"the community reference lists its operator as {operator}")
    owner_sentence = owner[0].upper() + owner[1:]
    count, pct = _n(row["overall"]["blocked"]), _p(row["overall"]["blocked_pct"])
    month = row["method"]["month"]
    role = _role(row)
    if role == "ignores":
        return (f'{token} has {count} sites asking it to stay out in {month}, or {pct} of the files we could read. '
                f'However, the reference says it does not obey robots.txt, and {owner}.')
    if row["overall"]["blocked_pct"] > 50:
        return f'Most readable files block {token} in {month}, at {count} sites or {pct}. {owner_sentence}.'
    if role == "user":
        return (f'{token} fetches pages in response to users, according to the reference, and {owner}. '
                f'In {month}, {count} sites block it, or {pct} of readable robots.txt files.')
    if role == "training":
        return (f'{token} collects content for model training, and {owner}. '
                f'Our {month} survey found {count} sites blocking it, or {pct} of the files we could read.')
    if role == "search":
        return (f'{token} is listed as a search crawler, and {owner}. '
                f'In {month}, {count} sites block it, a {pct} share of readable files.')
    if row["overall"]["blocked_pct"] < 1 and row["overall"]["blocked"] > row["overall"]["named"]:
        return (f'{token} has {count} recorded blocks in {month}, or {pct}, '
                f'and {_n(row["overall"]["named"])} files naming it. {owner_sentence}.')
    if row["overall"]["blocked_pct"] < 1:
        return (f'Few readable files block {token} in {month}, at {count} sites or {pct}. '
                f'{owner_sentence}.')
    return (f'{token} is blocked by {count} sites in the {month} survey, or {pct} of readable files. '
            f'{owner_sentence}.')


def _measurement(row: dict) -> str:
    token = escape(row["token"])
    all_, top, rest, method = (row[k] for k in ("overall", "top", "rest", "method"))
    # Use several ways to read the figures, including for adjacent tied counts.
    readings = [
        (f'Of {_n(all_["readable"])} robots.txt files we could read, {_n(all_["blocked"])} block '
         f'the whole site with <code>Disallow: /</code>, or {_p(all_["blocked_pct"])}. '
         f'Another way to read the sample is by name, with {_n(all_["named"])} files naming it in a '
         f'<code>User-agent</code> line, or {_p(all_["named_pct"])}. '
         f'The {_n(all_["unblocked"])} remaining files have no recorded whole-site block.'),
        (f'A <code>User-agent</code> line names it in {_n(all_["named"])} files, '
         f'{_p(all_["named_pct"])} of {_n(all_["readable"])} readable files. '
         f'Whole-site bans, written <code>Disallow: /</code>, total {_n(all_["blocked"])}, '
         f'or {_p(all_["blocked_pct"])}. That leaves {_n(all_["unblocked"])} without a recorded ban.'),
        (f'The {_n(all_["blocked"])} files blocking the whole site account for {_p(all_["blocked_pct"])} '
         f'of {_n(all_["readable"])} readable robots.txt files. '
         f'We found its name in {_n(all_["named"])} <code>User-agent</code> lists, a {_p(all_["named_pct"])} share. '
         f'Without a whole-site <code>Disallow: /</code> block, {_n(all_["unblocked"])} files remain.'),
        (f'Instructions to stay out of the whole site appear in {_files(all_["blocked"])}, '
         f'or {_p(all_["blocked_pct"])} of {_n(all_["readable"])} readable files. '
         f'We counted {_n(all_["named"])} with its name in a <code>User-agent</code> line, '
         f'a {_p(all_["named_pct"])} share. Another {_n(all_["unblocked"])} lack a recorded <code>Disallow: /</code> ban.'),
        (f'The name occurs in {_n(all_["named"])} out of {_n(all_["readable"])} readable files, '
         f'a {_p(all_["named_pct"])} share. Across the full sample, the whole-site <code>Disallow: /</code> '
         f'block count is {_n(all_["blocked"])}, or {_p(all_["blocked_pct"])}. '
         f'Files without that ban number {_n(all_["unblocked"])}.'),
        (f'Within {_n(all_["readable"])} readable robots.txt files, the name appears in {_n(all_["named"])}, '
         f'or {_p(all_["named_pct"])}. Instructions blocking every path, <code>Disallow: /</code>, '
         f'appear in {_n(all_["blocked"])}, a {_p(all_["blocked_pct"])} share. '
         f'No whole-site ban is recorded for {_n(all_["unblocked"])} files.'),
        (f'Our readable sample has {_n(all_["blocked"])} whole-site blocks, {_p(all_["blocked_pct"])} '
         f'of {_n(all_["readable"])} files, with <code>Disallow: /</code> as the instruction. '
         f'Of that full sample, {_n(all_["named"])} name this crawler, or {_p(all_["named_pct"])}. '
         f'The count without a whole-site block is {_n(all_["unblocked"])}.'),
    ]
    # Lead with the larger count so naming and blocking stay distinct.
    if all_["named"] > all_["blocked"]:
        readings = [readings[1], readings[4], readings[5]]
    elif all_["blocked"] > all_["named"]:
        readings = [readings[0], readings[2], readings[3], readings[6]]
    scale = readings[(row["naming_position"] + all_["named_unblocked"]) % len(readings)]
    if not all_["blocked"]:
        zero_readings = [
            (f'No whole-site <code>Disallow: /</code> ban was recorded for it among {_n(all_["readable"])} readable files. '
             f'<code>User-agent</code> lines name it in {_n(all_["named"])}, or {_p(all_["named_pct"])}. '
             f'The total without a recorded ban is {_n(all_["unblocked"])}.'),
            (f'A <code>User-agent</code> line mentions it in {_n(all_["named"])} of {_n(all_["readable"])} files, '
             f'or {_p(all_["named_pct"])}. The whole-site <code>Disallow: /</code> block count is {_n(all_["blocked"])}. '
             f'All {_n(all_["unblocked"])} files are therefore without a ban in this measure.'),
            (f'We have {_n(all_["readable"])} readable files for this entry, {_n(all_["named"])} of them naming it, '
             f'a {_p(all_["named_pct"])} share. Whole-site blocks written <code>Disallow: /</code> total {_n(all_["blocked"])}. '
             f'That puts the count without a recorded ban at {_n(all_["unblocked"])}.'),
        ]
        scale = zero_readings[all_["named"] % len(zero_readings)]
    if all_["blocked_pct"] > 50:
        scale += ' These blocks cover a majority of the readable files.'
    if top["blocked_pct"] > all_["blocked_pct"]:
        rank = f'Blocking is more common among the leading sites, at {_p(top["blocked_pct"])}.'
    elif top["blocked_pct"] < all_["blocked_pct"]:
        rank = f'The leading sites have a lower block share, {_p(top["blocked_pct"])}.'
    else:
        rank = f'At {_p(top["blocked_pct"])}, the leading block share equals the rounded overall share.'
    samples = [
        (f'Tranco’s top {_n(method["top_limit"])} sites yielded {_n(top["readable"])} readable files, including '
         f'{_files(top["named"])} with its name, or {_p(top["named_pct"])}, and {_files(top["blocked"])} blocking it. '
         f'{rank} Outside those ranks, {_n(rest["blocked"])} of {_n(rest["readable"])} files block it, '
         f'or {_p(rest["blocked_pct"])}.'),
        (f'Among {_n(top["readable"])} readable files from the top {_n(method["top_limit"])} sites, '
         f'we found {_files(top["named"])} naming it, a {_p(top["named_pct"])} share, '
         f'with {_files(top["blocked"])} blocking the whole site. {rank} '
         f'Outside this group, {_n(rest["readable"])} files contribute {_n(rest["blocked"])} blocks, '
         f'or {_p(rest["blocked_pct"])}.'),
        (f'For the top {_n(method["top_limit"])} ranks, its name appears in {_files(top["named"])} '
         f'out of {_n(top["readable"])}, or {_p(top["named_pct"])}. Whole-site blocks total {_n(top["blocked"])}. '
         f'{rank} Lower in the ranking, blocking reaches {_n(rest["blocked"])} files '
         f'out of {_n(rest["readable"])}, a {_p(rest["blocked_pct"])} share.'),
        (f'Across Tranco’s top {_n(method["top_limit"])} ranks, there were {_n(top["readable"])} readable files. '
         f'Among them, {_files(top["named"])} carry the name, or {_p(top["named_pct"])}, '
         f'with {_files(top["blocked"])} blocking the whole site. {rank} '
         f'Farther down, {_n(rest["blocked"])} of {_n(rest["readable"])} files record a block, '
         f'{_p(rest["blocked_pct"])} of that group.'),
        (f'From the highest {_n(method["top_limit"])} ranks, {_n(top["readable"])} files could be read. '
         f'Its naming count is {_n(top["named"])}, or {_p(top["named_pct"])}, '
         f'and the block count is {_n(top["blocked"])}. {rank} '
         f'Compare {_n(rest["blocked"])} blocks among the {_n(rest["readable"])} readable files below those ranks, '
         f'or {_p(rest["blocked_pct"])}.'),
        (f'At the top {_n(method["top_limit"])} ranks, we could read {_n(top["readable"])} files. '
         f'Naming covers {_n(top["named"])}, a {_p(top["named_pct"])} share, '
         f'and blocking covers {_n(top["blocked"])}. {rank} '
         f'Elsewhere, {_n(rest["readable"])} readable files give {_n(rest["blocked"])} blocks, '
         f'or {_p(rest["blocked_pct"])}.'),
        (f'Breaking out the leading {_n(method["top_limit"])} sites gives {_n(top["readable"])} readable files, '
         f'with {_n(top["named"])} naming the crawler, or {_p(top["named_pct"])}. '
         f'Whole-site blocking appears in {_n(top["blocked"])} of them. {rank} '
         f'Beyond those ranks, {_n(rest["readable"])} files have a blocking total of {_n(rest["blocked"])}, '
         f'{_p(rest["blocked_pct"])} of that sample.'),
    ]
    sample = samples[(row["naming_position"] + top["named"]) % len(samples)]
    if not all_["blocked"]:
        zero_samples = [
            (f'For leading ranks, naming still appears in {_files(top["named"])}, '
             f'{_p(top["named_pct"])} of {_n(top["readable"])} readable files from Tranco’s top {_n(method["top_limit"])}. '
             f'The remaining {_n(rest["named"])} naming files come from {_n(rest["readable"])} readable lower-ranked files, '
             f'a {_p(rest["named_pct"])} share. Neither rank group contributes any recorded blocks.'),
            (f'From the top {_n(method["top_limit"])} sites, {_n(top["readable"])} files could be read, '
             f'and {_n(top["named"])} name it, or {_p(top["named_pct"])}. '
             f'Below them, {_n(rest["named"])} of {_n(rest["readable"])} readable files name it, '
             f'{_p(rest["named_pct"])} of that group. Recorded blocking is absent from both groups.'),
            (f'Among the highest {_n(method["top_limit"])} ranks, {_n(top["named"])} of {_n(top["readable"])} '
             f'readable files name it, a {_p(top["named_pct"])} share. '
             f'Naming in the rest of the survey reaches {_n(rest["named"])} files, '
             f'{_p(rest["named_pct"])} of {_n(rest["readable"])} readable there. These naming totals carry no recorded bans.'),
            (f'Its name appears in {_files(top["named"])} near the top, compared with {_n(rest["named"])} farther down. '
             f'The shares are {_p(top["named_pct"])} of {_n(top["readable"])} readable files in the top {_n(method["top_limit"])}, '
             f'and {_p(rest["named_pct"])} of {_n(rest["readable"])} in remaining ranks. Both samples have no recorded whole-site blocks.'),
        ]
        sample = zero_samples[rest["named"] % len(zero_samples)]
    if row["probe_tokens"]:
        origin = "comes" if all_["blocked_unnamed"] == 1 else "come"
        sources = [
            'Rules for every crawler, written <code>User-agent: *</code>, count here too.',
            'A general <code>User-agent: *</code> ban contributes to this total whenever it applies to this crawler.',
            'These totals cover both groups naming it and rules that apply to every crawler.',
            'The survey includes relevant <code>User-agent: *</code> instructions alongside instructions addressed to this crawler.',
            'Both named groups and general <code>User-agent: *</code> groups can contribute to blocking the whole site.',
            'Counts include a whole-site ban in a <code>User-agent: *</code> group if no named group overrides it.',
        ]
        overlap = (f'Of {_n(all_["blocked"])} blocks, {_n(all_["blocked_unnamed"])} '
                   f'{origin} only from that general rule, without naming this crawler.'
                   if all_["blocked_unnamed"] else '')
    else:
        agreement = "does" if all_["blocked_unnamed"] == 1 else "do"
        sources = [
            'Only whole-site blocks recorded against this crawler’s name count here. Rules addressed to every crawler are outside this count.',
            'This total covers whole-site bans recorded for this name. A blanket <code>User-agent: *</code> rule alone is outside this measure.',
            'For this entry, we counted whole-site bans attached to its own name, leaving general rules for all crawlers out of the total.',
            'Here, the total counts whole-site blocks recorded for this crawler. It leaves out general <code>User-agent: *</code> instructions.',
            'Blocking here counts whole-site bans recorded for it by name. A general ban for all crawlers is excluded.',
            'This is a count of blocks attached to the named crawler, covering the whole site. Blanket rules for every crawler do not enter it.',
        ]
        overlap = (f'Of {_n(all_["blocked"])} blocks, {_n(all_["blocked_unnamed"])} '
                   f'{agreement} not also appear in our count of files naming it.' if all_["blocked_unnamed"] else '')
    source = sources[(row["naming_position"] + all_["named_blocked"]) % len(sources)]
    if token == "YandexAdditionalBot":
        source = "The survey matched shorter names too. A rule for every crawler on its own did not qualify."
    details = [
        (f'The split among files that name it is {_n(all_["named_blocked"])} with a whole-site block '
         f'and {_n(all_["named_unblocked"])} without one. Its name is absent from {_n(all_["unnamed"])} readable files. '
         'We ignore capitalization and repeated names.'),
        (f'We found {_files(all_["named_blocked"])} naming it and blocking the whole site, '
         f'along with {_files(all_["named_unblocked"])} naming it without that ban. '
         f'Another {_n(all_["unnamed"])} files omit the name. We ignore capitalization and repeated names.'),
        (f'Looking just at named files gives {_n(all_["named_blocked"])} blocks and {_n(all_["named_unblocked"])} '
         f'without a whole-site block. For {_n(all_["unnamed"])} readable files, we found no mention by name. '
         'We ignore capitalization and repeated names.'),
        (f'The naming total includes {_files(all_["named_blocked"])} with a ban on every path '
         f'and {_files(all_["named_unblocked"])} without that ban. Elsewhere, {_n(all_["unnamed"])} files do not name it. '
         'We ignore capitalization and repeated names.'),
        (f'The overlap between naming and blocking is {_files(all_["named_blocked"])}. '
         f'Naming without a whole-site ban accounts for {_n(all_["named_unblocked"])}, '
         f'and {_n(all_["unnamed"])} files never name it. We ignore capitalization and repeated names.'),
        (f'Names and bans overlap in {_files(all_["named_blocked"])}. '
         f'We also found {_files(all_["named_unblocked"])} with a name and no whole-site ban, '
         f'plus {_n(all_["unnamed"])} files omitting the name. Case changes and repeated spellings are merged.'),
        (f'The counted overlap is {_files(all_["named_blocked"])}, with {_files(all_["named_unblocked"])} '
         f'naming it without banning all paths. Missing names account for {_n(all_["unnamed"])} files. '
         'Repeating a name or changing its capitalization does not increase the naming total.'),
    ]
    detail = details[(row["naming_position"] + rest["named"]) % len(details)]
    if not all_["named_unblocked"]:
        named_blocks = [
            (f'All {_n(all_["named"])} files naming it also record a whole-site block. '
             f'The remaining {_n(all_["unnamed"])} files do not name it. '
             'Naming counts ignore capitalization and repeated mentions.'),
            (f'{_n(all_["named"])} files have the name plus a whole-site ban. '
             f'Outside that set, {_n(all_["unnamed"])} files never name it. '
             'Repeated user-agent mentions or capitalization variants are counted once.'),
            (f'Among files listing the crawler, {_n(all_["named"])} record a ban on all paths. '
             f'The number not naming it is {_n(all_["unnamed"])}. '
             'For naming, repeats and different case are merged.'),
        ]
        detail = named_blocks[all_["named"] % len(named_blocks)]
    return f'''<h2>How many sites block it?</h2>
<p>{scale}</p>
<p>{sample}</p>
{_table(["Readable files", "Named by", "Named share", "Blocked by", "Blocked share"], [
    [f"{token}, all ranks", _n(all_["named"]), _p(all_["named_pct"]), _n(all_["blocked"]), _p(all_["blocked_pct"])],
    [f'{token}, top {_n(method["top_limit"])}', _n(top["named"]), _p(top["named_pct"]), _n(top["blocked"]), _p(top["blocked_pct"])],
    [f"{token}, remaining ranks", _n(rest["named"]), _p(rest["named_pct"]), _n(rest["blocked"]), _p(rest["blocked_pct"])],
])}
<p>{source} {overlap} {detail}</p>'''


def _change(row: dict) -> str:
    if row["change"] is None:
        return ""
    change = row["change"]
    shares = change["shares"]
    if change["net"] < 0:
        net = f'{_n(abs(change["net"]))} fewer of the same {_n(change["panel"])} sites block it'
    elif change["net"] > 0:
        net = f'{_n(change["net"])} more of the same {_n(change["panel"])} sites block it'
    else:
        net = f'the number blocking it is unchanged across the same {_n(change["panel"])} sites'
    return f'''<h2>Has that changed since August?</h2>
<p>Between August and October, {_n(change["lost"])} sites that had blocked it stopped and {_n(change["gained"])} started,
so {net}. A further {_n(change["both"])} blocked it in both months, and {_n(change["neither"])} did so in neither.
Keeping the sites the same lets us count changes in their rules.</p>
<p>August’s full sample had {_n(shares["aug"])} blocks among {_n(change["aug_readable"])} readable files.
October’s was {_n(shares["oct"])} among {_n(row["overall"]["readable"])}.
Those monthly totals also reflect which files we could read on each visit.</p>
{_table(["August to October", "Files"], [["Started blocking", _n(change["gained"])],
    ["Stopped blocking", _n(change["lost"])], ["Blocked in both", _n(change["both"])],
    ["Blocked in neither", _n(change["neither"])], ["Net change", f'{change["net"]:+,}']])}'''


def _reference(row: dict) -> str:
    token = escape(row["token"])
    fields = [("operator", "Operator"), ("function", "Purpose"),
              ("respect", f"Does {token} obey robots.txt?"), ("frequency", "Frequency")]
    rows = [[label, ' / '.join(dict.fromkeys('“' + escape(e[field]) + '”' for e in row["reference_entries"]))]
            for field, label in fields]
    rows.append([f"Cloudflare managed list for {token}", "Yes" if row["cloudflare_managed"] else "No"])
    if row["description"].startswith("Description unavailable"):
        description = ''
    elif row["shared_description_count"]:
        entry = "entry" if row["shared_description_count"] == 1 else "entries"
        description = (f'<p>A matching description is used for {_n(row["shared_description_count"])} other {entry}. '
                       'Counts below are specific to this crawler.</p>')
    elif row["slug"] == "amazon-kendra":
        description = ('<p>The reference describes a search service for unstructured data. '
                       'It says the service returns specific answers, works with AWS services such as '
                       'Amazon S3 and Amazon Lex, and offers enterprise-grade security.</p>')
    else:
        # Contact requests in the community reference address its maintainers.
        description_text = row["description"].split(" If you think", 1)[0]
        description = f'<blockquote><p>“{escape(description_text)}”</p></blockquote>'
    role = _role(row)
    purpose = {
        "training": 'Model training is this crawler’s listed use.',
        "search": 'The listed use here is search.',
        "user": 'Here, the reference describes visits triggered by a user.',
        "assistant": 'The stated role here is an AI assistant.',
        "ignores": 'The reference says this crawler ignores robots.txt.',
        "other": 'This entry’s stated use is quoted above.',
    }[role]
    if role == "other":
        purpose = {
            "AI Data Providers": 'Its listed role is supplying data for AI tools.',
            "AI Data Scrapers": 'This entry is classed as a crawler collecting data for AI.',
            "AI Coding Agents": 'The listed coding role concerns tools that help with software work.',
            "AI Agents": 'The reference places this crawler among AI agents.',
            "Undocumented AI Agents": 'The reference leaves this agent’s purpose undocumented.',
        }.get(row["function"], purpose)
        if "Firebase" in row["function"]:
            purpose = 'Here, the listed use is supporting AI apps developed with Firebase.'
    choices = [
        'An owner may want search visitors and answers that link back to a page while keeping its text out of model-training datasets.',
        'Helping people find a page through search is a different use from using its contents to train a model, so owners may allow those visits separately.',
        'A site can welcome a page fetch prompted by a person while declining the collection of that text to build future models.',
        'Indexing helps readers find pages, and a user’s request can fetch one. Training reuses the material in models, which an owner may choose to block.',
        'An owner may allow a search crawler to list a page or an assistant to retrieve it for someone, yet decline to supply the text for training.',
        'Allowing people to find and read a page need not include permission to gather it for model training. Owners can express those choices in crawler-specific groups.',
        'An owner who wants search traffic may allow indexing and visits requested by users, yet decline to have the same content gathered for training datasets.',
        'Someone asking an assistant to open a page is using it for an immediate answer. An owner may permit that request and block automatic training collection.',
        'Search indexing is aimed at helping people find pages. Feeding text into model training is another use an owner may decline.',
        'A requested page visit can answer a person now, whereas training collects material for a model. Owners may apply different access rules.',
        'Keeping a site available to readers may include allowing search and requested fetches. An owner may still keep the text out of training collections.',
        'An owner may permit an assistant to read a page for someone and deny bulk collection that would use it as training material.',
        'Using a page as a search result can send people to it. Training models uses its contents for another purpose, which an owner may refuse.',
        'An owner may want a page included in search and available on request without offering its contents for future model development.',
        'Reading a page to answer a user has a different purpose from building a model with it. Owners may allow the requested visit.',
        'Search referrals or a user’s question can give an owner a reason to allow access while declining collection of page text for training.',
    ]
    explanation = choices[(row["naming_position"] + row["overall"]["blocked"] + row["overall"]["named"]) % len(choices)]
    return f'''<h2>Who runs {token}?</h2>
{_table(["Fact", f"{token} reference entry"], rows)}
<p class="table-note">These facts quote the stored community <a href="{REFERENCE}">ai.robots.txt reference</a>.</p>
{description}
<p>{purpose} {explanation}</p>'''


def _rules(row: dict) -> str:
    token = escape(row["token"])
    agents = "\n".join("User-agent: " + escape(t) for t in row["spellings"])
    note = ('The examples include the spelling variants counted together here. ' if len(row["spellings"]) > 1 else '')
    standard = '<a href="https://www.rfc-editor.org/rfc/rfc9309#section-2.2.1">robots.txt standard</a>'
    locations = [
        'Put these in robots.txt at the site root.',
        'Edit the root robots.txt file on your site.',
        'Use your site’s root file, robots.txt.',
        'These lines go in robots.txt at the root.',
        'Place the group in your root robots.txt file.',
        'Add these lines to robots.txt at your site root.',
    ]
    precedence = [
        f'Per the {standard}, a group naming {token} takes precedence over <code>User-agent: *</code>.',
        f'The {standard} gives a {token} group precedence over <code>User-agent: *</code> for this crawler.',
        f'Specific groups for {token} take precedence over <code>User-agent: *</code>, according to the {standard}.',
        f'<code>User-agent: *</code> yields to a group naming {token} under the {standard}.',
        f'Per the {standard}, a named group for {token} overrides <code>User-agent: *</code>.',
        f'For {token}, the {standard} gives a named group priority over <code>User-agent: *</code>.',
    ]
    variant = (row["naming_position"] + len(row["spellings"])) % len(locations)
    return f'''<h2>How to block or allow it</h2>
<p>{note}{locations[variant]} {precedence[variant]}</p>
<h3>Block the whole site</h3><pre><code>{agents}
Disallow: /</code></pre>
<h3>Allow access</h3><pre><code>{agents}
Allow: /</code></pre>'''


def parser_words(parser: str) -> str:
    """The saved parser in a reader's words. Its file name carries the day it was saved."""
    day = date(*map(int, re.search(r"(\d{4})_(\d\d)_(\d\d)", parser).groups()))
    return f"our {day.day} {day:%B %Y} robots.txt survey script"


def _context(row: dict, rows: list[dict]) -> str:
    method = row["method"]
    position = row["naming_position"]
    rank = '' if position == 1 else _ordinal(position) + ' '
    siblings = [r for r in rows if r["operator_group"] == row["operator_group"] and r is not row
                and (r["publish"] or r["existing_page"])] if row["operator_group"] else []
    links = "".join(f'<li><a href="{_url(r)}">{escape(r["token"])}</a></li>' for r in siblings)
    related = f'<h2>Which other crawlers does this operator run?</h2><ul>{links}</ul>' if siblings else ''
    if row["token"] == "YandexAdditionalBot":
        related = f'<h2>Which other spelling appears in the survey?</h2><ul>{links}</ul>'
    collections = [
        f'We surveyed Tranco’s top {_n(method["population"])} sites on {method["collected_day"]}.',
        f'On {method["collected_day"]}, we requested robots.txt from Tranco’s top {_n(method["population"])} sites.',
        f'The survey covered {_n(method["population"])} top Tranco sites, collected on {method["collected_day"]}.',
        f'Our {method["collected_day"]} collection used Tranco’s top {_n(method["population"])} sites.',
    ]
    limits = [
        f'Files had an {method["timeout_s"]}-second timeout and a {_n(method["oversize_bytes"])}-byte limit.',
        f'An {method["timeout_s"]}-second wait or a file over {_n(method["oversize_bytes"])} bytes ended a read.',
        f'Requests could run for {method["timeout_s"]} seconds, with a {_n(method["oversize_bytes"])}-byte file limit.',
        f'Each file had {method["timeout_s"]} seconds to arrive, up to {_n(method["oversize_bytes"])} bytes.',
        f'A request timed out after {method["timeout_s"]} seconds, with files capped at {_n(method["oversize_bytes"])} bytes.',
    ]
    exclusions = [
        'Shares exclude unreachable, unavailable and oversized files.',
        'Only available files we could read enter the percentages.',
        'Missing, unreachable and oversized files do not contribute to these shares.',
    ]
    parser = parser_words(method["parser"])
    readings = [
        f'Repeat readings are included, using {parser}.',
        f'Parsing includes files read again, through {parser}.',
        f'{parser[0].upper() + parser[1:]} parsed both initial and repeat readings.',
        f'The file readings, including repeats, use {parser}.',
        f'Later readings are included in results from {parser}.',
        f'Reading files again used {parser} as well.',
        f'Collection and repeat readings used {parser}.',
    ]
    method_text = ' '.join([collections[(position + row["overall"]["blocked"]) % len(collections)],
                            limits[(position + row["top"]["named"] + row["top"]["blocked"]) % len(limits)],
                            exclusions[(position + row["rest"]["blocked"]) % len(exclusions)],
                            readings[(position + row["overall"]["named"]) % len(readings)]])
    return f'''<p>It's the {rank}most-named crawler of the {_n(row["eligible_count"])} we counted in the <a href="/ai-crawlers/">crawler index</a>.</p>
{related}
<h2>How we counted</h2>
<p>For {escape(row["token"])}, {method_text[0].lower() + method_text[1:]} See the <a href="/learn/ai-crawler-directives/">full survey method</a>.</p>'''


def _faq(row: dict) -> list[tuple[str, str]]:
    overall, top, peer = row["overall"], row["top"], row["comparison"]
    named = _n(overall["named"])
    if overall["named_unblocked"]:
        naming = [
            f'We found {_files(overall["named_unblocked"])} without a whole-site ban among {named} that name it.',
            f'The {named} files naming it include {_files(overall["named_unblocked"])} without a whole-site ban.',
            f'This survey includes {_files(overall["named_unblocked"])} with the name and no whole-site ban, out of {named} naming files.',
            f'The {named} files that mention its name do not all record a whole-site ban. Those without one total {_n(overall["named_unblocked"])}.',
            (f'A name identifies the crawler addressed by a group. The survey found {_files(overall["named_unblocked"])} '
             f'with that name and no recorded whole-site ban, out of {named}.'),
        ]
    else:
        naming = [
            f'Here, all {named} files that name it also contain a whole-site ban.',
            f'In the {named} files naming this crawler, every one also blocks the whole site.',
            f'The {named} files with its name all deny whole-site access in these readings.',
            f'Every one of the {named} files naming it also has a whole-site ban.',
            f'A ban accompanies each appearance of the name across {named} files.',
        ]
    questions = [
        ('Does a User-agent line mean it is blocked?', 'What do the top-ranked sites show?', 'Which nearby entry can I compare?'),
        ('What does naming this crawler tell me?', 'Are leading sites different?', 'How does the nearby crawler compare?'),
        ('Can a file name it and still allow it?', 'How do the shares compare by rank?', 'What other entry is close in the index?'),
    ]
    ranks = [
        (f'At the top of the ranking, {_p(top["named_pct"])} of readable files name it '
         f'and {_p(top["blocked_pct"])} block it. Across all ranks, those shares are '
         f'{_p(overall["named_pct"])} and {_p(overall["blocked_pct"])}.'),
        (f'For naming rules, {_p(top["named_pct"])} of the leading sample mentions it, '
         f'compared with {_p(overall["named_pct"])} overall. Whole-site blocking is '
         f'{_p(top["blocked_pct"])} at leading ranks and {_p(overall["blocked_pct"])} across the full sample.'),
        (f'Its name appears in {_p(top["named_pct"])} of readable leading files and {_p(overall["named_pct"])} overall. '
         f'Blocking affects {_p(top["blocked_pct"])} in the leading group and {_p(overall["blocked_pct"])} in all ranks.'),
        (f'Leading files record {_p(top["named_pct"])} with the name and {_p(top["blocked_pct"])} blocking it. '
         f'Across all readable files, the corresponding shares are {_p(overall["named_pct"])} '
         f'and {_p(overall["blocked_pct"])}.'),
        (f'Within readable robots.txt files near the top of the ranking, {_p(top["named_pct"])} name it '
         f'and {_p(top["blocked_pct"])} block it. Overall, naming reaches {_p(overall["named_pct"])} '
         f'and blocking {_p(overall["blocked_pct"])}.'),
    ]
    peer_token = escape(peer["token"])
    comparisons = [
        (f'{peer_token} is named by {_n(peer["named"])} files and blocked by {_n(peer["blocked"])}, '
         f'or {_p(peer["blocked_pct"])}. For this crawler, {named} files name it '
         f'and {_n(overall["blocked"])} block it, a {_p(overall["blocked_pct"])} share.'),
        (f'For comparison, {peer_token} has {_n(peer["named"])} files naming it and {_n(peer["blocked"])} blocks, '
         f'or {_p(peer["blocked_pct"])}. Our counts for this entry are {named} files with the name '
         f'and {_n(overall["blocked"])} blocking the whole site, or {_p(overall["blocked_pct"])}.'),
        (f'The nearby {peer_token} entry reports {_n(peer["named"])} files that name it and '
         f'{_n(peer["blocked"])} whole-site blocks, {_p(peer["blocked_pct"])} of readable files. '
         f'Here, {named} files mention the name and {_n(overall["blocked"])} block access, or {_p(overall["blocked_pct"])}.'),
    ]
    variant = (row["naming_position"] + overall["blocked_unnamed"]) % len(questions)
    answers = [naming[(row["naming_position"] + overall["named_blocked"]) % len(naming)],
               ranks[(row["naming_position"] + top["blocked"]) % len(ranks)],
               comparisons[(row["naming_position"] + peer["named"]) % len(comparisons)]]
    return list(zip(questions[variant], answers))


# The paragraphs follow the topics in the December source records. The lede,
# log notes, rule framing and FAQ use those same records and the survey row.
PERPLEXITY_AGENT = "Perplexity gives an example user-agent string and says the version number may change."
SEMRUSH_LIMIT = "Its Crawl-delay and wildcard notes cover Backlink Analytics only."
SEMRUSH_TOPICS = {
    "robots": "Semrush says to put robots.txt at the root of each host, including each subdomain.",
    "robots status codes": "Semrush asks for HTTP 200. For SemrushBot, it says a 4xx means no rules, a 5xx stops crawling across the site, and a 3xx is handled.",
    "delay": "Semrush says SemrushBot can take up to one hour or 100 requests to see a robots.txt change.",
    "verification": "Semrush gives no IP list and advises against blocking SemrushBot by IP, because it does not use consecutive IP blocks.",
    "contact": "If SemrushBot seems not to follow a rule, Semrush asks you to send the site address and log entries to bot@semrush.com.",
}
PERPLEXITY_FIREWALLS = ("Perplexity's page gives firewall setup steps for Cloudflare WAF and AWS WAF. It says to match each user agent with its own IP ranges. "
                        "Cloudflare's Bot Fight Mode can still challenge requests from Perplexity's bots, the page says, because custom firewall rules cannot skip it.")

OPERATOR_COPY = {
    "ExaSearchBot": {
        "lede": "Exa's crawler page says ExaSearchBot builds the search engine's index of public pages so Exa can find, retrieve and cite them.",
        "topics": {
            "purpose": "Exa's crawler page describes a search engine that discovers public web pages. It says indexing is what lets those pages be found, retrieved and cited through Exa.",
            "robots": "Exa says it checks robots.txt before a fetch. Its first choice is the ExaSearchBot group. With no group for its own name, it looks for rules written for major search engines and falls back to the * group if those are absent too.",
            "verification": "Exa says every request is signed under Web Bot Auth. The crawler page says a request can carry the right name even if it comes from someone else. Exa says the signature works as proof regardless of the request's IP address.",
            "removal": "Exa's page puts two tasks in different places. It says to use robots.txt to control crawling and a noindex robots meta tag or X-Robots-Tag header to remove a page already in search. Exa says it drops the page after it fetches it again.",
            "behaviour": "The crawler page says Exa limits the rate of requests to each site. It says the crawler leaves logins, paywalls and CAPTCHAs alone and submits no forms.",
        },
        "verification": "Exa's page says to check the HTTP Message Signature under RFC 9421 using the keys at https://crawler.exa.ai/.well-known/http-message-signatures-directory. It lists Signature, Signature-Input and Signature-Agent as the headers sent with each request.",
        "comparison": ("Search and retrieval", "Checks the named group first"),
        "differences": "The list and Exa's page agree on the operator and search role. The list leaves robots.txt open, while Exa spells out the order in which it checks groups.",
        "rules": "Exa's page says a group addressed to ExaSearchBot is read ahead of the rules a site wrote for major search engines and ahead of the * group.",
        "faq": [
            ("Can Exa see a new noindex tag before it fetches the page again?",
             "Exa's crawler page says it drops an indexed page after the next fetch. If you prevent that fetch with robots.txt, the crawler has no chance to read the new tag."),
        ],
    },
    "KeenableBot": {
        "lede": "Keenable.ai, Inc. says on its crawler page that KeenableBot builds a search index for AI agents and apps.",
        "topics": {
            "purpose": "Keenable's page says the crawler reads public web pages to keep its search index up to date. The index answers queries from AI agents and apps, and the page says those answers link back to their sources.",
            "effect of a block": "The crawler page says a site blocked from KeenableBot stays out of the Keenable index. It says that also takes the site out of answers drawn from the index.",
            "robots": "Keenable says it follows RFC 9309. Its crawler page says a group for one of its names comes ahead of the * group and a change takes effect when it next reads robots.txt.",
            "indexing rules": "Keenable's page lists noindex, nofollow and none. It says it reads them in a robots meta tag or X-Robots-Tag header and lets a site address them to keenablebot.",
            "verification": "The page says each agent makes requests from its own fixed set of IP addresses. It says which name a request claims means little if the address is outside that agent's list.",
            "history": "Keenable's change list marks September 2026 as the first time it published the page. The IP address lists were added in October 2026.",
        },
        "verification": "For KeenableBot, Keenable's page says to check the request address against https://app.keenable.ai/bot/keenablebot.json. Keenable says it is adding Web Bot Auth. At the time we read the page, it said the requests carried no signatures.",
        "comparison": ("Search index for AI agents and apps", "Reads robots.txt and uses named groups first"),
        "differences": "The list gives the same search purpose and shortens the operator name to Keenable. It leaves robots.txt unclear, while Keenable's page explains which group takes priority and when a rule takes effect.",
        "rules": "Keenable's page says to wait for its next robots.txt fetch after changing the KeenableBot group. It says disallowing the crawler also keeps the site out of the answers that use the index.",
        "faq": [
            ("Can I address a page's indexing rule just to KeenableBot?",
             "Keenable's crawler page says an instruction addressed to keenablebot applies to that crawler. It says to put the instruction in the robots meta tag or the X-Robots-Tag header."),
        ],
    },
    "ShapBot": {
        "lede": "Parallel's crawler page says ShapBot reads public web content for the search index that supports Parallel's web APIs.",
        "topics": {
            "purpose": "Parallel Web Systems says ShapBot discovers sites and collects publicly available web content. Its crawler page says this keeps the search index for its web APIs up to date.",
            "robots": "Parallel's crawler page says ShapBot follows the ShapBot group when a site provides one and the * group otherwise. The page puts the wait for a robots.txt change at about a day.",
            "rate": "The crawler page says a Crawl-delay in the ShapBot group slows the crawl. It also says the bot slows down if a server limits its requests, is overloaded or stops responding.",
            "verification": "Parallel says it signs ShapBot requests with HTTP Message Signatures under Web Bot Auth, RFC 9421. The crawler page publishes both the signature keys and the list of IP addresses.",
            "effect of a block": "Parallel's bots page says restricting ShapBot keeps the content out of its index. The page says that can make the content harder to find through its web APIs and search features.",
        },
        "verification": "Parallel's crawler page gives the IP address list at https://docs.parallel.ai/resources/shapbot.json. To check the signature, the page points to the keys at https://shapbot.parallel.ai/.well-known/http-message-signatures-directory.",
        "comparison": ("Search index for web APIs", "Uses the ShapBot group or the * group"),
        "differences": "Both sources name Parallel and say the crawler follows robots.txt. The list gives it the broader role of supplying AI data, while the crawler page explains how it finds sites for the search index behind the web APIs.",
        "rules": "Parallel's crawler page says to give robots.txt changes about a day. If you already have a * group, check what you put in the ShapBot group because the page says the crawler uses the named group when it exists.",
        "faq": [
            ("Which server responses make ShapBot pause?",
             "Parallel's crawler page says the crawler pauses if it receives a 429 or 503 response with a Retry-After header. The page also gives Crawl-delay as a way to slow ShapBot without blocking it."),
        ],
    },
    "Shap-User": {
        "lede": "Parallel's bots page says Shap-User marks requests made on behalf of users so site owners can see when a user asked for content.",
        "topics": {
            "purpose": "Parallel Web Systems says Shap-User is the name it uses when it reads content for a user. The bots page says it does not use that name to crawl the web automatically.",
            "control": "Parallel's page describes this name as a way to see when a user asked for a fetch. It points site owners to ShapBot to manage automated crawling. The bots page leaves open whether a Shap-User group in robots.txt has any effect.",
            "verification": "The bots page says Parallel signs Shap-User requests with HTTP Message Signatures under Web Bot Auth. It gives Shap-User's own keys for checking that signature.",
        },
        "verification": "Parallel's bots page says to verify the Web Bot Auth signature using the public keys at https://shap-user.parallel.ai/.well-known/http-message-signatures-directory.",
        "comparison": ("Identifies fetches made on behalf of users", "No Shap-User group policy stated"),
        "differences": "The list leaves the operator unclear, while the bots page names Parallel. The list calls it an AI assistant and the bots page describes a name used to identify fetches made for users. Neither source confirms a robots.txt rule for Shap-User.",
        "rules": "These examples use the name we counted in the survey. Parallel's bots page gives no promise that either group controls a Shap-User fetch. For automated crawling, it points to ShapBot.",
        "faq": [
            ("Did any files name Shap-User without blocking every path?",
             "One of the 61 readable files that named Shap-User lacked a whole-site block for it. A rule in a site's file records the site's instruction. Parallel's bots page gives no account of how Shap-User handles it."),
        ],
    },
    "Channel3Bot": {
        "lede": "Channel3's crawler page says Channel3Bot puts products into its catalog so AI agents can find them.",
        "topics": {
            "purpose": "Channel3's page says the crawler reads product detail pages for the Channel3 catalog. It collects product images, titles and descriptions, along with stock status and the versions of a product that are available.",
            "robots": "The crawler page says Channel3Bot respects robots.txt at the root of the primary domain. Channel3 says its bot has a limit on how many requests it makes to a site at the same time.",
            "verification": "Channel3 says it uses a DNS check in both directions to verify a request. The page advises against keeping a fixed list of its addresses because they can change without notice.",
            "where it connects from": "The crawler page says requests come from AWS ECS instances. Channel3 says it crawls only from IP addresses based in the US.",
        },
        "verification": "Channel3's page says to look up the name for the request's IP address. The name should end in bot.trychannel3.com. Look up that name in turn and check that it gives back the address from the request.",
        "comparison": ("Product catalog for AI agents", "Reads robots.txt from the primary domain"),
        "differences": "The community list has a broad search label and leaves the owner and robots.txt behavior unclear. Channel3's page names Channel3, narrows the scope to products and says where it reads the rules.",
        "rules": "Channel3's page says to put robots.txt at the root of the primary domain. It says its crawler does not support robots.txt files on subdomains, so a rule in a subdomain's file alone will not set this policy.",
        "faq": [
            ("Will a search for Channel3Bot find both published log signatures?",
             "Channel3's crawler page publishes two user-agent strings. Only the longer string contains Channel3Bot. The shorter string begins with Channel3/1.0 and can be searched for using that value."),
        ],
    },
    "AIWebIndex": {
        "lede": "Lyrenth Inc.'s bot page says AIWebIndex builds its index of the public web.",
        "topics": {
            "purpose": "Lyrenth's bot page says AIWebIndex reads public pages for its web index. Lyrenth says it does not train foundation models on the pages it crawls.",
            "robots": "The bot page says AIWebIndex follows RFC 9309, honors Disallow, Crawl-delay and Sitemap, and backs off on HTTP 429 and 503. Lyrenth says the bot stops when it cannot read robots.txt.",
            "rate": "Lyrenth gives a limit of one page every 2 seconds per site, with more time between pages if the site's Crawl-delay requires it. The bot page says it renders pages that need a browser at most once every 10 seconds per site.",
            "pause": "The bot page says that an HTTP 418 response pauses requests to the whole site for 30 days. Lyrenth says five HTTP 403 responses in a row trigger the same pause.",
            "verification": "Lyrenth's page offers three ways to check a request. It publishes source IP ranges, signs requests with Web Bot Auth and gives a reverse DNS check under lyrenth.com.",
        },
        "verification": "Lyrenth's bot page says to compare the source IP address with https://lyrenth.com/bot/ip-ranges.json. It also lists a Web Bot Auth signature under RFC 9421 and a DNS check. The name returned for the IP is under lyrenth.com, and a forward lookup of that name confirms the address.",
        "comparison": ("Index of the public web", "Follows robots.txt and stops if it cannot read the file"),
        "differences": "The community list and the bot page agree on Lyrenth, the web index and following robots.txt.",
        "rules": "Lyrenth's bot page says AIWebIndex follows a site's Crawl-delay if it calls for a longer wait than the crawler's own limit. It says the file must be readable before the crawler proceeds.",
        "faq": [
            ("Does Lyrenth give browser renders the same rate as other AIWebIndex requests?",
             "Lyrenth's bot page gives AIWebIndex a ceiling of one page every 2 seconds per site. A page it has to render in a browser is subject to the slower ceiling of one render every 10 seconds per site."),
        ],
    },
    "PerplexityBot": {
        "lede": "Perplexity's crawler page says PerplexityBot finds websites to show and link in its search results.",
        "topics": {
            "purpose": "Perplexity says this crawler serves its search results and does not gather content for AI foundation models.",
            "robots": "Perplexity's page lists the PerplexityBot tag for robots.txt. It says the settings for its names work independently and a change can take up to 24 hours to take effect.",
            "effect of allowing": "For a site that wants to appear in Perplexity's search results, the page recommends allowing this crawler both in robots.txt and from the IP ranges Perplexity publishes.",
            "user agent": PERPLEXITY_AGENT,
            "verification": "Perplexity says to combine a match on the user agent with a check of the request's IP address. It gives the PerplexityBot IP list as the source for firewall rules.",
            "firewalls": PERPLEXITY_FIREWALLS,
        },
        "verification": "Compare the address in the log with https://www.perplexity.ai/perplexitybot.json, the list Perplexity gives for this crawler.",
        "comparison": ("Finds and links websites for search", "PerplexityBot tag, set independently"),
        "differences": "The community list and Perplexity's page both tie the name to search results. The page also explains how to allow the published search IP ranges and how long a rule change can take.",
        "rules": "Perplexity says its tags work independently. To keep a site open for search, the page recommends allowing PerplexityBot in the file and permitting its IP ranges at the firewall.",
        "faq": [
            ("Does opening robots.txt alone cover firewall access for PerplexityBot?",
             "Perplexity's page calls out both places. Check whether a block sits in robots.txt or in front of the site at the firewall. The page gives separate IP lists for its search crawler and its user fetcher."),
            ("What can I check if a recent rule change has not taken effect?",
             "Perplexity's crawler page says its systems can take up to 24 hours to reflect a change. Check when you updated the file and when the request was logged. Look for the PerplexityBot name and source address because a change for a different tag works independently."),
        ],
    },
    "Perplexity-User": {
        "lede": "Perplexity's crawler page says a question from a user can lead Perplexity-User to fetch a web page for an answer.",
        "topics": {
            "purpose": "Perplexity says that when someone asks a question, it may visit a page to help answer it. It can include a link to that page in its response.",
            "not a crawler": "Perplexity's page says this name is used for user actions. It rules out web crawling and collection for training AI foundation models.",
            "robots": "The page lists Perplexity-User among the tags that control site access. It also says these fetches generally ignore robots.txt because a user asked for them.",
            "user agent": PERPLEXITY_AGENT,
            "verification": "Perplexity says to combine a match on the user agent with a check of the request's IP address. It gives the Perplexity-User IP list as the source for firewall rules.",
        },
        "on_sibling_page": ("firewalls",),
        "sibling_note": "The same page gives firewall setup steps for Cloudflare WAF and AWS WAF and a warning about Cloudflare's Bot Fight Mode. Our PerplexityBot page records those.",
        "limits": "The page leaves open when a Perplexity-User fetch would follow a robots.txt rule.",
        "verification": "Compare the address in the log with https://www.perplexity.ai/perplexity-user.json, the list Perplexity gives for this fetcher.",
        "comparison": ("Fetches a page to help answer a user's question", "Generally ignores rules for user fetches"),
        "differences": "The list gives a flat “No” for robots.txt. Perplexity's page describes what generally happens and leaves open which requests, if any, would use the file.",
        "rules": "These examples show the name as counted in the survey. Perplexity says user fetches generally ignore robots.txt. Its firewall steps give a separate way to match requests using the IP list at https://www.perplexity.ai/perplexity-user.json.",
        "faq": [
            ("Does a Perplexity-User block in the survey show that a fetch was stopped?",
             "The survey counts rules in files. Perplexity says these fetches generally ignore the file, so a block in the survey records what the site wrote. To see a request and its response, look for the name and check the IP address in the server log."),
        ],
    },
    "GPTBot": {
        "lede": "OpenAI's crawler overview says GPTBot collects pages that may be used to train generative AI foundation models.",
        "topics": {
            "purpose": "OpenAI says it uses GPTBot to help make its generative AI models more useful and safe. The pages it crawls may go into training for those models.",
            "effect of a block": "OpenAI's overview says disallowing GPTBot indicates that the site's content should stay out of training for generative AI foundation models.",
            "robots": "OpenAI gives separate robots.txt tags for GPTBot and OAI-SearchBot. Its example keeps the search crawler open for search results while disallowing GPTBot.",
            "one crawl for two uses": "When both bots have access, OpenAI says it may use what it reads on one crawl for both purposes. The overview says this avoids visiting the same content twice.",
            "robots.txt fetches": "OpenAI says it may mark a robots.txt fetch in the user agent itself. The marker can help pick out reads of the file in logs that lack request paths.",
            "user agent": "OpenAI gives an example string and says its version number can change.",
            "verification": "OpenAI's overview publishes a list of IP addresses for GPTBot.",
        },
        "verification": "The GPTBot address list in OpenAI's overview is https://openai.com/gptbot.json. Compare it with the source address on a matching log line.",
        "comparison": ("Content that may go into training foundation models", "Independent GPTBot and OAI-SearchBot tags"),
        "differences": "The list describes training OpenAI's products in broad terms. OpenAI's overview specifies foundation model training and explains how to set a policy for it separately from search.",
        "rules": "OpenAI's example addresses GPTBot and OAI-SearchBot in separate groups. The GPTBot group expresses the training choice. The overview says the search choice is independent.",
        "faq": [
            ("Why might logs show only one crawl when both OpenAI bots have access?",
             "OpenAI says allowing both tags lets it use the results of a single crawl for both purposes. A count of visits in the log therefore does not tell you how many permitted uses the pages have."),
        ],
    },
    "OAI-AdsBot": {
        "lede": "OpenAI's crawler overview says OAI-AdsBot checks the safety of pages submitted as ads on ChatGPT.",
        "topics": {
            "purpose": "OpenAI says it may visit the landing page after someone submits an ad. The overview describes that visit as a check that the page meets its ad policies.",
            "ad relevance": "The overview says OpenAI may also read the landing page to decide when the ad would be most relevant to show to users.",
            "scope": "OpenAI limits this crawler to pages submitted as ads. Its overview says the data from these visits stays out of generative AI foundation model training.",
            "user agent": "OpenAI's overview gives the full user-agent string shown in the log example below.",
            "verification": "OpenAI publishes a separate address list for this crawler in the overview.",
        },
        "limits": "The overview leaves open how OAI-AdsBot handles its own robots.txt group. The sentence that names robots.txt tags covers OAI-SearchBot and GPTBot.",
        "verification": "Use a name match to find a line, then compare its request address with https://openai.com/adsbot.json, the IP list in OpenAI's overview for the ad crawler.",
        "comparison": ("Checks submitted ad landing pages", "No policy given for this name"),
        "differences": "The community list mentions ad checks and targeting. The overview says what the crawler reads for both tasks, the submitted landing page, and leaves the robots.txt question open as the list does.",
        "rules": "The groups below use the name counted in the survey. OpenAI's overview gives no promise that a group controls a visit. When checking requests at your firewall, the overview gives the ad crawler's own IP list at https://openai.com/adsbot.json.",
        "faq": [
            ("Which page should I check in my log after I submit an ad?",
             "Start with the landing page you submitted. OpenAI's overview limits OAI-AdsBot to pages submitted as ads. If you find the name on a request for that path, the published address list gives you a way to check the source address."),
            ("Does the ad overview give the same control as it gives for GPTBot?",
             "The overview names GPTBot in its robots.txt guidance and describes ad checks separately. A rule written for OAI-AdsBot in a file shows a choice made by the site owner. The overview leaves the effect of that rule open."),
        ],
    },
    "SemrushBot-SWA": {
        "lede": "Semrush's bot page gives a block rule for the crawler that checks URLs for its SEO Writing Assistant.",
        "topics": {
            "purpose": "Semrush says its SEO Writing Assistant uses crawler data to check if a URL can be reached. The block group for those checks is named SemrushBot-SWA.",
            **SEMRUSH_TOPICS,
        },
        "on_sibling_page": ("delay", "verification", "contact"),
        "sibling_note": "The same Semrush page also says how long a robots.txt change takes to be seen, what it advises about blocking by IP address and where to write. Our SemrushBot-OCOB page records those.",
        "limits": "The page gives no full user-agent string for SemrushBot-SWA. " + SEMRUSH_LIMIT,
        "log_note": "Semrush's page gives the group name for URL checks and no full user-agent string. Search the log for the host of the URL you asked SEO Writing Assistant to check.",
        "verification": "A log match gives you a line to include when asking Semrush about a rule. Its bot page asks for both that evidence and the site address.",
        "comparison": ("Checks whether a URL can be reached for SEO Writing Assistant", "Shows a block group for URL checks"),
        "differences": "Both sources connect this name with checking URLs for SEO Writing Assistant. The bot page shows the group to use when blocking those checks.",
        "rules": "Use the SemrushBot-SWA group for the URL checks named in Semrush's block example. The page asks for a robots.txt file on each host, so put the group on the host whose URLs you want to cover.",
        "faq": [
            ("Where does the SemrushBot-SWA rule go for a page on a subdomain?",
             "Semrush's bot page asks for a robots.txt file at the top of each subdomain. Use the host of the URL the SEO Writing Assistant is checking. You can look in that host's log for requests for its file and check what response the server sent."),
            ("What does a whole-site block tell me about the result of a URL check?",
             "Our survey tells you how many files gave a whole-site instruction. Semrush describes the address check as testing whether a URL is reachable. To see what happened for a specific URL, compare the rule for its host with the response in the log for that path."),
            ("Which group should I check when a writer reports that a URL check failed?",
             "Look for SemrushBot-SWA in the file. Semrush gives the SEO Writing Assistant its own block example and describes Backlink Analytics under SemrushBot. Checking the group by name helps you find the rule that applies to the writer's tool before you change rules for other tools."),
        ],
    },
    "SemrushBot-OCOB": {
        "lede": "Semrush's bot page gives SemrushBot-OCOB as the name in its block rule for Content Toolkit crawling.",
        "topics": {
            "purpose": "Semrush's bot page lists Content Toolkit reports as a use of SemrushBot data. It puts the SemrushBot-OCOB block example under crawling for Content Toolkit.",
            **SEMRUSH_TOPICS,
        },
        "on_sibling_page": ("robots", "robots status codes"),
        "sibling_note": "The same Semrush page also says where the robots.txt file must sit and how SemrushBot reads the file's status codes. Our SemrushBot-SWA page records those.",
        "limits": "The page gives no full user-agent string for SemrushBot-OCOB and does not use the name ContentShake. " + SEMRUSH_LIMIT,
        "log_note": "Semrush gives SemrushBot-OCOB as a rule name for Content Toolkit without a full string for comparison. Search the same time range as the requests for the report's target pages.",
        "verification": "When reading requests to a report's target pages, keep the lines that show the path, time and user agent. Semrush's bot page asks for log entries and the site address if a rule seems not to be followed.",
        "comparison": ("Crawls for Content Toolkit reports", "Shows a Content Toolkit block group"),
        "differences": "The community list links the name to ContentShake AI. Semrush calls it Content Toolkit on this page. The page leaves the link between those product names open.",
        "rules": "Semrush shows a whole-site block addressed to SemrushBot-OCOB. If you change that group on a host that supplies pages for a report, check the response for that host's robots.txt as well as the rule inside it.",
        "faq": [
            ("What can I check if my Content Toolkit block does not seem to work?",
             "Look for the response to the file itself in your log. Semrush's page describes how SemrushBot treats server responses and how long it can take to see changes. Check the time that the rule went live against the time of the log entries you send to Semrush."),
            ("Does a match in my log tell me which tool used the page?",
             "Semrush names Content Toolkit in its block example and gives examples for other tools on the same page. A search for SemrushBot-OCOB picks out that spelling in your logs. The page supplies no full user-agent string you could compare with a match."),
        ],
    },
    "Panscient": {
        "lede": "Panscient's crawler FAQ gives panscient.com as the production crawler's name and pantest as the name for testing.",
        "topics": {
            "user agent": "The FAQ gives panscient.com for the production crawler and pantest for the test crawler. It gives no longer user-agent string.",
            "robots": "Panscient says it obeys the Robot Exclusion Standard. The FAQ shows two groups, one for each name, each with a Disallow: / line.",
            "frequency": "Panscient says the crawler makes at most one request per second to a domain and usually makes far fewer. Its FAQ says it refreshes the full collection quarterly, while some sets of data can be collected and delivered as often as daily.",
            "discovery": "The FAQ says the main starting points are Verisign's public list of registered .com domains and links the crawler finds on the public web.",
            "missing pages": "Panscient says the crawler may fetch an address that no longer exists if it found a link to it elsewhere. The FAQ says this is normal and the crawler records the response.",
            "contact": "Panscient gives crawler@panscient.com for crawler questions.",
            "privacy notice": "The same page carries a California privacy notice updated June 3, 2025. The notice says that the personal information it describes comes from publicly available web sources.",
        },
        "limits": "The FAQ leaves open how Panscient uses the collected pages. It gives no list of request IP addresses.",
        "comparison": ("Describes collection from public sites", "Shows a block group for panscient.com"),
        "differences": "The community list files this crawler under Panscient and also records panscient.com. The FAQ writes its rule for panscient.com. The list describes machine learning and AI analysis, while the FAQ describes how the pages are collected.",
        "rules": "Panscient's example addresses the production group to panscient.com. The FAQ also shows a separate group with Disallow: / for pantest if you want to block the test crawler.",
        "faq": [
            ("Why might a log show a Panscient request for a page I removed?",
             "The FAQ says the crawler follows links it finds on the public web and records the response from the address. A link on another site may still point to that address after you remove your page."),
        ],
    },
    "Applebot": {
        "lede": "Apple's support page says Applebot collects data that helps power search in Spotlight, Siri and Safari.",
        "topics": {
            "purpose": "Apple says allowing Applebot in robots.txt lets a site's content appear in search results in Spotlight, Siri and Safari.",
            "training": "Apple says the data may help train its foundation models. It gives publishers a separate training control in robots.txt under Applebot-Extended.",
            "generated answers": "Apple says it may use crawled data to give AI models more context when they produce answers in Siri and Search. It gives the nosnippet meta tag, applied to specific content, as the way to opt out of those answers.",
            "robots": "Apple says Applebot reads standard rules for its name during general search crawls. If the file names Googlebot and leaves out Applebot, Apple says Applebot uses the Googlebot rules. Its page says crawl-delay has no effect on Applebot.",
            "crawl rate": "Apple says the crawl slows down on its own when a site responds slowly or returns errors. It also stores copies of content to avoid fetching it again when it can.",
            "rendering": "The support page says Applebot may render a page in a browser. If robots.txt blocks JavaScript, CSS or other resources, Apple says the page might render incorrectly.",
            "indexing rules": "Apple lists noindex, nosnippet, nofollow, none and all for the robots meta tag. It also supports the X-Robots-Tag header, which can carry a rule just for applebot.",
            "paywalled pages": "Apple says marking a page false with the isAccessibleForFree property keeps its content out of the context used for AI answers. Apple says the page can still show up in search and the setting works per page.",
            "verification": "Apple's support page gives both a reverse DNS check and a list of IP ranges for Applebot.",
            "user agent": "Apple gives these examples and says the browser version in the string may change while the format stays the same.",
            "contact": "Apple gives applebot@apple.com for questions.",
        },
        "verification": "Apple says a reverse DNS lookup of an Applebot address generally gives a name under *.applebot.apple.com. The support page also points to a JSON list of Applebot IP ranges you can check against the source address.",
        "comparison": ("Supplies search and may support training and answers", "Reads Applebot groups for general search crawling"),
        "differences": "The list calls Applebot a search crawler and leaves the operator unclear. Apple names itself and describes how the crawl data can also be used for model training and generated answers.",
        "rules": "Apple says the Applebot group sets the rules for general search crawling. In a file with a Googlebot group and no Applebot group, Apple says its crawler uses the Googlebot instructions.",
        "faq": [
            ("Will letting Applebot fetch the page also let it load the styles?",
             "Apple says the crawler may render the page in a browser. Check the rules for its CSS and JavaScript paths as well as the page path. Apple says blocked resources can keep the crawler from rendering the page properly."),
        ],
    },
    "Applebot-Extended": {
        "lede": "Apple's support page says Applebot-Extended lets publishers opt out of model training on content fetched by Applebot.",
        "topics": {
            "purpose": "Apple describes Applebot-Extended as a secondary user agent that gives publishers control over how the company uses their content.",
            "effect of a block": "Apple says blocking the name opts a site out of training the general purpose foundation models behind generative AI features across Apple products, including Apple Intelligence, Services and Developer Tools.",
            "not a crawler": "Apple says Applebot-Extended does not crawl webpages. The name controls how Apple uses data from the Applebot crawl.",
            "search": "Apple says pages can still show up in search results after a site disallows Applebot-Extended. It also says the rule has no role in Search ranking.",
            "what a block leaves open": "The support page says Applebot can still crawl pages for Spotlight, Siri and Safari if its own rules allow access. This can happen even where the site blocks Applebot-Extended and sets nosnippet.",
            "generated answers": "Apple's support page gives nosnippet as the separate way to keep content out of AI-generated answers in Siri and Search.",
            "apple's stated reason to allow": "Apple says allowing the name helps it improve what its generative AI models can do and how well they work.",
        },
        "log_note": "Apple gives no log string for Applebot-Extended. Its support page says the name does not make requests for webpages and gives crawl examples for Applebot.",
        "comparison": ("Controls training use of Applebot data", "Opt out of foundation model training"),
        "differences": "The community list ties the name broadly to features in Siri, Spotlight, Safari and Apple Intelligence. Apple's page explains which decision the name controls. A block applies to training, and Apple says it has no effect on inclusion or ranking in Search.",
        "rules": "Apple says to use an Applebot-Extended group for the training choice. A site that wants to stay discoverable can keep its Applebot crawl rules in place while changing this group.",
        "faq": [
            ("Should I use this group to keep a page out of a generated Siri answer?",
             "Apple describes two controls. Its support page gives Applebot-Extended for opting out of foundation model training. To keep a specific page out of generated answers in Siri and Search, it gives the nosnippet meta tag."),
        ],
    },
    "Google-Extended": {
        "lede": "Google's page for Google-Extended says the token controls some uses of content that other Google crawlers collect.",
        "topics": {
            "purpose": "Google calls Google-Extended a standalone token for two choices outside Search. It covers training future foundation models behind Google's commercial generative AI products and providing those products with content when they answer a prompt.",
            "grounding": "Google calls that use at the time of a prompt grounding. It says the model receives content from the Google Search index so the answer can be more factual and relevant.",
            "what it does not cover": "Google exempts work to detect spam, abuse, security threats and fraud. The token also leaves out models built for specific tasks, accessibility, transcription, translation and uses already covered by other consents.",
            "search": "Google says Google-Extended has no effect on whether a site appears in Search or how it ranks there. For AI Overviews and AI Mode in Search, the page points to the Search generative AI control in Google Search Console.",
            "no separate crawler": "The token page says Googlebot, GoogleOther and other crawlers for training and grounding record the setting for each page. Google says its systems then apply the choice to later training and grounding outside Search.",
            "user agent": "Google's common crawlers and user agents page says Google-Extended has no separate HTTP user-agent string. It says requests use existing Google user agents and the token is used to set a policy in robots.txt.",
            "limits": "Google says blocking the token on one site leaves the same or similar content on other sites available for use if they allow it. The page says models may still refer or link to the site that blocked the token.",
            "where the rule lives": "Google puts the token in robots.txt at the root of the site. The page says a rule can cover the whole site or just some paths and asks owners to think about each domain where their content appears.",
            "planned change": "Google says it plans to support a shared training preference in early 2027 and gives __usage_ai-training as the user-agent name for that preference.",
        },
        "comparison": ("Training and grounding in covered generative AI products outside Search", "Robots.txt product token applied to later use"),
        "differences": "The list gives model training as the use. Google's token page adds grounding in covered products. It says Google's existing crawlers record the setting when they visit a page.",
        "rules": "Google says to write the Google-Extended group at the site root. Use a path if you want Google's systems to apply your preference to part of the site. The examples cover the whole site.",
        "faq": [
            ("Can a block on my site cover a copy published on another domain?",
             "Google's token page tells owners to account for the domains that publish or republish their content. It says the same or similar content may remain available for training or grounding if another site still allows it."),
        ],
    },
    "Google-CloudVertexBot": {
        "lede": "Google's common crawlers page says this token controls crawls that site owners request to build Vertex AI Agents.",
        "topics": {
            "purpose": "Google says it uses crawling preferences addressed to Google-CloudVertexBot for crawls site owners request while building Vertex AI Agents.",
            "search": "Google's page limits the token's effect to crawls for Vertex AI Agents. It says this leaves Google Search and other products outside the scope of the token.",
            "user agent": "Google's common crawlers page gives Google-CloudVertexBot as the part of the user agent to look for in an HTTP request. It gives no full user-agent string.",
            "robots": "The page lists Google-CloudVertexBot and Googlebot as robots.txt tokens for this crawler. Google says a rule can apply when either token matches and that its common crawlers obey robots.txt on automatic crawls.",
            "verification": "Google says a request can falsely claim a user agent. The common crawlers page points to IP ranges and reverse DNS to check where it came from.",
            "scope of the list": "The page says it covers names that are more likely to appear in server logs. Google makes no claim that it lists every crawler.",
        },
        "verification": "Google says common crawlers generally use the ranges in common-crawlers.json. The page gives crawl-***-***-***-***.googlebot.com and geo-crawl-***-***-***-***.geo.googlebot.com as the reverse DNS patterns.",
        "comparison": ("Site owner requests to crawl for Vertex AI Agents", "Google-CloudVertexBot or Googlebot can match"),
        "differences": "The list describes building and managing models with Vertex AI. Google's common crawlers page gives a narrower case, when a site owner asks for a crawl to build Vertex AI Agents. The list says the crawler follows robots.txt, and Google names the tokens that can match.",
        "rules": "Google lists this group for the crawls it describes and also lists Googlebot as a match. When you read your site's policy for a Vertex AI Agents crawl, check whether you have a Googlebot group in the file too.",
        "faq": [
            ("Does a rule for Google-CloudVertexBot change Google Search?",
             "Google says this token affects crawls requested by site owners to build Vertex AI Agents. Its common crawlers page says the token has no effect on Search. If you are checking a specific request, look for the published substring in the user agent and check the source of the request."),
        ],
    },
    "Google-NotebookLM": {
        "lede": "Google's user-triggered fetchers page lists Google-NotebookLM as a former name for the Gemini Notebook fetcher.",
        "topics": {
            "renamed": "Google lists Google-NotebookLM as the former agent and says it was supported until August 2026. The page gives mobile and desktop strings under the newer name Google-GeminiNotebook.",
            "purpose": "Google says that when a Gemini Notebook user supplies a source URL for a project, the fetcher can request that individual address.",
            "robots": "Google says a person starts this kind of fetch through a Google product. Its page says those requests generally ignore robots.txt because they come from a user action.",
            "verification": "The page warns that a request can claim a user agent it does not own. Google publishes address ranges and gives reverse DNS patterns for its user-triggered fetchers.",
            "scope of the list": "Google's page covers names most likely to turn up in logs and says it does not list every requestor.",
        },
        "limits": "Google gives no full user-agent string for the old name. The page leaves open what servers see under that name after August 2026.",
        "log_note": "Google's fetcher page gives no full user-agent string for Google-NotebookLM. Use the old name to check older logs and the published strings below when looking for the current fetcher.",
        "verification": "For user-triggered fetchers, Google's page lists user-triggered-fetchers.json, user-triggered-fetchers-google.json and user-triggered-agents.json. It gives the reverse DNS patterns ***-***-***-***.gae.googleusercontent.com and google-proxy-***-***-***-***.google.com.",
        "comparison": ("Former name of a fetcher for URLs added to a project", "User-triggered fetchers generally ignore robots.txt"),
        "differences": "The list leaves the operator and robots.txt behavior unclear. Google gives the former name and date in its fetcher list. The page describes the usual behavior of user-triggered fetchers as a group.",
        "rules": "These examples show the older name counted in the survey. Google says user-triggered fetchers generally ignore robots.txt. It gives address range files for checking where those requests come from.",
        "faq": [
            ("Which name should I look up when a new source is added in Gemini Notebook?",
             "Google's fetcher page gives Google-GeminiNotebook as the current name. Start with that name, then compare the matching line with the mobile and desktop examples and Google's address or DNS information."),
        ],
    },
    "CCBot": {
        "lede": "Common Crawl's CCBot page says the foundation collects web data for an open repository that anyone can access and study.",
        "topics": {
            "purpose": "Common Crawl describes itself as a nonprofit foundation. It says its goal is to build and maintain an open collection of web crawl data for anyone to use and analyze.",
            "robots": "Common Crawl shows a CCBot group with Disallow: / for a site that wants to prevent crawling.",
            "impostors": "The CCBot page says other crawlers can claim this name. Common Crawl recommends checking that a request really comes from its crawler.",
            "verification": "Common Crawl says CCBot runs on dedicated address ranges. It gives reverse DNS names under crawl.commoncrawl.org and says it does not yet support that check over IPv6.",
            "opt-out registry": "The CCBot page links to a post about the Opt-out Registry and points readers to the Common Crawl FAQ for more information.",
        },
        "limits": "Common Crawl's page leaves open how often CCBot visits a site. It does not discuss using the data for AI training.",
        "verification": "Check the request address against https://index.commoncrawl.org/ccbot.json, which Common Crawl gives for IPv4 and IPv6. It says the reverse DNS check under crawl.commoncrawl.org is available for IPv4.",
        "comparison": ("Makes an open collection of web crawl data", "Shows a robots.txt block for CCBot"),
        "differences": "Both sources describe a web crawl dataset that others can use. The community list describes machine learning and AI as examples of reuse. Common Crawl's page describes access to the dataset and leaves individual uses open.",
        "rules": "The block below follows Common Crawl's example for preventing new crawls of a site. If you are checking requests that still carry the name, the CCBot page asks you to verify where they came from.",
        "faq": [
            ("How can I check an IPv6 request that says it is CCBot?",
             "Common Crawl says its reverse DNS method is unavailable over IPv6. Look up the source address in the published JSON ranges. The page cautions that a match on the crawler name alone can come from another crawler."),
            ("Can I use the survey to tell how often CCBot visits?",
             "These counts come from robots.txt files. For a count of visits, use your access log, verify the requests against the published ranges and count their times over the period you want to check."),
        ],
    },
    "Meta-ExternalFetcher": {
        "lede": "Meta's crawler page says Meta-ExternalFetcher opens individual links when users ask for them.",
        "topics": {
            "purpose": "Meta says the fetcher can open an individual link for a user. Its page says this helps evaluate and improve AI features that navigate websites to carry out tasks for people.",
            "robots": "Meta says this fetcher may bypass robots.txt because the fetch was requested by a user.",
            "user agent": "Meta's page says a log may show a form like the user-agent string below. It also describes a form that appends a link to the crawler page.",
            "delay": "Meta says its crawlers may keep a copy of robots.txt for up to 24 hours. It asks site owners to allow that long for a change to take effect.",
            "meta's stated preference": "Meta asks site owners to put preferences in robots.txt. Its page says to use the file instead of formats such as NoAI tags.",
        },
        "limits": "The page lists no IP addresses for Meta-ExternalFetcher. Its robots.txt examples use meta-externalagent and meta-externalads.",
        "comparison": ("Fetches individual links for a user", "May bypass rules on user requests"),
        "differences": "The list leaves the operator unclear and puts “No” under following robots.txt. Meta names the fetcher and says it may bypass a rule for a user request. The page does not give an unconditional rule for all fetches.",
        "rules": "These groups show the name that site owners used in the survey. Meta's examples address other names, and its crawler page says a fetch requested by a user may bypass the file.",
        "faq": [
            ("Does Meta's cache window tell me when a block will stop a user fetch?",
             "Meta gives a cache window of up to 24 hours for its crawlers. For this fetcher, the page separately says user requests may bypass the file. A rule in the survey gives the site's stated choice. A log line shows what response the server sent to a request."),
        ],
    },
}

LOOKUP_NOTES = {
    "AzureAI-SearchBot": (
        "We searched the web for the token with Microsoft's name and read Microsoft's Web IQ FAQ at https://learn.microsoft.com/en-us/web-iq/resources/faq.",
        "The FAQ does not contain the token, and we found no operator page that names it.",
    ),
    "ChatGLM-Spider": (
        "We searched the web for the token and read the home page at https://www.zhipuai.cn/.",
        "The home page says nothing about a crawler or robots.txt, and we found no operator page that names the token.",
    ),
    "Echobot Bot": (
        "We searched the web for the token.",
        "The directories we found disagree on who runs it. We found no operator page that names it.",
    ),
    "Kangaroo Bot": (
        "We checked https://kangaroollm.com.au/kangaroo-bot/, the address that bot directories give for its documentation.",
        "That address forwarded to a parked domain with no crawler information.",
    ),
    "YaK": (
        "We checked http://linkfluence.com/, an address bot directories report in the user-agent string. It led to a Meltwater product page at https://www.meltwater.com/en/use-case/consumer-intelligence.",
        "The product page gives no crawler name, user-agent string or rules for robots.txt.",
    ),
}

CLI_FAQ = [("Does the CLI overview tie web search or scraping to the qodercli name in robots.txt?",
            "The overview says the built-in search and scraping tools retrieve current information. "
            "It gives no robots.txt name for either tool. Our survey counted the name site owners put in their files.")]

METHOD_LINK = '<p>Read the <a href="/learn/ai-crawler-directives/">survey method</a>.</p>'
REFERENCE_READ = "October 2026"
LOG_EXAMPLE_PREFIX = '192.0.2.1 - - [{day}:00:00:00 +0000] "GET /example HTTP/1.1" 200 - "-" '


def _paragraph(text: str, css: str = "") -> str:
    """Escape prose and link any source addresses without changing their text."""
    parts = re.split(r'(https?://[^\s<>"]+)', text)
    for i in range(1, len(parts), 2):
        url = parts[i].rstrip(".,)")
        address = escape(url)
        parts[i] = f'<a href="{address}">{address}</a>' + parts[i][len(url):]
    attr = f' class="{css}"' if css else ""
    return f'<p{attr}>' + "".join(escape(part) if i % 2 == 0 else part
                                 for i, part in enumerate(parts)) + '</p>'


def _source_line(url: str, read: str, *, served_at: str | None = None,
                 dated: str | None = None, title: str | None = None) -> str:
    address = escape(url)
    served = ""
    if served_at and served_at != url:
        target = escape(served_at)
        served = f', served at <a href="{target}">{target}</a>'
    label = f'{escape(title)} ' if title else ""
    page_date = f', dated {escape(dated)}' if dated else ""
    return f'<p class="operator-citation">Source {label}<a href="{address}">{address}</a>{served}{page_date}, read {read}.</p>'


def _read_date(day: str) -> str:
    return date.fromisoformat(day).strftime("%-d %B %Y")


def _operator_section(token: str, source: dict, copy: dict, read: str) -> str:
    name = escape(token)
    citations = ""
    if source.get("source_url"):
        citations = _source_line(source["source_url"], read, served_at=source["served_at"],
                                 dated=source.get("page_dated"))
    for other in source.get("other_sources", []):
        citations += _source_line(other["url"], _read_date(other["read"]),
                                  dated=other["page_dated"], title=other["title"])
    if source["status"] == "operator_page":
        operator = escape(source["operator_as_named_on_its_page"].split(" (")[0])
        topics = copy["topics"]
        # Sibling pages built from one operator page may leave a statement to the other; lint.py rejects near-duplicates.
        elsewhere = set(copy.get("on_sibling_page", ()))
        paragraphs = "".join(_paragraph(topics[entry["topic"]], "operator-statement")
                             for entry in source["the_page_states"] if entry["topic"] not in elsewhere)
        if copy.get("sibling_note"):
            paragraphs += _paragraph(copy["sibling_note"], "operator-sibling")
        if source.get("the_page_does_not_state"):
            paragraphs += _paragraph(copy["limits"], "operator-limits")
        subject = "its crawler" if operator == name else name
        body = f'<h2>What {operator} says about {subject}</h2>{paragraphs}{citations}'
    elif source["status"] == "operator_page_without_crawler_details":
        body = (f'<h2>What does the CLI documentation tell us about {name}?</h2>'
                f'<p class="where-we-looked">On {read} we read the Qoder CLI overview.</p>'
                '<p class="operator-statement">The documentation describes a command-line AI coding assistant '
                'that reads files, calls tools and runs commands in a terminal. '
                'It says the assistant asks for confirmation before critical operations.</p>'
                '<p class="operator-statement">The overview lists web search and web scraping as built-in tools '
                'for getting current information.</p>'
                + citations
                + '<p class="operator-statement">The overview gives no user-agent string, '
                'robots.txt policy or way to verify a request.</p>')
    elif token in LOOKUP_NOTES:
        looked, saw = LOOKUP_NOTES[token]
        body = (f'<h2>Did we find an operator page for {name}?</h2>'
                + _paragraph(f'On {read}, {looked[0].lower() + looked[1:]}', "where-we-looked")
                + _paragraph(saw, "operator-statement"))
    else:
        saw = re.sub(r" We read no operator statement about [^.]+\.$", "", source["what_we_saw"])
        body = (f'<h2>Did we find an operator page for {name}?</h2>'
                + _paragraph(f'On {read} we read {re.sub("^The ", "the ", source["where_we_looked"])}', "where-we-looked")
                + _paragraph(saw, "operator-statement"))
    return f'<section id="operator">{body}</section>'


def _log_search(name: str) -> str:
    return f"<pre class=\"log-search\">grep -Fi -- '{escape(name)}' access.log</pre>"


def _server_logs(token: str, source: dict, copy: dict) -> str:
    agents = source["user_agent_strings"]
    body = '<h2>What to look for in server logs</h2>'
    if agents:
        day = date.fromisoformat(source["read"]).strftime("%d/%b/%Y")
        example = escape(LOG_EXAMPLE_PREFIX.format(day=day) + '"' + agents[0] + '"')
        body += f'<p>Example access-log line using the first user-agent string on the source page.</p><pre class="log-example">{example}</pre>'
        if agents[1:]:
            items = "".join(f'<li><code>{escape(agent)}</code></li>' for agent in agents[1:])
            body += f'<p>Other user-agent strings on the source page</p><ul class="source-user-agents">{items}</ul>'
    else:
        note = (copy.get("log_note") or copy.get("topics", {}).get("user agent")
                or "We found no operator-published user-agent string.")
        body += _paragraph(note)
    body += "<p>Search for the name in your access log.</p>" + _log_search(source.get("robots_token") or token)
    for item in source.get("related_names_on_the_page", []):
        strings = item.get("user_agent_strings", [])
        if strings:
            items = "".join(f'<li><code>{escape(agent)}</code></li>' for agent in strings)
            body += (_paragraph(f'The page gives these strings for the current fetcher, {item["name"]}.')
                     + f'<ul class="related-user-agents">{items}</ul>' + _log_search(item["name"]))
    if any(entry["topic"] == "verification" for entry in source["the_page_states"]):
        body += _paragraph(copy["verification"])
    return f'<section id="server-logs">{body}</section>'


def _operator_reference(row: dict, source: dict, copy: dict) -> str:
    fields = [("operator", "Operator"), ("function", "Purpose"), ("respect", "Follows robots.txt")]
    if not copy:
        fields = fields[:1]
    rows = []
    for field, label in fields:
        words = " / ".join(dict.fromkeys(f'“{escape(entry[field])}”' for entry in row["reference_entries"]))
        if field == "operator" and not copy:
            words += " No operator page we found confirms this list entry."
        rows.append([label, words])
    note = (f'<p>Wording from the community <a href="{REFERENCE}">ai.robots.txt list</a>, '
            f'read in {REFERENCE_READ}.</p>')
    headers = ["Field", "Community list wording"]
    if copy:
        headers.append("Operator page")
        for cells, value in zip(rows, (source["operator_as_named_on_its_page"], *copy["comparison"])):
            cells.append(escape(value))
    heading = "How the community list compares" if copy else "What the community list says"
    comparison = _paragraph(copy["differences"]) if copy else ""
    return f'<section id="reference"><h2>{heading}</h2>{note}{_table(headers, rows)}{comparison}</section>'


def _survey_rank(row: dict) -> str:
    rank = _ordinal(row["naming_position"])
    return f'It ranked {rank} for mentions by name among the {_n(row["eligible_count"])} entries in the <a href="/ai-crawlers/">crawler index</a>.'


def _outside_naming(overall: dict) -> str:
    """A block can sit in a file our naming count does not include; say so where it does."""
    if not overall["blocked_unnamed"]:
        return ""
    return (f'Our count of files naming it leaves out {_n(overall["blocked_unnamed"])} '
            f'of the {_n(overall["blocked"])} files that record a block.\n')


def _operator_counts(row: dict) -> str:
    overall, top, rest = (row[key] for key in ("overall", "top", "rest"))
    return f'''<section id="survey-counts"><h2>What the October survey found</h2>
<p>Across {_n(overall["readable"])} readable files, {_n(overall["named"])} named it, or {_p(overall["named_pct"])}, and {_n(overall["blocked"])} recorded a whole-site block, or {_p(overall["blocked_pct"])}.
Among the {_n(top["readable"])} readable files from Tranco's top {_n(row["method"]["top_limit"])} sites, {_n(top["named"])} named it, or {_p(top["named_pct"])}, and {_n(top["blocked"])} blocked it, or {_p(top["blocked_pct"])}, compared with {_n(rest["named"])} mentions by name and {_n(rest["blocked"])} blocks among {_n(rest["readable"])} readable files below those ranks, shares of {_p(rest["named_pct"])} and {_p(rest["blocked_pct"])}.
{_outside_naming(overall)}{_survey_rank(row)}</p>{METHOD_LINK}</section>'''


def _operator_rules(token: str, source: dict, copy: dict) -> str:
    robots_token = source.get("robots_token")
    name = escape(robots_token or token)
    framing = copy["rules"] if copy else (
        "These groups show how the survey name can appear in robots.txt. "
        "We found no source that says how a request using the name handles either rule."
    )
    heading = "How to block or allow it" if robots_token else "Example robots.txt groups"
    block = "Block the whole site" if robots_token else "Example whole-site block"
    allow = "Allow access" if robots_token else "Example allow rule"
    choice = blocked = allowed = ""
    if token == "KeenableBot":
        choice = _keenable_choice(_read_date(source["read"]))
        blocked = "<p>Keenable says this stops it indexing your site and removes the site from answers based on that index.</p>"
        allowed = "<p>This lets KeenableBot crawl any path. Permission alone does not guarantee a page will appear in an answer.</p>"
    return f'''<section id="rules"><h2>{heading}</h2>
{_paragraph(framing)}{choice}
<h3>{block}</h3><pre><code>User-agent: {name}
Disallow: /</code></pre>{blocked}
<h3>{allow}</h3><pre><code>User-agent: {name}
Allow: /</code></pre>{allowed}</section>'''


def _operator_related(source: dict, rows: list[dict]) -> str:
    related = source.get("related_names_on_the_page", [])
    if not related:
        return ""
    built = {token_key(row["token"]): row for row in rows if row["publish"] or row["existing_page"]}
    items = []
    for item in related:
        name = escape(item["name"])
        sibling = built.get(token_key(item["name"]))
        if sibling:
            name = f'<a href="{_url(sibling)}">{name}</a>'
        items.append(f'<li><strong>{name}</strong>. {escape(item["says"])}</li>')
    return '<section id="related"><h2>Other names on the source page</h2><ul>' + "".join(items) + '</ul></section>'


def _exa_example(read: str) -> str:
    return f'''<section>
<h2>How to tell a real ExaSearchBot request from a copy of the name</h2>
<p>Exa's crawler page, read on {read}, says every request carries three signature headers.
These log lines show only which fields were recorded.</p>
<p><strong>Made-up example input with signature headers</strong></p>
<pre><code>GET /guide/ | User-Agent: ExaSearchBot | Headers present: Signature, Signature-Input, Signature-Agent</code></pre>
<p>This line tells you the headers were present. To confirm the sender, verify the original
request's HTTP Message Signature with a public key from
<a href="https://crawler.exa.ai/.well-known/http-message-signatures-directory">Exa's key directory</a>.
A valid signature confirms that Exa signed the request. The header names alone cannot do that.</p>
<p><strong>Made-up example input with the name alone</strong></p>
<pre><code>GET /guide/ | User-Agent: ExaSearchBot</code></pre>
<p>Anyone can copy the name. If your log omits request headers, even a signed request could look
like this. Leave the sender unverified until you can check the original request.</p>
<p>To see which crawlers your own robots.txt allows, use the
<a href="/tools/ai-crawler-checker/">AI crawler checker</a>.</p>
</section>'''


def _keenable_choice(read: str) -> str:
    return f'''<h3>Which robots.txt group should I use?</h3>
<p>Choose one of the two groups below. Keenable's crawler page, read on {read},
says the change takes effect when it next fetches robots.txt.</p>
<p>KeenableBot collects public pages for the search index. Keenable-User identifies requests
made on behalf of a person or an agent acting for one. Keenable says Keenable-User does not crawl the web
automatically. The page we read on {read} does not state how Keenable-User treats robots.txt.</p>'''


def _operator_body(row: dict, source: dict, pointer: str = "") -> tuple[str, list[tuple[str, str]]]:
    token = row["token"]
    read = _read_date(source["read"])
    copy = OPERATOR_COPY.get(token, {})
    overall = row["overall"]
    by_name = overall["named_blocked"]  # files that both name it and block every path
    opening = copy["lede"] if copy else f'We found no operator page for {token} on {read}.'
    lede = (f'{opening} Of the {_n(overall["readable"])} readable robots.txt files in our '
            f'{row["method"]["month"]} survey, {_n(overall["named"])} named it and {_n(by_name)} blocked it by name.')
    lead = _paragraph(lede, "lede") + pointer + _operator_section(token, source, copy, read)
    reference = _operator_reference(row, source, copy)
    rules = _operator_rules(token, source, copy)
    if source["status"] == "no_operator_page_found":
        body = (lead + reference + _measurement(row) + _change(row) + rules
                + f'<p>{_survey_rank(row)}</p>' + METHOD_LINK)
        return body, _faq(row)
    logs = _server_logs(token, source, copy)
    if token == "ExaSearchBot":
        logs += _exa_example(read)
    body = lead + logs + reference + _operator_counts(row) + rules
    return body, copy["faq"] if copy else CLI_FAQ


def _next_step(src: str) -> str:
    block = with_next_step("", src)
    block = block.replace("&ndash;", "-").replace("&mdash;", ", ")
    block = block.replace("\u2013", "-").replace("\u2014", ", ")
    return '<footer aria-label="Next step">' + block + '</footer>'


def _title(token: str) -> str:
    """First requested form that fits lint's decoded 60-character title limit.

    render() writes this title as supplied, without a brand suffix.
    """
    for title in (f'{token}: who runs it and how many sites block it',
                  f'{token}: who runs it and who blocks it',
                  f'{token} crawler: operator and block rate',
                  f'{token}: AI crawler facts'):
        if len(title) <= 60:
            return title
    raise ValueError(f"Crawler token cannot fit a title: {token}")


#: A reader who lands on a crawler page from a "traffic" search wants the visitors an assistant sends them, not the crawler
#: (Search Console, 28 days to 21 Nov 2026: "perplexity ai traffic" and "perplexity ai website traffic" both land on
#: Perplexity-User). One line right after the lede sends them to the page that answers it. Internal link, no nofollow.
TRAFFIC_POINTERS = {
    "Perplexity-User": ('<p>Looking for the visitors Perplexity sends you? Perplexity-User fetches are not visits. '
                        'To see referral traffic from perplexity.ai, read '
                        '<a href="/how-to/see-ai-assistant-traffic-in-analytics/">how to see ChatGPT and Perplexity '
                        'traffic in Google Analytics</a>.</p>'),
}


def _exact_name_counts(rows: list[dict], confirmation: dict[str, str]) -> str:
    """Keep one survey row per token, with operator evidence next to the counts."""
    cells = []
    for row in rows:
        counts = row["overall"]
        cells.append([f'<code>{escape(row["token"])}</code>', confirmation[row["slug"]],
                      _n(counts["named"]), _n(counts["named_blocked"]), _n(counts["blocked"])])
    table = _table(["Name in the survey", "Operator source", "Files naming it",
                    "Blocks in files naming it", "All recorded blocks"], cells)
    return (table + f'<p>The October survey could read {_n(rows[0]["overall"]["readable"])} '
            'robots.txt files. In the last column we count blocks whether or not the file named '
            'the crawler exactly. This total includes the blocks in the preceding column.</p>')


def _rank_split(rows: list[dict]) -> str:
    """Keep the smaller rank samples available alongside the overall counts."""
    method = rows[0]["method"]
    groups = [("overall", "All ranks"), ("top", f'Top {_n(method["top_limit"])}'),
              ("rest", "Remaining ranks")]
    cells = []
    for row in rows:
        for key, label in groups:
            counts = row[key]
            cells.append([escape(row["token"]), label, _n(counts["readable"]),
                          f'{_n(counts["named"])} ({_p(counts["named_pct"])})',
                          f'{_n(counts["blocked"])} ({_p(counts["blocked_pct"])})'])
    return ('<h3>How do the counts change by site rank?</h3>'
            '<p>Compare percentages within each Tranco group. Each percentage uses the '
            'readable files in that row. Blocks use the broader total explained above.</p>'
            + _table(["Name", "Ranks", "Readable files", "Named", "All blocks"], cells))


def _name_section(row: dict, rows: list[dict]) -> str:
    if row["slug"] not in {"google-notebooklm", "yandexadditionalbot"}:
        return ""
    by_slug = {item["slug"]: item for item in rows}
    main = row["overall"]
    if row["slug"] == "google-notebooklm":
        confirmation = {"google-notebooklm": "Google lists it as a former name",
                        "notebooklm": "The Google page gives no bare name"}
        bare = by_slug["notebooklm"]["overall"]
        note = f"""
<h3>Does a rule for NotebookLM cover the current fetcher?</h3>
<p>Google names <code>Google-GeminiNotebook</code> as the current fetcher.
Its page gives no bare <code>NotebookLM</code> token for robots.txt.
To check an old rule, copy the entire value after <code>User-agent:</code>.
A search for the letters “NotebookLM” will also find <code>Google-NotebookLM</code>.
That can make a search through your file look like evidence for both spellings.</p>
<p>In October, {bare["named"]} files named NotebookLM on its own.
Of those, {bare["named_blocked"]} blocked it by name and {bare["named_unblocked"]}
had no whole-site block. This count required a matching named group.
A rule for all crawlers alone could not put a file in that row.</p>
<p>For Google-NotebookLM we also tested access to the root against the general
rule when no specific name matched. That broader test recorded {main["blocked"]}
blocks, including {main["blocked_unnamed"]} in files without the exact name.
Use {main["named_blocked"]} when you want the overlap between naming and blocking.</p>
<p>Keep the date of a request with its full user agent. Compare it with the
mobile and desktop strings above. A rule you find in October cannot show that
Google was still sending the former name after August, or that a person trying
to add a source would have been refused.</p>"""
    else:
        confirmation = {"yandexadditionalbot": "No confirmation in our saved sources",
                        "yandexadditional": "No confirmation in our saved sources"}
        short = by_slug["yandexadditional"]["overall"]
        note = f"""
<h3>Why are there more blocks than mentions?</h3>
<p>For <code>YandexAdditional</code>, {short["named"]} files named the crawler.
Of those, {short["named_blocked"]} blocked access to the root and
{short["named_unblocked"]} did not. The other {short["blocked_unnamed"]} blocks
came from files that named <code>Yandex</code> without listing
<code>YandexAdditional</code>. That brings the total to {short["blocked"]},
or {_p(short["blocked_pct"])} of the readable files.</p>
<p>The October parser looked for the longest group name contained in the
crawler name, ignoring case. For instance, <code>Yandex</code> occurs
in both spellings. The survey required a matching name for these rows,
so a <code>User-agent: *</code> rule alone could not add a block.
A file can count in both rows. Adding the totals would count some sites twice.</p>
<p>To check a rule on your site, look at the whole token in the request log,
including the final “Bot” if present. Search the robots file for that exact
spelling first, then inspect any shorter groups that could explain the survey
result. Compare the restrictions on the particular path the visitor requested
with the restriction on the root.</p>
<p>The community reference attributes both entries to Yandex. We have no operator
confirmation for either spelling. Keep the observed request, the list entry
and the parser result separate when deciding whether to change a rule.</p>"""
    compared = [by_slug[slug] for slug in confirmation]
    return ('<h2 id="names">Which exact names appear in robots.txt?</h2>'
            + _exact_name_counts(compared, confirmation)
            + note + _rank_split(compared[1:]))


def _ai2_section(rows: list[dict]) -> str:
    confirmation = {"ai2bot": "AI2 prints this name in its request string",
                    "ai2bot-deepresearcheval": "AI2 notice gives no match",
                    "ai2bot-dolma": "AI2 notice gives no match"}
    by_slug = {row["slug"]: row for row in rows}
    compared = [by_slug[slug] for slug in confirmation]
    source = F.ai_crawler_operator_sources()["Ai2Bot-Dolma"]
    dolma = by_slug["ai2bot-dolma"]["overall"]
    deep = by_slug["ai2bot-deepresearcheval"]["overall"]
    return ('<section id="ai2"><h2>AI2 crawler names</h2>'
            '<p>The <a href="https://allenai.org/crawler">AI2 crawling notice</a>, read on '
            + _read_date(source["read"]) + ', describes one crawler named AI2 Bot and gives '
            'a request string containing <code>AI2Bot</code>. The other names appear in '
            'robots.txt and in the community list. The notice gives no matching request '
            'string or robots.txt policy for those names.</p>'
            + _exact_name_counts(compared, confirmation)
            + f"""
<h3>Why does Ai2Bot-Dolma have two block counts?</h3>
<p>Use <strong>{dolma["named_blocked"]} blocks by name</strong> to answer how many
files both named Ai2Bot-Dolma and blocked it. Of the {dolma["named"]} files that
named it, {dolma["named_unblocked"]} had no whole-site ban. Use
<strong>{dolma["blocked"]} total blocks</strong> to include another
{dolma["blocked_unnamed"]} files where the survey recorded a block without
the exact spelling.</p>
<p>Here is how a shorter rule enters the count. The October parser looked
for the longest group name contained in the crawler name. A group for
<code>AI2Bot</code> could therefore match <code>Ai2Bot-Dolma</code> too.
The survey required a matching named group for all three AI2 entries.
Although the index includes rules for all crawlers in some other totals,
a blanket <code>User-agent: *</code> rule on its own could not explain
the difference here.</p>
<p>For AI2Bot-DeepResearchEval, {deep["named_blocked"]} of the {deep["named"]}
files naming it recorded a block. Another {deep["blocked_unnamed"]} files
blocked it without that exact name, bringing the total to {deep["blocked"]}.
Compare rows separately. A file can contribute to more than one row.</p>
<p>When reading a server log, save the complete request string. Finding
AI2Bot inside a longer name explains a possible rule match. It gives you
no confirmation that AI2 sent that request or that the longer name belongs
to a separate crawler.</p>"""
            + _rank_split(compared) + '</section>')


def _comparison(row, related):
    target = (related or {}).get(_url(row))
    if not target:
        return ""
    anchor = "#ai2" if target == "/ai-crawlers/" else "#names"
    return f' <a href="{escape(target + anchor)}">Compare names</a>'


def _page(row: dict, rows: list[dict], related=None) -> Path:
    token, month = escape(row["token"]), row["method"]["month"]
    pointer = TRAFFIC_POINTERS.get(row["token"], "")
    source = F.ai_crawler_operator_sources().get(row["token"])
    closer = _next_step("ai-crawlers-" + row["slug"])
    if source:
        body, faq = _operator_body(row, source, pointer)
        closer = _operator_related(source, rows) + closer
    else:
        body = (f'<p class="lede">{_opening(row)}</p>' + pointer + _reference(row) + _measurement(row)
                + _change(row) + _rules(row) + _context(row, rows))
        faq = _faq(row)
    names = _name_section(row, rows)
    comparison = _comparison(row, related)
    if comparison:
        body += f"<p>{comparison}</p>"
    modified = "2026-12-09" if names else ("2026-12-03" if source else ("2026-11-21" if pointer else None))
    if token in {"ExaSearchBot", "KeenableBot"}:
        modified = "2026-12-16"
    return render(cat="ai-crawlers", slug=row["slug"],
                  title=escape(_title(row["token"])),
                  h1=token, desc=f'{row["token"]} in the {month} robots.txt survey. Operator, purpose, named and blocked counts, and rules to allow or block it.',
                  crumb=f'<a href="/ai-crawlers/">AI crawlers</a> / {token}',
                  body=body + names, faq=faq,
                  published="2026-11-11", modified=modified,
                  closer=closer)


SORT_SCRIPT = '''<script>
document.querySelectorAll('[data-crawler-sort]').forEach(function (button) {
  button.addEventListener('click', function () {
    const table = button.closest('table');
    const column = Number(button.dataset.crawlerSort);
    const ascending = button.getAttribute('aria-pressed') !== 'true';
    const rows = Array.from(table.tBodies[0].rows);
    rows.sort(function (a, b) {
      const left = (a.cells[column].querySelector('.crawler-operator') || a.cells[column]).textContent.trim();
      const right = (b.cells[column].querySelector('.crawler-operator') || b.cells[column]).textContent.trim();
      return (column >= 3 ? Number(left.replaceAll(',', '')) - Number(right.replaceAll(',', '')) : left.localeCompare(right)) * (ascending ? 1 : -1);
    });
    table.querySelectorAll('th').forEach(function (header) { header.removeAttribute('aria-sort'); });
    table.querySelectorAll('[data-crawler-sort]').forEach(function (control) {
      control.setAttribute('aria-pressed', 'false');
    });
    button.closest('th').setAttribute('aria-sort', ascending ? 'ascending' : 'descending');
    button.setAttribute('aria-pressed', String(ascending));
    rows.forEach(function (row) { table.tBodies[0].appendChild(row); });
  });
});
</script>'''


INDEX_STYLE = '''<style>
.crawler-index .crawler-counts { display: none; }
@media (max-width: 639px) {
  .crawler-index .wrap-tbl { overflow: visible; }
  .crawler-index table, .crawler-index tbody, .crawler-index tr { display: block; width: 100%; min-width: 0; }
  .crawler-index thead, .crawler-index table.cmp td:nth-child(n+3) { display: none; }
  .crawler-index tr { padding: .6rem 0; border-bottom: 1px solid var(--border); }
  .crawler-index table.cmp td { display: block; padding: 0; border: 0; }
  .crawler-index td:first-child { overflow-wrap: anywhere; }
  .crawler-index table.cmp td:nth-child(2) { display: flex; gap: .25em; font-size: .75rem; white-space: nowrap; }
  .crawler-index .crawler-operator { overflow: hidden; text-overflow: ellipsis; }
  .crawler-index .crawler-counts { display: inline; flex-shrink: 0; }
}
</style>'''


def _index(rows: list[dict], method: dict, related=None) -> Path:
    eligible = [r for r in rows if r["overall"]["named"] >= method["minimum_named"]]
    headers = [f'<button type="button" data-crawler-sort="{i}" aria-pressed="false">{label}</button>'
               for i, label in enumerate(["Token", "Operator", "Purpose", "Named by", "Blocked by"])]
    table = _table(headers, [[f'<a href="{_url(r)}">{escape(r["token"])}</a>{_comparison(r, related)}',
                             f'<span class="crawler-operator" title="{escape(r["operator"])}">{escape(r["operator"])}</span>'
                             f'<span class="crawler-counts">· named by {_n(r["overall"]["named"])} ({_p(r["overall"]["named_pct"])}) '
                             f'· blocked by {_n(r["overall"]["blocked"])} ({_p(r["overall"]["blocked_pct"])})</span>',
                             escape(r["function"]), _n(r["overall"]["named"]), _n(r["overall"]["blocked"])] for r in eligible])
    body = f'''{INDEX_STYLE}<p class="lede">AI crawler rules in the {method["month"]} survey of Tranco’s top {_n(method["population"])} sites,
with counts from {_n(method["readable"])} readable robots.txt files.</p>
<p>Select a column heading to sort. Each row merges case and version spellings and needs at least {_n(method["minimum_named"])}
files naming it. Existing crawler articles are linked at their current addresses. Purpose and operator are quoted from
the saved community <a href="{REFERENCE}">ai.robots.txt reference</a>.</p><div class="crawler-index">{table}</div>
<p>Named by counts files naming the crawler in a User-agent line. Blocked by counts instructions to stay out of the whole site.
Some totals include rules for every crawler, while others count named rules alone. Each linked page explains which count it uses,
how many files we could read, and how the leading sites compare.
<a href="/learn/ai-crawler-directives/">Read the survey method</a>.</p>{_ai2_section(rows)}{SORT_SCRIPT}'''
    return render(cat="ai-crawlers", slug="", title=f'AI crawler index, {method["month"]}',
                  desc='Compare AI crawler operators, purposes and measured robots.txt naming and blocking counts from the October survey.',
                  h1="AI crawler index", crumb="AI crawlers", body=body,
                  published="2026-11-11", modified="2026-12-09", closer=_next_step("ai-crawlers-index"))


def build_all(*, related=None) -> list[Path]:
    write_data()
    data = F.ai_crawler_pages()
    pages = [_page(row, data["rows"], related) for row in data["rows"]
             if row["publish"]]
    return [_index(data["rows"], data["method"], related), *pages]


if __name__ == "__main__":
    for path in build_all():
        print(path)
