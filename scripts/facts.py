#!/usr/bin/env python3
"""Measured facts, in one place, for every page that quotes one.

`/index/` published 30% over a 26% dataset, and `/how-to/fix-ai-crawler-access/`
kept saying "roughly three quarters" for a week after that claim was corrected
on two other pages and disproven at scale on a third. Both survived because the
figure was typed into a sentence, and a sentence cannot go stale loudly.

So a page never reads a dataset directly and never types a measurement. It asks
here, and `verify_numbers.py` fails the build on any number in article prose
that is neither derived nor on an explicit allowlist.
"""
from __future__ import annotations

import json
import re
from functools import lru_cache
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

CITATION = ("OAI-SearchBot", "PerplexityBot", "Claude-SearchBot")
TRAINING = ("GPTBot", "ClaudeBot", "Applebot-Extended", "Bytespider",
            "meta-externalagent", "CCBot")


@lru_cache(maxsize=None)
def directives() -> dict:
    """The Tranco top-10,000 robots.txt survey."""
    return json.loads(
        (ROOT / "site" / "data" / "ai-directives-2026-08.json").read_text())


@lru_cache(maxsize=None)
def index() -> dict:
    """The 110-site Docket Index."""
    return json.loads((ROOT / "data" / "index-2026-08.json").read_text())


@lru_cache(maxsize=None)
def entity() -> dict:
    """The homepage JSON-LD survey."""
    return json.loads(
        (ROOT / "site" / "data" / "entity-2026-08.json").read_text())


# -- the Index, recomputed from records rather than its stored summary ------

@lru_cache(maxsize=None)
def index_live() -> list:
    return [r for r in index()["records"]
            if r.get("reachable") and r.get("has_robots")]


def _blocked(record, group) -> bool:
    return any(record["ai_access"].get(bot) is False for bot in group)


def index_n() -> int:
    return len(index_live())


def index_attempted() -> int:
    return index()["summary"]["attempted"]


def index_measured() -> str:
    """The date the Index was collected, without the time of day.

    A robots.txt reading is true of a morning. Pages that quote one had been
    dating it by hand from the dataset's ISO timestamp, which is a date typed
    into prose — the exact shape this file exists to prevent.
    """
    return index()["collected"][:10]


def index_citation_pct() -> int:
    live = index_live()
    return round(100 * sum(1 for r in live if _blocked(r, CITATION)) / len(live))


def index_any_ai() -> int:
    return sum(1 for r in index_live()
               if _blocked(r, CITATION) or _blocked(r, TRAINING))


def index_conflated_pct() -> int:
    """Share of Index sites blocking any AI crawler that hit a citation one.

    Kept because it is true of that sample, and always published next to
    `directives_training_only_pct()`, which says the opposite at scale.
    """
    live = index_live()
    hit = sum(1 for r in live if _blocked(r, CITATION))
    return round(100 * hit / index_any_ai()) if index_any_ai() else 0


# -- the Index, sliced by the category it already records --------------------
#
# An audience page argues about one kind of business, and every record in the
# Index already carries the category it was sampled under. A per-audience
# figure is therefore a filter over a dataset that is already published, not a
# new measurement — and doing the filtering here rather than in prose is what
# stops "one of twenty" surviving a rebuild that makes it two.
#
# Same live-only rule as the whole-Index figures: a host whose robots.txt could
# not be read cannot be counted as permitting anything.

def index_category(category: str) -> list:
    return [r for r in index_live() if r.get("category") == category]


def category_n(category: str) -> int:
    return len(index_category(category))


def category_hosts(category: str) -> list:
    return [r["host"] for r in index_category(category)]


def category_blocked(category: str, bot: str) -> int:
    """Hosts in `category` that disallow one named crawler from '/'."""
    return sum(1 for r in index_category(category)
               if r["ai_access"].get(bot) is False)


def category_citation_hosts(category: str) -> list:
    """Hosts blocking a crawler that feeds answers rather than training."""
    return sorted(r["host"] for r in index_category(category)
                  if _blocked(r, CITATION))


def category_mentions_ai(category: str) -> int:
    return sum(1 for r in index_category(category)
               if r.get("mentions_any_ai_bot"))


def category_sitemap(category: str) -> int:
    return sum(1 for r in index_category(category)
               if r.get("has_sitemap_directive"))


def category_content_signal_hosts(category: str) -> list:
    return sorted(r["host"] for r in index_category(category)
                  if r.get("content_signal"))


# -- the directives survey ---------------------------------------------------

def _d() -> dict:
    return directives()["summary"]


# ⚠️ A Sitemap: line is a NON-GROUP record — RFC 9309 §2.2.4 keeps it outside
# the User-agent group mechanism, so a robots.txt cannot offer a sitemap to one
# crawler and withhold it from another. These accessors describe what the FILE
# expresses. None of them says a blocked crawler fetched anything.

# -- www / apex canonicalisation, measured 2026-09-15 -------------------------
#
# ⚠️ A SMALL, STATED SAMPLE. 300 hosts drawn from the Tranco top 10,000 with a
# recorded seed, two requests each. Every share must be published WITH its
# denominator and the sample size — it is not the survey, and it cannot carry a
# sentence that sounds like one.

def _w() -> dict:
    import json as _j
    from pathlib import Path as _P
    return _j.loads((_P(__file__).resolve().parent.parent
                     / "data" / "www-canonical-2026-09.json").read_text())


def www_sample() -> int:
    return _w()["sample"]


def www_reachable() -> int:
    return _w()["reachable"]


def www_both_serve() -> int:
    """Hosts whose other spelling answered 2xx and did NOT land back on the
    canonical host.

    ⚠️ NOT "without redirecting", which is what this docstring said until a
    writer checked it against the engine. `crawler.py` scores
    `www_canonicalized = landed == host.lower()`, and it carries a comment
    recording that "without redirecting" was hardcoded there once and was
    FALSE: a university's apex 302s to a THIRD hostname — `web.` rather than
    `www.` — serving byte-identical content. The duplicate is real and a reader
    who curls the apex sees a 302 and stops believing the finding. Measured
    2026-08-13, fixed in the engine, and reintroduced here a month later by me
    in this docstring. The bucket therefore CONTAINS hosts that redirected —
    just not back to the canonical host.
    """
    return _w()["both_serve"]


def www_redirects() -> int:
    return _w()["redirects_to_canonical"]


def www_other_answered() -> int:
    return _w()["other_answered_2xx"]


def www_erroneous_first_run_pct() -> float:
    """What the FIRST, BROKEN run reported — kept so a page can cite the error
    without typing it. Not a measurement of anything real; see the dataset's
    erroneous_first_run_note and why_the_origin_step_matters."""
    return _w()["erroneous_first_run_pct_both_of_sample"]


def www_pct_of_sample() -> float:
    return _w()["pct_both_of_sample"]


def www_pct_of_reachable() -> float:
    return _w()["pct_both_of_reachable"]


def www_pct_of_answered() -> float:
    return _w()["pct_both_of_answered"]


def www_unreachable() -> int:
    return _w()["origin_unreachable"]


def www_pct_unreachable() -> float:
    return _w()["pct_unreachable"]


def www_other_non_2xx() -> int:
    """The other spelling answered, but not with the site — NOT a defect."""
    return _w()["other_non_2xx"]


def www_other_absent() -> int:
    return _w()["other_does_not_resolve"]


# -- internal UTM links, measured 2026-09-15 ---------------------------------
#
# ⚠️ A SMALL, STATED SAMPLE, AND ONE FIGURE IN IT IS A CEILING. `pages_affected`
# is bounded by the 25-page crawl limit: a host showing 25 means every page we
# looked at carried such a link, NOT that the site has 25 pages. Those hosts are
# a lower bound and the share of their site affected is unmeasured. Any page
# using these must say so.

def _u() -> dict:
    import json as _j
    from pathlib import Path as _P
    return _j.loads((_P(__file__).resolve().parent.parent
                     / "data" / "utm-internal-2026-09.json").read_text())


def utm_sample() -> int:
    return _u()["sample"]


def utm_crawled_ok() -> int:
    return _u()["crawled_ok"]


def utm_hosts() -> int:
    """Hosts emitting at least one internal link carrying UTM parameters."""
    return _u()["hosts_with_internal_utm"]


def utm_pct_hosts() -> float:
    return _u()["pct_hosts"]


def utm_links_total() -> int:
    return _u()["links_total"]


def utm_links_median() -> float:
    return _u()["links_median"]


def utm_links_max() -> int:
    return _u()["links_max"]


def utm_pages_affected() -> list:
    """Per affected host, pages carrying such a link. ⚠️ CEILING-BOUNDED."""
    return _u()["pages_affected_sorted"]


def utm_hosts_at_cap() -> int:
    """Affected hosts where EVERY crawled page carried one — a lower bound."""
    return _u()["hosts_at_page_cap"]


def utm_hosts_isolated() -> int:
    """Affected hosts where four pages or fewer carried one."""
    return _u()["hosts_isolated_4_or_fewer"]


def utm_page_cap() -> int:
    return _u()["pages_per_site"]


def blocks_googlebot() -> int:
    """Readable robots.txt files that disallow Googlebot itself.

    ⚠️ This is a count of what files EXPRESS. It is not a count of mistakes:
    nothing in the data says whether a given site meant it, and a page built on
    this number must not imply one way or the other.
    """
    return _d()["blocks_googlebot"]


def blocks_googleother() -> int:
    return _d()["blocks_googleother"]


def blocks_both_google() -> int:
    """Files denying BOTH Googlebot and GoogleOther."""
    return _d()["blocks_both_google"]


def blocks_googleother_only() -> int:
    return _d()["blocks_googleother_only"]


def blocks_googlebot_only() -> int:
    return _d()["blocks_googlebot_only"]


def pop_unreachable() -> int:
    return _d()["pop_unreachable"]


def pop_no_robots() -> int:
    return _d()["pop_no_robots"]


def pop_oversize() -> int:
    """Hosts whose robots.txt was too large for the collector to parse.

    ⚠️ Dropped BEFORE the readable set, on a threshold that is not in this repo.
    Any claim about robots.txt file sizes has to disclose this bucket.
    """
    return _d()["pop_oversize"]


def directives_sitemap_sites() -> int:
    """Readable robots.txt files carrying a Sitemap: line."""
    return _d()["sites_with_sitemap"]


def directives_sitemap_pct() -> float:
    return _d()["pct_sitemap"]


def blocks_any_with_sitemap() -> int:
    """Sites blocking at least one of the nine AI crawlers that still publish
    a Sitemap: line. The nine are the same set /index/ai-directives/ uses."""
    return _d()["blocks_any_with_sitemap"]


def pct_blocks_any_with_sitemap() -> float:
    return _d()["pct_blocks_any_with_sitemap"]


def blocks_citation_with_sitemap() -> int:
    return _d()["blocks_citation_with_sitemap"]


def pct_blocks_citation_with_sitemap() -> float:
    return _d()["pct_blocks_citation_with_sitemap"]


def directives_hosts() -> int:
    return _d()["parseable_robots"]


def directives_ai_sites() -> int:
    return _d()["sites_with_ai_directive"]


def directives_dead_sites() -> int:
    return _d()["sites_with_dead_directive"]


def directives_dead_pct() -> float:
    return _d()["pct_dead_of_ai"]


def directives_blocks_any() -> int:
    return _d()["blocks_any"]


def directives_training_only() -> int:
    return _d()["training_only"]


def directives_training_only_pct() -> float:
    return _d()["pct_training_only"]


def directives_edge_denied() -> int:
    return _d()["edge_denied"]


def oai_search_blocked() -> int:
    return _d()["oai_search_blocked"]


def oai_search_and_gptbot() -> int:
    return _d()["oai_search_and_gptbot"]


def oai_search_only() -> int:
    return oai_search_blocked() - oai_search_and_gptbot()


def oai_overlap_pct() -> float:
    return round(100 * oai_search_and_gptbot() / oai_search_blocked(), 1)


def claude_search_blocked() -> int:
    return _d()["claude_search_blocked"]


def claude_search_and_claudebot() -> int:
    return _d()["claude_search_and_claudebot"]


def claude_search_only() -> int:
    return claude_search_blocked() - claude_search_and_claudebot()


def benign_truncations() -> int:
    """Sites an earlier draft of the dead-directive rule would have accused.

    Their tokens truncate to a name a vendor documents, so the rule works.
    """
    return _d()["benign_truncations"]


def token_sites(token: str) -> int:
    return sum(1 for h in directives()["hosts"] if token in h["ai"])


# -- the entity survey -------------------------------------------------------

def entity_n() -> int:
    return entity()["summary"]["reachable"]


def entity_org() -> int:
    return entity()["summary"]["org_schema"]


def entity_same_as() -> int:
    return entity()["summary"]["same_as"]


# -- our own link graph, measured rather than remembered ---------------------
#
# /learn/internal-link-equity/ quoted "18 pages, 242 links" and a download page
# holding 1.25% against a 5.56% average for as long as those numbers were true,
# and then for a while after they were not. The fix it describes worked — the
# download page is in the navigation now — so the article was describing a
# problem the site no longer had, using figures nobody could see were stale.


@lru_cache(maxsize=None)
def equity() -> dict:
    return json.loads((ROOT / "data" / "link-equity.json").read_text())


def equity_pages() -> int:
    return equity()["pages"]


def equity_edges() -> int:
    return equity()["edges"]


def equity_average_pct() -> float:
    return equity()["average_share_pct"]


def equity_below_half() -> int:
    return equity()["below_half"]


def equity_node(path: str) -> dict:
    for node in equity()["nodes"]:
        if node["path"] == path:
            return node
    raise KeyError(path)


def equity_weakest(limit: int = 3) -> list:
    # /thank-you/ is the post-purchase page and is never linked on purpose: it stays in the measurement, but it is
    # not an example of a link that is missing.
    return sorted((n for n in equity()["nodes"] if n["path"] != "/thank-you/"), key=lambda n: n["index"])[:limit]


# -- AI-substitution portfolios, exported from real audits -------------------
#
# /learn/ai-substitution/ typed these: 33 pages, 32 with a transaction, 19 of
# ours, 5.3%. They are measurements of two live sites and they move when those
# sites do — the deli redesigns, we publish. Typed, they would have gone stale
# the way the link-equity graph did, silently and for weeks.


@lru_cache(maxsize=None)
def exposure(slug: str) -> dict:
    return json.loads(
        (ROOT / "data" / f"exposure-{slug}.json").read_text())


def exposure_assessed(slug: str) -> int:
    return exposure(slug)["pages_assessed"]


def exposure_substitutable_pct(slug: str) -> str:
    """Formatted, because "0.0%" reads like a rounding artifact and "0%" reads
    like a finding — and the finding is what it is."""
    pct = exposure(slug)["substitutable_pct"]
    return f"{pct:.0f}" if pct == int(pct) else f"{pct:.1f}"


def exposure_band(slug: str, band: str) -> int:
    return exposure(slug)["bands"].get(band, 0)


def exposure_defence(slug: str, fragment: str) -> int:
    """How many pages carry the defense whose description contains `fragment`.

    Matched on a fragment rather than the full sentence so rewording the
    defense text in the app does not silently zero a number on the site.
    """
    for description, count in exposure(slug)["defence_counts"].items():
        if fragment in description:
            return count
    return 0


def exposure_worst(slug: str) -> dict:
    return exposure(slug)["pages"][0]


def exposure_measured(slug: str) -> str:
    return exposure(slug)["measured"]


# -- how close the web sits to Googlebot's 2MB cutoff ------------------------


@lru_cache(maxsize=None)
def page_size() -> dict:
    return json.loads(
        (ROOT / "data" / "page-size-2026-08.json").read_text())


def size_fetched() -> int:
    return page_size()["fetched"]


def size_attempted() -> int:
    return page_size()["attempted"]


def size_over_cap() -> int:
    return page_size()["over_cap"]


def size_losing_markup() -> int:
    return page_size()["losing_markup"]


def size_median_kb() -> int:
    return round(page_size()["median_bytes"] / 1024)


def size_p90_kb() -> int:
    return round(page_size()["p90_bytes"] / 1024)


def size_cap_mb() -> int:
    return page_size()["cap_bytes"] // 1024 // 1024


def size_largest() -> dict:
    biggest = page_size()["results"][0]
    return {"host": biggest["host"],
            "mb": round(biggest["bytes"] / 1024 / 1024, 1),
            "times_cap": round(biggest["bytes"] / page_size()["cap_bytes"], 1),
            "critical_kb": round(biggest["last_critical"] / 1024)}


def size_over_list(limit: int = 5) -> list:
    cap = page_size()["cap_bytes"]
    return [{"host": r["host"], "mb": round(r["bytes"] / 1024 / 1024, 1),
             "critical_kb": round(r["last_critical"] / 1024)}
            for r in page_size()["results"] if r["bytes"] > cap][:limit]


# -- can a published contact address receive anything? -----------------------
#
# Written after docketseo.app spent weeks advertising an address on a domain
# with no MX record. The survey exists because the obvious follow-up question —
# is that unusual? — had no published answer, and guessing was not available.


@lru_cache(maxsize=None)
def mail() -> dict:
    return json.loads((ROOT / "data" / "mail-2026-08.json").read_text())


def mail_attempted() -> int:
    return mail()["attempted"]


def mail_answered() -> int:
    return mail()["answered"]


def mail_publishing() -> int:
    return mail()["publishing_mailto"]


def mail_publishing_pct() -> float:
    return round(100 * mail_publishing() / mail_answered(), 1)


def mail_accepts() -> int:
    return mail()["accepts_mail"]


def mail_dead() -> int:
    return mail()["dead_conclusive"]


def mail_undetermined() -> int:
    return mail()["undetermined"]


def mail_upper_bound_pct() -> float:
    """95% upper bound on the dead rate, from a zero count.

    The rule of three: with no events in n trials the 95% confidence interval
    runs from 0 to about 3/n. Quoted instead of "0%" because zero out of 80 is
    not evidence that the true rate is zero, and saying so is the difference
    between a measurement and a claim.
    """
    return round(300.0 / mail_publishing(), 1)


def mail_measured() -> str:
    return mail()["measured"]


# -- the small-business half of the same question ----------------------------
#
# /learn/dead-contact-address/ said in print that the population most exposed
# to a dead contact address is the one a popularity-ranked list cannot reach.
# This is that population, sampled from OpenStreetMap rather than from a
# traffic ranking. See scripts/collect_mail_small.py for the frame.


@lru_cache(maxsize=None)
def mail_small() -> dict:
    return json.loads(
        (ROOT / "data" / "mail-small-2026-08.json").read_text())


def small_frame() -> int:
    return mail_small()["frame_size"]


def small_answered() -> int:
    return mail_small()["answered"]


def small_publishing() -> int:
    return mail_small()["publishing_mailto"]


def small_publishing_pct() -> float:
    return round(100 * small_publishing() / small_answered(), 1)


def small_dead() -> int:
    return mail_small()["dead_conclusive"]


def small_dead_pct() -> float:
    return round(100 * small_dead() / small_publishing(), 1)


def small_undetermined() -> int:
    return mail_small()["undetermined"]


def small_publishing_ratio() -> float:
    """How many times more often a small site publishes an address at all."""
    return round(small_publishing_pct() / mail_publishing_pct(), 1)


def small_dead_interval() -> str:
    """Wilson 95% interval for the dead rate, as a formatted range.

    A bare 1.7% invites the reader to treat seven observations as a precise
    rate. Wilson rather than the normal approximation because the count is
    small and the proportion is near zero, where the normal interval runs
    below zero and stops meaning anything.
    """
    import math

    n, k, z = small_publishing(), small_dead(), 1.96
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return f"{100 * (centre - half):.1f}% to {100 * (centre + half):.1f}%"


def small_single_location() -> dict:
    return mail_small()["single_location"]


def small_cities() -> int:
    return len(mail_small()["cities"])


# -- exchangers that do not exist --------------------------------------------
#
# The nastier sibling of the address survey, over the same OpenStreetMap frame:
# of the domains that publish an MX record at all, how many name a host that
# does not resolve? That case passes every "does this domain have an MX record"
# test ever written.


@lru_cache(maxsize=None)
def mx() -> dict:
    return json.loads((ROOT / "data" / "mx-2026-08.json").read_text())


def mx_publishing() -> int:
    return mx()["publishing_mx"]


def mx_dead() -> int:
    return mx()["all_exchangers_dead"]


def mx_dead_pct() -> float:
    return round(100 * mx_dead() / mx_publishing(), 1)


def mx_partial() -> int:
    return mx()["partial_failure"]


def mx_shapes() -> dict:
    return mx()["dead_shapes"]


def mx_shape_rows() -> list:
    """(count, shape) worst first, for a table."""
    return [(n, shape) for shape, n in mx_shapes().items()]


def mx_top_two() -> int:
    """How many of the dead fall into the two commonest provider shapes.

    Derived rather than typed: if the distribution changes, so does the claim
    in the article that two providers account for most of them.
    """
    counts = sorted(mx_shapes().values(), reverse=True)
    return sum(counts[:2])


def mx_measured() -> str:
    return mx()["measured"]


# -- what Docket will actually crawl ------------------------------------------
#
# The site never stated a page limit, and silence reads as a small number.
# Generated from the app (seo_engine.crawler.CrawlConfig and the clamp in
# ui/src/app.js) rather than typed here, so the published ceiling cannot drift
# from the shipped one — exporting it immediately exposed the UI defaulting to
# 150 while the CLI defaulted to 200.


@lru_cache(maxsize=None)
def limits() -> dict:
    return json.loads((ROOT / "data" / "limits.json").read_text())


def crawl_uncapped() -> bool:
    """True when the page count is not what stops a crawl.

    The old `crawl_ceiling()` returned 20,000 and is deliberately gone rather
    than returning a sentinel: a page that asks for a ceiling should fail to
    build now that there isn't one, instead of quietly printing "0 pages".
    """
    return limits()["page_cap_removed"]


def crawl_default() -> int:
    return limits()["cli_default_pages"]


def crawl_minutes() -> int:
    return limits()["wall_clock_minutes"]


def crawl_stops() -> str:
    """One sentence for the comparison pages: how much of a site an audit reads, in the app and from a terminal."""
    return ("In the app, an audit of the whole site reads every page it can reach, and you can stop it at any time and "
            f"keep the report. From a terminal it starts at {crawl_default()} pages and {crawl_minutes()} minutes, "
            "and you can lift both.")


def crawl_depth() -> int:
    return limits()["max_depth_default"]


# -- what the alternatives cost over time ------------------------------------
#
# Docket is a one-time price against subscriptions, and the page never did the
# arithmetic for the reader. Derived from competitors.csv so a price change
# there moves the published comparison.


def _annual(slug: str) -> tuple:
    """(low, high) annual USD for a competitor, read from the dataset.

    This used to regex every `$N` out of the human-written price note and
    multiply them all by 12 if `/mo` appeared anywhere in the string. A note
    that names both units was therefore parsed with the wrong unit for half its
    numbers. Three of ten notes did when this was written; one does now, after
    the 2026-08-10 re-reading dropped an unpublished lifetime figure from
    Ubersuggest's and moved Otterly's parenthetical. The examples below are
    those older notes, kept because they are what the parser got wrong:

        "$18-$42/mo ($180-$425/yr)"        -> $216-$5,100/yr   (the yearly
                                              figures multiplied again)
        "$29-$99/mo or $290-$990 lifetime" -> $348-$11,880/yr  (a lifetime
                                              license, annualised)
        "$29-$489/mo ($25-$422 annual)"    -> $300-$5,868/yr

    The first of those is published: the download page's three-year cost table
    quoted Sitebulb's cheapest tier at $216/yr when their own note says the
    yearly plan is $180 — a competitor overstated by 20% in the table that
    exists to argue Docket is cheaper.

    A regex over prose cannot tell which number carries which unit, so it does
    not try any more. `annual_low` and `annual_high` are columns, read off each
    note by hand, with `annual_basis` recording how. Where a note gives two ways
    to buy a year the cheaper one is used — it is the competitor's real price
    and the less flattering number for us.
    """
    import sys as _sys

    _sys.path.insert(0, str(ROOT / "scripts"))
    from render import COMPETITORS  # noqa: PLC0415 — avoids an import cycle

    row = COMPETITORS[slug]
    return (int(row["annual_low"] or 0), int(row["annual_high"] or 0))


def rival_annual_low(slug: str) -> int:
    return _annual(slug)[0]


def rival_annual_high(slug: str) -> int:
    return _annual(slug)[1]


def annual_is_derived(slug: str) -> bool:
    """True when `annual_low` is monthly x12 rather than a price the vendor charges.

    ⚠️ `_annual`'s own docstring already sets the rule this exists to enforce:
    "Where a note gives two ways to buy a year the cheaper one is used — it is
    the competitor's real price and the less flattering number for us." Ahrefs
    and Semrush both offer two ways (monthly, or annual at a discount) and both
    rows carried the DEARER one, presented as the annual price in the table that
    argues Docket is cheaper.

    Found 2026-09-09. The same defect was found and fixed for Sitebulb on
    2026-09-08 — "a competitor overstated by 20% in the table that exists to
    argue Docket is cheaper" — and the sweep stopped at that row. Reading a
    marker off `annual_basis` rather than keeping a hand-written list of slugs
    means a row cannot be corrected in prose and stay wrong in the table.
    """
    import sys as _sys

    _sys.path.insert(0, str(ROOT / "scripts"))
    from render import COMPETITORS  # noqa: PLC0415

    return "BILLED MONTHLY" in (COMPETITORS[slug].get("annual_basis") or "").upper()


def years_to_match(slug: str) -> float:
    """Years of the cheapest tier of `slug` before it costs more than Docket."""
    import sys as _sys

    _sys.path.insert(0, str(ROOT / "scripts"))
    from render import PRICE  # noqa: PLC0415

    low = rival_annual_low(slug)
    return round(PRICE / low, 1) if low else 0.0


def three_year_cost(slug: str) -> int:
    return rival_annual_low(slug) * 3


# -- how much of the test suite exists because Docket was wrong ---------------
#
# Generated from the app's own tests. The counting rule is deliberately
# conservative and stated in the dataset: a file counts only if it names a
# specific thing Docket got wrong, not merely because it is a test.


@lru_cache(maxsize=None)
def regressions() -> dict:
    return json.loads(
        (ROOT / "data" / "regressions.json").read_text())


def test_files() -> int:
    return regressions()["test_files"]


def regression_files() -> int:
    return regressions()["files_pinning_a_past_mistake"]


def regression_pct() -> float:
    return regressions()["pct"]


def tests_total() -> int:
    return regressions()["tests_total"]


# -- the Common Crawl hyperlink graph ----------------------------------------
#
# The homepage published "117.9 million domains" for 117,963,409, which
# truncates rather than rounds. It also carried "14 TiB of archive files" — a
# claim about Common Crawl's storage that nobody here measured, and that was
# deleted from build.py two iterations earlier for exactly that reason without
# anyone sweeping for the second copy.
#
# Both survived because verify_numbers.py only scanned `body = """..."""` and
# home.py returns its sections directly, so the homepage had never been read by
# the gate at all.


@lru_cache(maxsize=None)
def authority() -> dict:
    return json.loads((ROOT / "data" / "authority.json").read_text())


def graph_domains() -> int:
    return authority()["domains"]


def graph_domains_m() -> str:
    """Rounded, not truncated."""
    return f"{graph_domains() / 1e6:.1f}"


def graph_release() -> str:
    return authority()["release"]


_GRAPH_MONTHS = {"jan": "January", "feb": "February", "mar": "March", "apr": "April", "may": "May",
                 "jun": "June", "jul": "July", "aug": "August", "sep": "September", "oct": "October",
                 "nov": "November", "dec": "December"}


def release_human(release: str) -> str:
    """'cc-main-2026-aug-sep-oct' -> 'August to October 2026'."""
    parts = release.split("-")
    year, months = parts[2], parts[3:]
    return f"{_GRAPH_MONTHS[months[0]]} to {_GRAPH_MONTHS[months[-1]]} {year}"


def graph_release_human() -> str:
    return release_human(graph_release())


def graph_example_referring() -> int:
    """Referring domains for one large, well-linked site, counted in full on `graph_example_release()`.

    Only published when `complete` is true: a capped scan of the edge file undercounts, and an undercount
    published as a measurement is worse than no figure at all. The site is a third party we measured, so no page
    names it (it used to: the home page and /how-to/audit-backlinks-free/ printed its host).
    """
    ex = authority().get("example") or {}
    if not ex.get("complete"):
        raise ValueError("authority.json holds an incomplete scan; do not publish it")
    return ex["referring_domains"]


def graph_example_release_human() -> str:
    return release_human((authority().get("example") or {})["release"])


# -- how long an audit takes in a pipeline -----------------------------------
#
# Measured against the frozen CLI out of the shipped bundle, not the source in
# this repo, because those are different programs and only one of them is what
# a reader will run. The figure moves between runs — one site swung fifteen
# seconds across two consecutive passes — so the page must present it as an
# order of magnitude with its date attached, never as a benchmark.
#
# Generated by scripts/collect_ci_timing.py.


@lru_cache(maxsize=None)
def ci_timing() -> dict:
    return json.loads(
        (ROOT / "data" / "ci-timing.json").read_text())


def ci_measured() -> str:
    return ci_timing()["measured"]


def ci_page_cap() -> int:
    return ci_timing()["page_cap"]


def ci_sites() -> int:
    return ci_timing()["sites_timed"]


def ci_median_seconds() -> float:
    return ci_timing()["median_seconds"]


def ci_fastest_seconds() -> float:
    return ci_timing()["fastest_seconds"]


def ci_slowest_seconds() -> float:
    return ci_timing()["slowest_seconds"]


def ci_seconds_per_page() -> float:
    return ci_timing()["median_seconds_per_page"]


def ci_overhead_seconds() -> float:
    """Wall-clock minus the engine's own duration: what the process costs."""
    return ci_timing()["process_overhead_seconds"]


# -- what a macOS CI runner costs --------------------------------------------
#
# Quoted from GitHub's published per-minute rates, not measured here, and
# linked in the prose that uses them. They live in facts.py rather than in the
# page for the ordinary reason: the arithmetic downstream of them (per-run and
# per-month cost) was originally written out in words — "six cents", "twelve
# dollars" — where the derived-number gate scans digits and could not see it.
# A gate that covers most of a surface reports clean on the part it cannot
# read, so the words became a calculation.
#
# Source: https://docs.github.com/en/billing/reference/actions-minute-multipliers

_GH_MACOS_PER_MIN = 0.062
_GH_LINUX_PER_MIN = 0.006


def gh_macos_per_min() -> str:
    return f"${_GH_MACOS_PER_MIN:.3f}"


def gh_linux_per_min() -> str:
    return f"${_GH_LINUX_PER_MIN:.3f}"


def gh_macos_multiple() -> int:
    """How many times a macOS minute costs what a Linux one does."""
    return round(_GH_MACOS_PER_MIN / _GH_LINUX_PER_MIN)


def gh_gate_cost_cents() -> int:
    """One gate run. GitHub rounds billed time up to the whole minute, and the
    measured audit is well under one, so a run bills as exactly one minute."""
    return round(_GH_MACOS_PER_MIN * 100)


def gh_monthly_cost(runs: int) -> str:
    return f"${_GH_MACOS_PER_MIN * runs:.2f}"


# -- the brand lane, measured on real companies ------------------------------
#
# Six checks asking whether a site looks and sounds like one company. No
# competitor's crawler asks it, which made it the most differentiated thing in
# the product and, for a long time, the least evidenced.
#
# One figure here is deliberately NOT published as a rate. Docket reads
# typefaces from inline <style> only and does not fetch linked stylesheets, so
# on most sites the count is structurally absent rather than low. Publishing a
# median across sites where the question was never answerable would report
# blindness as tidiness. `brand_css_readable()` is the honest version of it.
#
# Generated by scripts/collect_brand.py.


@lru_cache(maxsize=None)
def brand() -> dict:
    return json.loads(
        (ROOT / "data" / "brand.json").read_text())


def brand_measured() -> str:
    return brand()["measured"]


def brand_sites() -> int:
    return brand()["sites_measured"]


def brand_page_cap() -> int:
    return brand()["page_cap"]


def brand_css_readable() -> int:
    """Sites where the typeface question could be answered at all."""
    return brand()["css_readable"]


def brand_social_frame() -> int:
    """Sites linking at least one social profile — the only ones that can fail."""
    return brand()["social_frame"]


def brand_social_undeclared() -> int:
    return brand()["social_undeclared"]


def brand_social_pct() -> float:
    return round(100 * brand_social_undeclared() / brand_social_frame(), 1)


def brand_social_interval() -> str:
    """Wilson 95% interval. n is 11, so a bare percentage would overstate it."""
    import math

    n, k, z = brand_social_frame(), brand_social_undeclared(), 1.96
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return f"{100 * (centre - half):.0f}% to {100 * (centre + half):.0f}%"


def brand_max_typefaces() -> int:
    return brand()["max_typefaces"]


def brand_max_colours() -> int:
    return brand()["max_colours"]


def brand_logo_unnamed() -> int:
    return brand()["logo_unnamed"]


def brand_median_typefaces() -> float:
    return brand()["median_typefaces"]


def brand_drift_frame() -> int:
    """Sites where the CSS could be read — the only ones drift can be seen on."""
    return brand()["drift_frame"]


def brand_with_drift() -> int:
    return brand()["with_colour_drift"]


# -- what is actually broken on real online shops ----------------------------
#
# Collected for /for/ecommerce/, and the result cut against the page that was
# going to be written. Large retailers are mostly clean: no broken Product
# schema, no thin product pages. The page says so, because a survey that
# disagrees with the pitch is the one worth publishing.
#
# Generated by scripts/collect_ecommerce.py.


@lru_cache(maxsize=None)
def ecom() -> dict:
    return json.loads(
        (ROOT / "data" / "ecommerce.json").read_text())


def ecom_measured() -> str:
    return ecom()["measured"]


def ecom_shops() -> int:
    return ecom()["shops_measured"]


def ecom_attempted() -> int:
    return ecom()["shops_attempted"]


def ecom_unreachable() -> int:
    return ecom()["shops_unreachable"]


def ecom_page_cap() -> int:
    return ecom()["page_cap"]


def ecom_median_score() -> float:
    return ecom()["median_score"]


def ecom_best_score() -> float:
    return ecom()["best_score"]


def ecom_worst_score() -> float:
    return ecom()["worst_score"]


def ecom_schema_problems() -> int:
    return ecom()["with_schema_problem"]


def ecom_thin() -> int:
    return ecom()["with_thin_pages"]


def ecom_rating_unconfirmed() -> int:
    return ecom()["with_rating_unconfirmed"]


def ecom_indexing() -> int:
    return ecom()["with_indexing_problem"]


# -- Google's own published crawler address ranges ---------------------------
#
# The evidence for /learn/log-file-analysis/'s central claim: a user-agent is a
# header anybody can send, so identifying Googlebot means either checking these
# lists or doing the reverse-DNS dance. Counted from Google's primary source,
# which carries its own creationTime because the lists move.
#
# The spot check is a smoke test, not a rate. Six addresses must never be
# published as a percentage — facts.py exposes the numerator and denominator
# separately so the page has to say both.
#
# Generated by scripts/collect_googlebot.py.


@lru_cache(maxsize=None)
def ahrefs_credits() -> dict:
    """Ahrefs' Site Audit crawl-credit limits, read from their pricing page.

    Stored rather than typed because a competitor's limits change without
    telling us, and the derived-number gate is right that a figure in prose has
    no expiry. `credits_read()` is the date, and every sentence that cites a
    number here must cite the date with it.
    """
    return json.loads(
        (ROOT / "data" / "ahrefs-credits-2026-09.json").read_text())


def credits_read() -> str:
    return ahrefs_credits()["read"]


def credits_for(tier: str) -> str:
    return ahrefs_credits()["site_audit_crawl_credits_per_month"][tier]


def max_pages_for(tier: str) -> str:
    return ahrefs_credits()["max_pages_per_project"][tier]


def credit_rules() -> dict:
    return ahrefs_credits()["credit_rules"]


def credit_help_centre() -> list:
    return ahrefs_credits()["help_centre"]


def credits_as_int(tier: str) -> int:
    """'100,000' -> 100000, '1.5M' -> 1500000: the stored strings are what Ahrefs prints."""
    raw = credits_for(tier).replace(",", "").strip()
    return int(float(raw[:-1]) * 1_000_000) if raw.upper().endswith("M") else int(raw)


@lru_cache(maxsize=None)
def rendering_gap() -> dict:
    """Served-vs-rendered word counts measured on one site, 2026-09-09.

    Five pages, not a rate. `gap_pages()` is deliberately the only accessor that
    returns the counts, so a caller cannot quietly turn five observations into a
    median or a percentage without going through a function that says it is not
    one.
    """
    return json.loads(
        (ROOT / "data" / "rendering-gap-2026-09.json").read_text())


def gap_measured() -> str:
    return rendering_gap()["measured"]


def gap_count() -> int:
    return len(rendering_gap()["pages"])


def gap_served() -> str:
    """The served counts, ascending, as an English list."""
    n = sorted(p["served"] for p in rendering_gap()["pages"])
    return ", ".join(str(x) for x in n[:-1]) + f" and {n[-1]}"


def gap_rendered() -> str:
    """The rendered counts, in the SAME page order as `gap_served`."""
    pages = sorted(rendering_gap()["pages"], key=lambda p: p["served"])
    n = [p["rendered"] for p in pages]
    return ", ".join(str(x) for x in n[:-1]) + f" and {n[-1]}"


@lru_cache(maxsize=None)
def googlebot() -> dict:
    return json.loads(
        (ROOT / "data" / "googlebot.json").read_text())


def gbot_measured() -> str:
    return googlebot()["measured"]


def gbot_total_prefixes() -> int:
    return googlebot()["total_prefixes"]


def gbot_prefixes() -> int:
    return googlebot()["googlebot_prefixes"]


def gbot_ipv4() -> int:
    return googlebot()["googlebot_ipv4"]


def gbot_ipv6() -> int:
    return googlebot()["googlebot_ipv6"]


def gbot_lists() -> int:
    return len(googlebot()["lists"])


def gbot_spot_size() -> int:
    return googlebot()["spot_check_size"]


def gbot_spot_verified() -> int:
    return googlebot()["spot_check_verified"]


# -- the download, measured from the artifact actually published -------------
#
# `DMG_SIZE` was the string "17 MB" typed into render.py against an 18.3 MB
# file. Decimal MB deliberately: a browser's download panel and the Finder both
# report decimal, so the binary MiB figure would understate what the user sees.
#
# Generated by scripts/collect_updater.py, which runs after every build.


@lru_cache(maxsize=None)
def download() -> dict:
    return json.loads((ROOT / "data" / "download.json").read_text())


def licence_activations() -> int:
    """How many machines one license activates, from `data/licence.json`.

    ⚠️ ONE PLACE, BECAUSE IT WAS TYPED IN TWO AND THEY DISAGREED. The terms
    page said "up to three machines" in one paragraph and "any machine you own
    or control" two paragraphs later; the second is unbounded and was the older
    sentence, left standing when the limit was introduced. A seat count in prose
    is a promise nobody re-reads.

    The file records who read the figure from Dodo and says plainly that this
    repo cannot: the Products API answers 403 to the key on this machine.
    """
    import json
    return int(json.loads((ROOT / "data" / "licence.json").read_text())["activations_limit"])


def licence_covers() -> str:
    """What one license covers, in the words Docket's Dodo license email uses (read back 2026-11-04T09:29:49Z: "Covers
    up to 3 computers at a time, Mac or Windows."). One phrase for every page, because the site said "3 Macs" in some
    places, "three machines" in others and "no seats" in three, while a license activates on a Mac or a Windows PC
    and the limit is enforced (Matthew's full audit, 2026-11-04, row 2)."""
    return f"up to {licence_activations()} computers at a time, Mac or Windows"


def app_version() -> str:
    """The version actually published, from the artifact the build produced."""
    return download()["version"]


def release_tag() -> str:
    """The release the download is served from."""
    return download()["tag"]


def dmg_name() -> str:
    return download()["dmg_name"]


def intel_dmg_name() -> str:
    """The Intel Macs DMG, or "" until a release publishes one and
    collect_updater.py records it (which it does only alongside the
    darwin-x86_64 updater entry)."""
    return download().get("intel_dmg_name", "")


def intel_dmg_size_str() -> str:
    mb = download().get("intel_dmg_mb")
    return f"{mb:.1f} MB" if mb else ""


def win_setup_name() -> str:
    """The Windows installer, or "" until a release publishes one and collect_updater.py records it
    (which it does only alongside the windows-x86_64 updater entry, and that only from a signed
    build that passed the customer path)."""
    return download().get("win_setup_name", "")


def win_version() -> str:
    """The release the Windows installer belongs to: the site's own unless only the Macs have that one yet."""
    return download().get("win_version") or download()["version"]


def win_tag(data: dict | None = None) -> str:
    """GitHub folder for Windows files. The version in filenames and copy stays numeric."""
    if data is None:
        data = download()
    version = data.get("win_version") or data["version"]
    tag = data.get("win_tag", "v" + version)
    if not isinstance(tag, str) or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]*", tag):
        raise ValueError(f"Invalid Windows release tag: {tag!r}")
    return tag


def speed_reader(start: bool = False) -> str:
    """Who measures page speed when Google doesn't. A Mac did first (1.3.178); the words widen by themselves once the
    Windows installer is on that release too."""
    lagging = tuple(int(n) for n in win_version().split(".")) < (1, 3, 178)
    words = "a Mac" if lagging else "the app"
    return words[0].upper() + words[1:] if start else words


def windows_lacks(release: str) -> bool:
    """True while the Windows installer is older than `release`, so a page can say a new part is on the Mac."""
    number = lambda value: tuple(int(n) for n in value.split("."))
    return number(win_version()) < number(release)


def win_setup_size_str() -> str:
    mb = download().get("win_setup_mb")
    return f"{mb:.1f} MB" if mb else ""


def linux_name() -> str:
    """The published Linux CLI tarball, or empty when none was built."""
    return download().get("linux_name", "")


def linux_size_str() -> str:
    mb = download().get("linux_mb")
    return f"{mb:.1f} MB" if mb else ""


def dmg_mb() -> float:
    return download()["dmg_mb"]


def dmg_size_str() -> str:
    return f"{dmg_mb():.1f} MB"


def macos_floor() -> str:
    """"12" for a bundle declaring 12.0 — the version a person would say.

    From `download.json`'s `macos_min`, which collect_updater.py reads out of
    the published tarball's Info.plist. Never typed: see its `macos_min`.
    """
    parts = download()["macos_min"].split(".")
    while len(parts) > 1 and parts[-1] == "0":
        parts.pop()
    return ".".join(parts)


#: Spelled forms for the small counts this site puts in prose. Digits are what
#: `verify_numbers.py` polices; a spelled number walks straight past it, which
#: is exactly how "four optional checks" survived a fifth connector being added.
_SPELLED = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six",
            7: "seven", 8: "eight", 9: "nine", 10: "ten"}


def optional_connectors() -> int:
    """How many optional checks reach the network, from `data/connectors.json`.

    ⚠️ IT WAS TYPED IN FIVE PLACES AND ALL FIVE WERE WRONG. Three modules said
    "four optional checks also fetch data Docket cannot produce alone" while the
    engine's registry held five, because `edge_access` was added and nothing
    pointed at any of those sentences.

    The direction matters more than the drift. Those are the pages that make the
    privacy argument, and they UNDERSTATED what Docket fetches. A tool whose
    pitch is that nothing is uploaded cannot be approximate about how much it
    downloads.

    `verify_numbers.py` could not have caught it: it polices digits, and every
    one of those five was the word "four".
    """
    import json

    data = json.loads((ROOT / "data" / "connectors.json").read_text())
    count = data.get("count")
    if not isinstance(count, int) or count < 1:
        raise SystemExit("facts.optional_connectors: data/connectors.json has no "
                         "usable count — run scripts/collect_connectors.py")
    return count


def optional_connectors_word() -> str:
    """The same count, spelled, for prose that reads better without a digit."""
    count = optional_connectors()
    return _SPELLED.get(count, str(count))


# -- the priority model ------------------------------------------------------

def _priority_model() -> dict:
    """`data/priority-model.json`, generated from the engine's own tables.

    The weights that decide what Docket tells you to fix first live as literals
    in two engine modules. Typed into prose they are the shape of number this
    site refuses everywhere else — one that lives in a second place and drifts
    with nothing rendering wrong, so the page goes on describing a formula the
    product stopped using. `scripts/collect_priority_model.py --check` fails the
    deploy instead.
    """
    import json

    data = json.loads((ROOT / "data" / "priority-model.json").read_text())
    for key in ("severity_weight", "effort_cost", "reach_curve"):
        if not data.get(key):
            raise SystemExit(f"facts._priority_model: {key} is missing or empty "
                             "— run scripts/collect_priority_model.py")
    return data


def severity_weight(name: str) -> float:
    """The relative weight of one severity, e.g. `severity_weight("high")`."""
    table = _priority_model()["severity_weight"]
    if name not in table:
        raise SystemExit(f"facts.severity_weight: the engine has no severity "
                         f"{name!r} — it has {', '.join(sorted(table))}")
    return table[name]


def money_weight() -> float:
    """How much a finding is lifted for landing on a page that sells.

    Added in 1.3.77. Read from the generated dataset like every other weight on
    this page, because a multiplier typed into prose is the second place a
    number lives and the first place it goes stale.
    """
    return _priority_model()["money_weight"]


def effort_cost(name: str) -> float:
    """The divisor for one effort level, e.g. `effort_cost("large")`."""
    table = _priority_model()["effort_cost"]
    if name not in table:
        raise SystemExit(f"facts.effort_cost: the engine has no effort level "
                         f"{name!r} — it has {', '.join(sorted(table))}")
    return table[name]


def severity_levels() -> list:
    """Severity names worst-first, excluding `pass`, which is not a problem."""
    table = _priority_model()["severity_weight"]
    return [n for n, _w in sorted(table.items(), key=lambda kv: -kv[1])
            if n != "pass"]


def reach_plateau() -> int:
    """The affected-page count at which the reach multiplier stops growing."""
    return int(_priority_model()["reach_plateau_at"])


def reach_max() -> float:
    """The largest reach multiplier any finding can earn."""
    return float(_priority_model()["reach_max"])


def reach_at(count: int) -> float:
    """The reach multiplier at one page count, for counts the collector sampled."""
    curve = _priority_model()["reach_curve"]
    key = str(count)
    if key not in curve:
        raise SystemExit(f"facts.reach_at: the collector did not sample "
                         f"{count} pages — it sampled {', '.join(sorted(curve, key=int))}")
    return float(curve[key])


def phase_impact_threshold() -> float:
    """The impact at or above which a finding leaves the Polish phase."""
    return float(_priority_model()["phase_impact_threshold"])


def plan_item_cap() -> int:
    """How many items the action plan prints before it says what it withheld."""
    return int(_priority_model()["plan_item_cap"])


def quick_win_efforts_words() -> list:
    """The effort levels that qualify for the Quick wins phase, as words.

    Read from the engine rather than restated: if someone widens that branch to
    include medium-effort fixes, the page must not go on saying "trivial or
    small".
    """
    model = _priority_model()
    cost = model["effort_cost"]
    # Ordered cheapest-first so the prose reads "trivial or small", which is the
    # order the engine writes them in; alphabetical would invert it.
    return sorted(model["quick_win_efforts"], key=lambda n: cost[n])


# -- the AI crawler table ----------------------------------------------------

def _ai_agents() -> dict:
    """`data/ai-agents.json`, generated from `robots.AI_USER_AGENTS`.

    The most volatile table in the engine: OpenAI split `OAI-SearchBot` out of
    `GPTBot` after launch, Anthropic retired `Claude-Web`, Google added
    `Google-CloudVertexBot`. A count typed beside a table like that is wrong
    within weeks, and nothing renders differently when it goes wrong.
    """
    import json

    data = json.loads((ROOT / "data" / "ai-agents.json").read_text())
    if not data.get("agents"):
        raise SystemExit("facts._ai_agents: no agents — run "
                         "scripts/collect_ai_agents.py")
    return data


def ai_agents() -> int:
    """How many AI crawlers Docket checks by name."""
    return int(_ai_agents()["count"])


def ai_agents_word() -> str:
    count = ai_agents()
    return _SPELLED.get(count, str(count))


def ai_agent_operators() -> int:
    """How many distinct companies operate those crawlers."""
    return int(_ai_agents()["owner_count"])


def ai_agents_for(purpose: str) -> list:
    """Agent names whose purpose contains `purpose`, engine's wording."""
    agents = _ai_agents()["agents"]
    found = sorted(n for n, m in agents.items()
                   if purpose.lower() in m["purpose"].lower())
    if not found:
        raise SystemExit(f"facts.ai_agents_for: no crawler has purpose "
                         f"{purpose!r} — the engine has "
                         f"{', '.join(sorted({m['purpose'] for m in agents.values()}))}")
    return found


def probes() -> dict:
    """What the edge-access check sends: {search, ai, tag, ai_owners}, read from the connector.

    `search` is the one search crawler (the control), `ai` the AI crawlers in the order they are asked, `tag` the
    text appended to every one of their user agents."""
    p = _ai_agents().get("probes")
    if not p or not p.get("ai"):
        raise SystemExit("facts.probes: no probe list — run scripts/collect_ai_agents.py")
    return p


def probe_names_html() -> str:
    """'<code>Googlebot</code>, <code>OAI-SearchBot</code>, … and <code>Meta-WebIndexer</code>'."""
    p = probes()
    names = [f"<code>{n}</code>" for n in [p["search"]] + p["ai"]]
    return ", ".join(names[:-1]) + " and " + names[-1]


def ai_agent_rows() -> list:
    """Every agent as (name, owner, purpose, impact), for a table."""
    return [(n, m["owner"], m["purpose"], m["impact"])
            for n, m in _ai_agents()["agents"].items()]


# -- The October 2026 re-run of the AI-crawler survey -----------------------
#
# One derived file, data/ai-crawler-blocking-2026-10.json, built by
# scripts/build_ai_crawler_blocking.py from the two raw surveys. It holds
# aggregates only (no host appears in it), and a page on that survey quotes
# nothing that does not come through here. `blk("a", "b")` walks the file; the
# named helpers below are the ones that need arithmetic or a date.

_MONTHS = ("January", "February", "March", "April", "May", "June", "July",
           "August", "September", "October", "November", "December")


@lru_cache(maxsize=None)
def blocking() -> dict:
    path = ROOT / "data" / "ai-crawler-blocking-2026-10.json"
    if not path.is_file():
        raise SystemExit("facts.blocking: data/ai-crawler-blocking-2026-10.json is "
                         "missing; run scripts/build_ai_crawler_blocking.py")
    return json.loads(path.read_text())


@lru_cache(maxsize=None)
def ai_crawler_pages() -> dict:
    """Aggregate crawler rows, generated offline from the October survey."""
    return json.loads((ROOT / "data" / "ai-crawler-pages-2026-10.json").read_text())


@lru_cache(maxsize=None)
def guide_crawler_links() -> dict:
    """Kept October crawler names assigned to related guides."""
    return json.loads((ROOT / "data" / "guide-crawler-links-2026-12.json").read_text())


@lru_cache(maxsize=None)
def ai_crawler_operator_sources() -> dict:
    """What the December reading found for each selected crawler name."""
    return json.loads((ROOT / "data" / "ai-crawler-operator-sources-2026-12.json").read_text())["tokens"]


def blk(*path):
    """A value from the derived survey file, by key path."""
    node = blocking()
    for key in path:
        node = node[key]
    return node


def blk_iso(month: str) -> str:
    """The day a survey was collected: month is "aug" or "oct"."""
    return blocking()["meta"][f"{month}_collected"][:10]


def blk_date(month: str) -> str:
    """"7 August 2026" """
    year, mon, day = (int(x) for x in blk_iso(month).split("-"))
    return f"{day} {_MONTHS[mon - 1]} {year}"


def blk_month(month: str) -> str:
    """"August 2026" """
    year, mon, _ = (int(x) for x in blk_iso(month).split("-"))
    return f"{_MONTHS[mon - 1]} {year}"


def blk_minutes(month: str) -> int:
    return round(blocking()["meta"][f"{month}_duration_s"] / 60)


def blk_base(key: str) -> int:
    """The number of sites a count under `key` is a share of."""
    b = blocking()
    return b["panel"]["n"] if key.endswith("_panel") else b[key.split("_")[0]]["readable"]


def blk_count(metric: str, key: str) -> int:
    return blocking()["shares"][metric][key]


def blk_pct(metric: str, key: str) -> float:
    """Share of sites, one decimal. key: aug, oct, aug_panel, oct_panel."""
    return round(100 * blk_count(metric, key) / blk_base(key), 1)


def blk_points(metric: str, a: str = "aug_panel", b: str = "oct_panel") -> float:
    """Change in share, in percentage points, one decimal, signed positive when it rose."""
    return round(100 * blk_count(metric, b) / blk_base(b)
                 - 100 * blk_count(metric, a) / blk_base(a), 1)


def blk_change(metric: str, which: str) -> int:
    """gained / lost / both / neither, on the sites readable in both months."""
    return blocking()["change"][metric][which]


def blk_fmt(iso: str) -> str:
    """"2026-10-08" -> "8 October 2026". For a date recorded in the derived file."""
    year, mon, day = (int(x) for x in iso.split("-"))
    return f"{day} {_MONTHS[mon - 1]} {year}"


def blk_top(metric_prefix: str = "bot:", key: str = "oct") -> tuple:
    """(crawler, sites) with the most blocks among the crawlers shown one by one."""
    shares = blocking()["shares"]
    shown = blocking()["crawlers"]["shown"]
    best = max(shown, key=lambda b: shares[f"{metric_prefix}{b}"][key])
    return best, shares[f"{metric_prefix}{best}"][key]


# -- llms.txt adoption, August and October 2026 -----------------------------
#
# One derived file, data/llms-adoption-2026-10.json, built by
# scripts/build_llms_adoption.py from the two raw surveys and their llms.txt
# validation files. Aggregates only: no host appears in it. A page on that
# survey quotes nothing that does not come through here. `lt("aug", "readable")`
# walks the file; the helpers below are the ones that need arithmetic or a date.

@lru_cache(maxsize=None)
def llms_adoption() -> dict:
    path = ROOT / "data" / "llms-adoption-2026-10.json"
    if not path.is_file():
        raise SystemExit("facts.llms_adoption: data/llms-adoption-2026-10.json is "
                         "missing; run scripts/build_llms_adoption.py")
    return json.loads(path.read_text())


def lt(*path):
    """A value from the derived llms.txt file, by key path."""
    node = llms_adoption()
    for key in path:
        node = node[key]
    return node


def lt_iso(month: str) -> str:
    """The day a survey was collected: month is "aug" or "oct"."""
    return llms_adoption()["meta"][f"{month}_collected"][:10]


def lt_date(month: str) -> str:
    """"7 August 2026" """
    year, mon, day = (int(x) for x in lt_iso(month).split("-"))
    return f"{day} {_MONTHS[mon - 1]} {year}"


def lt_month(month: str) -> str:
    """"August 2026" """
    year, mon, _ = (int(x) for x in lt_iso(month).split("-"))
    return f"{_MONTHS[mon - 1]} {year}"


def lt_fmt(iso: str) -> str:
    """"2026-10-20" -> "20 October 2026". For a date recorded in the derived file."""
    year, mon, day = (int(x) for x in iso.split("-"))
    return f"{day} {_MONTHS[mon - 1]} {year}"


def lt_pct(count: int, base: int) -> str:
    """A share, one decimal, from the counts and not from a stored rounding."""
    return f"{100 * count / base:.1f}"


# -- our own sitemaps, read 2026-11-09 --------------------------------------


@lru_cache(maxsize=None)
def sitemap_own_sites() -> dict:
    """Dated sitemap readings and the documented limits quoted alongside them."""
    return json.loads((ROOT / "data" / "sitemap-own-sites-2026-11-09.json").read_text())


@lru_cache(maxsize=None)
def alt_text_own_sites() -> dict:
    """Dated image-alt readings and the sources quoted alongside them."""
    return json.loads((ROOT / "data" / "alt-text-own-sites-2026-11-09.json").read_text())


@lru_cache(maxsize=None)
def structured_data_own_sites() -> dict:
    """Dated structured-data readings and the sources quoted alongside them."""
    return json.loads((ROOT / "data" / "structured-data-own-sites-2026-11-09.json").read_text())


@lru_cache(maxsize=None)
def robots_txt_facts() -> dict:
    """Dated robots.txt readings and the sources quoted alongside them."""
    return json.loads((ROOT / "data" / "robots-txt-facts-2026-11-09.json").read_text())


@lru_cache(maxsize=None)
def error_404_own_sites() -> dict:
    """Dated missing-page readings and the sources quoted alongside them."""
    return json.loads((ROOT / "data" / "404-own-sites-2026-11-09.json").read_text())


@lru_cache(maxsize=None)
def favicon_own_sites() -> dict:
    """Dated favicon readings and the sources quoted alongside them."""
    return json.loads((ROOT / "data" / "favicon-own-sites-2026-11-09.json").read_text())


@lru_cache(maxsize=None)
def https_own_sites() -> dict:
    """Dated HTTPS readings and the sources quoted alongside them."""
    return json.loads((ROOT / "data" / "https-own-sites-2026-11-09.json").read_text())


@lru_cache(maxsize=None)
def url_variants_own_sites() -> dict:
    """Dated URL-variant readings and the sources quoted alongside them."""
    return json.loads((ROOT / "data" / "url-variants-own-sites-2026-11-09.json").read_text())


@lru_cache(maxsize=None)
def subdomain_own_sites() -> dict:
    """Dated subdomain readings and the sources quoted alongside them."""
    return json.loads((ROOT / "data" / "subdomain-own-sites-2026-11-10.json").read_text())


@lru_cache(maxsize=None)
def check_pages() -> dict:
    """Check reference and source evidence at the pinned engine revision."""
    return json.loads((ROOT / "data" / "check-pages-2026-11-11.json").read_text())


def index_reached() -> int:
    return index()["summary"]["n"]


def index_sitemap_line() -> int:
    return index()["summary"]["has_sitemap_directive"]


def index_month() -> str:
    year, mon, _ = (int(x) for x in index_measured().split("-"))
    return f"{_MONTHS[mon - 1]} {year}"


def index_no_robots() -> int:
    return index()["summary"]["no_robots_txt"]


def index_ai_mention() -> int:
    return index()["summary"]["mentions_any_ai_bot"]


def index_block_training() -> int:
    return index()["summary"]["blocking_any_training_bot"]


def index_block_citation() -> int:
    return index()["summary"]["blocking_any_citation_bot"]


def index_block_search() -> int:
    return index()["summary"]["blocking_a_search_engine"]


def index_ccbot() -> int:
    return index()["summary"]["by_bot"]["CCBot"]["blocked"]
