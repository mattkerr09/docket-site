#!/usr/bin/env python3
"""Offline display regression. Requires the local read-only price book and Git fixtures.

At 04:59:59 UTC on Dec 25 and Feb 1 and 05:00:00 UTC on Jan 1 publish a freshly stamped
build (including metadata, schema, llms.txt and both script URLs). Revalidate
HTML and scripts at origin and edge, then test cold and warm caches with JS
disabled and with the adapter missing. Publishing cannot update already-open
offline documents or old HTML with both old or blocked scripts. Confirm the
provider's final second, selected codes and fallback amounts separately.
"""
import base64
from collections import Counter
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
import io
from html import unescape
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit
from xml.etree import ElementTree

from test_buy_links_stay_on_our_domain import Anchors
from test_checkout_price_parity import paths as sitemap_paths
from test_thank_you_review_ask import environment, scratch_copy
from offer_clock import snapshot
from verify_offer_matches_clock import NODE, SCHEMA, objects, plain, problems
from verify_structured_data_matches_page import visible

ROOT = Path(__file__).resolve().parents[1]
BASE = "7314eb262d"
OPS = Path.home() / "ops"
APPS = ("checkengine", "crisp", "outlier")
SECOND = timedelta(seconds=1)
EDGES = [datetime.fromisoformat(t + "+00:00") for t in
         ("2026-12-25T04:59:59", "2026-12-25T05:00:00", "2027-02-01T04:59:59")]
CLOCK = """
import datetime, runpy, sys
from unittest.mock import patch
instant = datetime.datetime.fromisoformat(sys.argv[1])
class Clock(datetime.datetime):
    @classmethod
    def now(cls, tz=None):
        return instant.astimezone(tz) if tz else instant.replace(tzinfo=None)
sys.path.insert(0, 'scripts')
with patch('datetime.datetime', Clock):
    runpy.run_path('scripts/build.py', run_name='__main__')
"""
STAMP = re.compile(rb'(<meta name="build-id" content=")([a-f0-9]{12})(">)')
STALE = re.compile(r'\b(?:50|33|27)% off|\$\d+(?:\.\d+)? (?:once|until)\b|\b(?:HOLIDAY|NEWYEAR(?:27)?)\b')


def git(*args):
    return subprocess.check_output(["git", *args], cwd=ROOT)


def oracle():
    # No simulated time goes into the freshness test.
    sys.path.insert(0, str(OPS / "bin"))
    import dodo_prices as prices
    assert Path(prices.__file__).resolve() == (OPS / "bin/dodo_prices.py").resolve()
    book = prices.load()
    assert all(book.prices[key] > 0 for key in APPS)
    subtotal = sum(book.prices[key] for key in APPS)
    assert subtotal == book.prices["bundle"] and book.bundle_code
    fixed = subtotal - book.bundle_code.cents_off
    codes = [c for c in book.discounts if set(APPS).intersection(c.products)]
    calendar = {"HOLIDAY": (5000, EDGES[0]), "NEWYEAR27": (2700, EDGES[2])}
    for name, (bp, end) in calendar.items():
        code, = [c for c in codes if c.code == name]
        assert code.bp == bp and set(APPS).issubset(code.products)
        assert code.ends_at == end
        if name == "NEWYEAR27":
            assert code.starts_at == EDGES[1]

    def amounts(code):
        lines = {key: prices.discounted_price(book.prices[key], code.bp)
                 if code and key in code.products else book.prices[key] for key in APPS}
        return dict(lines, bundle=sum(lines.values()) if code else fixed)

    def quote(at):
        assert prices.is_active(book.bundle_code, at), "WAIT: ALLTHREE unavailable"
        active = [c for c in codes if prices.is_active(c, at)]
        assert len(active) <= 1, "WAIT: conflicting codes"
        code = active[0] if active else None
        # Keep checking the entire disputed second. The expired code must
        # differ from checkout and must never override the book's active code.
        ending = [c for c in codes if c.code in calendar and c.ends_at <= at < c.ends_at + SECOND]
        assert len(ending) <= 1 and not (ending and active)
        if ending:
            assert any(edge <= at < edge + SECOND for edge in EDGES[::2])
            assert amounts(ending[0]) != amounts(code)
            assert code is None
        name = code.code if code else None
        assert name == ("HOLIDAY" if at < EDGES[0] else "NEWYEAR27" if EDGES[1] <= at < EDGES[2] else None)
        shown = (snapshot(at)["sale"] or {}).get("code")
        lines = amounts(code)
        labels = {}
        valid = None
        if code:
            day = (calendar[name][1] - timedelta(hours=5)).date()
            valid = day.isoformat()
            until = f"{day:%B} {day.day}"
        for key, cents in lines.items():
            value = f"${cents // 100}.{cents % 100:02d}"
            if not code:
                value = value.removesuffix(".00")
            # The percentage wording has no bundle exception.
            if key == "bundle" and not code:
                labels[key] = f"for {value} once"
            else:
                labels[key] = f"{code.bp // 100}% off, {value} until {until}" if code else f"{value} once."
        return dict(labels=labels, text=labels["checkengine"], cents=lines["checkengine"],
                    valid=valid, code=name, standard=fixed, lines=lines, conflict=shown != name)
    return quote


def manifest(site, icon):
    assert (site / "favicon.ico").read_bytes() == icon and len(icon) == 5216
    entries, ids = [], []
    documents = 0
    for path in sorted(site.rglob("*")):
        if not path.is_file() or path.name in (".nojekyll", "_redirect-map.json"):
            continue
        data = path.read_bytes()
        if path.suffix == ".html":
            expected = int(b'<main id="main">' in data)
            assert len(STAMP.findall(data)) == expected, path
            documents += expected
            ids.extend(m[1] for m in STAMP.findall(data))
            data = STAMP.sub(rb'\g<1>__BUILD_ID__\g<3>', data)
        digest = hashlib.sha256(data).hexdigest()
        entries.append(f"{path.relative_to(site).as_posix()}\0{digest}")
    stamp = hashlib.sha256("\n".join(entries).encode()).hexdigest()[:12]
    assert documents >= 452 and ids == [stamp.encode()] * documents, (stamp, Counter(ids))
    return stamp


def links(anchors):
    return Counter((a.get("href"), a.get("data-ev"), a.get("data-ev-button"), a.get("rel"), fallback)
                   for a, fallback in anchors)


def inventory():
    paths = sorted(p[5:] for p in git("ls-tree", "-r", "--name-only", BASE, "site").decode().splitlines()
                   if p.endswith(".html"))
    assert len(paths) == 515  # immutable Git fixture only
    batch = "".join(f"{BASE}:site/{p}\n" for p in paths).encode()
    stream = io.BytesIO(subprocess.check_output(["git", "cat-file", "--batch"], input=batch, cwd=ROOT))
    # The 515-file fixture includes
    # redirects for articles in 03dd5a5fc2. It is a baseline, never a ceiling.
    result = {}
    restored = sitemap_paths(git("show", "03dd5a5fc2:site/sitemap.xml")) - sitemap_paths(git("show", BASE + ":site/sitemap.xml"))
    for path in paths:
        size = int(stream.readline().split()[-1])
        raw = stream.read(size).decode()
        assert stream.read(1) == b"\n"
        targets = links(Anchors(raw).anchors)
        if path == "for/agencies/index.html":
            targets["/contact/", None, None, None, False] += 1
        current = links(Anchors((ROOT / "site" / path).read_text()).anchors)
        route = "/" + path.removesuffix("index.html")
        if route in restored:
            # The former stub's single destination survives as a guide link.
            company = ("https://kerrandcompanyholdings.com/", None, None, None, False)
            assert current[company] == targets.pop(company) == 1
            assert sum(targets.values()) == 1
            old = urlsplit(next(iter(targets))[0])
            assert any(href.startswith("/") and urlsplit(href).path == old.path and
                       (not old.fragment or urlsplit(href).fragment == old.fragment)
                       for href, *_ in current), path
            assert any(href.startswith("/buy/?") for href, *_ in current), path
        elif route in ("/help/", "/checks/", "/ai-crawlers/"):
            assert not targets - current, path
            assert current - targets == Counter((new, None, None, None, False) for new in restored
                                                if new.startswith(route) or route == "/help/" and new == "/support/"), path
        else:
            assert current == targets, (path, current - targets, targets - current)
        result[path] = current
    baseline = {path for path in paths if "/" + path.removesuffix("index.html") not in restored}
    for file in (ROOT / "site").rglob("*.html"):
        path = file.relative_to(ROOT / "site").as_posix()
        if path not in result:
            result[path] = links(Anchors(file.read_text()).anchors)
    return result, baseline


def check_copy(text, q, path="llms.txt"):
    rest = " ".join(unescape(text).split()).replace(q["text"].rstrip("."), "")
    # The two dated, one-time prices for competing products stay in comparisons.
    if path == "mac-seo-audit-tool/index.html":
        rest = rest.replace("$149 once", "").replace("$99 once", "").replace("$496 once", "")
    if path == "vs/bumblecrawl-alternative/index.html":
        rest = rest.replace("$99 once", "")
    assert not STALE.search(rest), STALE.search(rest)


def page(raw, path, q, targets, stats):
    errors = problems(raw, q)
    assert not errors, (path, errors)
    anchors = Anchors(raw).anchors
    assert links(anchors) == targets, (path, "link or event changed")
    stats["links"] += sum(targets.values())
    lang = re.search(r'<html\b[^>]*lang="([^"]+)"', raw)
    if lang:
        stats["lang " + lang[1]] += 1
    for attrs, _ in anchors:
        href = attrs.get("href", "")
        if href.startswith("/buy/?"):
            assert attrs["data-ev"] == "Buy" and Decimal(attrs["data-ev-price"]) * 100 == q["cents"]
            stats["buy"] += 1
        elif urlsplit(href).path in ("/dl/", "/dl/docket"):
            stats["dl"] += 1
    for _, key, text in NODE.findall(raw):
        label = q["labels"][key]
        assert text == (label.rstrip(".") if key in ("crisp", "outlier") else label)
        stats[key] += 1
    for key in ("bundle", "crisp", "outlier"):
        if key == "bundle":
            expected = path in ("pricing/index.html", "download/index.html")
            row = re.findall(r'<a [^>]*href="[^"]+/buy/bundle\?[^"]*"[^>]*>.*?</a>', raw, re.S)
        else:
            expected = path == "thank-you/index.html"
            row = [r for r in re.findall(r'<li data-sister-offer>.*?</li>', raw, re.S) if "/buy/" + key + "?" in r]
        assert len(row) == int(expected), (path, key)
        if expected:
            assert f'data-checkout-price="{key}"' in row[0] and 'data-ev="Buy"' in row[0]
            if key == "bundle":
                assert f'data-list-cents="{q["standard"]}"' in row[0]
            else:
                assert '<span class="offer-slot" data-kc-cta>' in row[0]
    if 'src="/checkout-offers.js' in raw:
        assert raw.count(q["src"]) == 1, path
        assert q["integrity"] in raw and raw.count(q["inline"]) == 1, path
        stats["adapter"] += 1
    if 'data-ev-price="' in raw:
        assert '.offer-slot::before' in raw and "grid-area:1/1" in raw
        assert 'integrity="sha384-' in raw and raw.count(q["src"]) == 1
    assert "kc-sale-space" not in raw and 'src="/sale-bar.js"' not in raw
    for hidden, text in re.findall(r'<small data-checkout-time(.*?)>(.*?)</small>', raw):
        assert (hidden, text) == (("", "Ends at midnight Eastern.") if q["code"] else (" hidden", ""))
        assert "small[hidden]{display:block!important;visibility:hidden}" in raw
        stats["clock"] += 1
    # Buy goes straight through, so no page carries a place for a second question.
    assert "data-confirm" not in raw and "offer-change" not in raw, path
    check_copy(plain(NODE.sub("", raw)), q, path)
    for text in re.findall(r'<meta [^>]*content="([^"]*)"', raw):
        check_copy(text, q, path)
    for block in SCHEMA.findall(raw):
        for obj in objects(json.loads(block)):
            for value in obj.values():
                if isinstance(value, str):
                    check_copy(value, q, path)
            kind = obj.get("@type")
            if kind in ("SoftwareApplication", "FAQPage", "Answer"):
                stats[kind] += 1
            if kind == "Offer":
                assert obj["priceCurrency"] == "USD"
                key = obj["name"]
                assert key in ("Free", "Pro")
                if key == "Pro":
                    assert q["text"].rstrip(".").lower() + "." in visible(raw), path
                assert Decimal(obj["price"]) * 100 == (0 if key == "Free" else q["cents"])
                assert obj.get("priceValidUntil") == (None if key == "Free" else q["valid"])
                stats[key] += 1
    stats["checks"] += len(NODE.findall(raw)) + raw.count("<span data-offer-copy=") + raw.count("data-ev-price=")
    stats["pages"] += 1


def verify(site, targets, q, icon, baseline):
    assert {p.relative_to(site).as_posix() for p in site.rglob("*.html")} == targets.keys()
    adapter = (site / "checkout-offers.js").read_bytes()
    assert adapter == (ROOT / "site/checkout-offers.js").read_bytes()
    assert (site / "sale-bar.js").read_bytes() == (ROOT / "site/sale-bar.js").read_bytes()
    q["integrity"] = 'integrity="sha384-' + base64.b64encode(hashlib.sha384(adapter).digest()).decode() + '"'
    q["src"] = 'src="/checkout-offers.js?v=' + hashlib.sha256(adapter).hexdigest()[:16] + '"'
    q["inline"] = adapter.decode().split("\n", 1)[1]
    stats, retained = Counter(), Counter()
    for path, links_here in targets.items():
        try:
            counts = Counter()
            page((site / path).read_text(), path, q, links_here, counts)
            stats.update(counts)
            if path in baseline:
                retained.update(counts)
        except AssertionError as exc:
            raise AssertionError((path, exc)) from exc
    # Keep every exact 7314eb262d count for the original documents. The 19
    # former stubs had no priced nodes, schemas or actions. Verify additions
    # on every clock without constraining the size of the current site.
    assert stats["buy"] == stats["checkengine"]
    assert stats["adapter"] == stats["SoftwareApplication"] - 1  # 404
    assert stats["lang en"] == stats["pages"] - 1  # verification file
    for key, n in dict(buy=594, dl=1921, adapter=451, checkengine=594, clock=5, bundle=2,
                       crisp=1, outlier=1, Pro=442, Free=6, SoftwareApplication=452, FAQPage=430).items():
        assert retained[key] == n, (key, retained)
    assert stats["Answer"] and stats["checks"] and stats["links"] and stats["lang en"] >= 514
    llms = re.sub(r"(?m)^> ?", "", (site / "llms.txt").read_text())
    assert not problems(llms, q)
    assert f'Price: {q["text"].rstrip(".")}.' in llms
    assert re.findall(r"Buy applies (\w+) for you", llms) == ([q["code"]] if q["code"] else [])
    if q["code"]:
        assert llms.count(q["code"]) == 1
    check_copy(llms.replace(q["code"] or "", ""), q)
    print("stamp", manifest(site, icon), dict(stats), flush=True)
    return stats


def run():
    if not __debug__:
        raise SystemExit("Assertions required")
    # Scratch builds disable asset rendering. In a minimal Python environment
    # the pinned ICO and its source PNG must still match the serving revision.
    from importlib.util import find_spec
    pillow = find_spec("PIL")
    assert (ROOT / "site/icon.png").read_bytes() == git("show", BASE + ":site/icon.png")
    quote = oracle()
    now = datetime.now(timezone.utc)
    # Retain the original midnight probes as well as both sides of checkout.
    boundaries = EDGES + [end + SECOND for end in EDGES[::2]]
    samples = [now] + sorted({edge + timedelta(milliseconds=delta) for edge in boundaries
                              for delta in (-1001, -1000, -1, 0, 1)})
    expected = [quote(t) for t in samples]
    variants = [quote(t)["labels"] for t in [EDGES[0] - 2 * SECOND, *EDGES]]
    for q in expected:
        q["variants"] = variants
    icon = git("show", BASE + ":site/favicon.ico")
    targets, baseline = inventory()
    sitemap = (ROOT / "site/sitemap.xml").read_bytes()
    previous = git("show", BASE + ":site/sitemap.xml")
    for rev in (BASE, "03dd5a5fc2"):
        assert sitemap_paths(git("show", rev + ":site/sitemap.xml")) <= sitemap_paths(sitemap)
    # The three hubs gained article links. verify_link_graph.py measured
    # the restored graph for /learn/internal-link-equity/. Only those four
    # existing lastmod fields may change. Preserve the other fields too.
    for line in previous.splitlines():
        if re.search(rb'/(?:checks|ai-crawlers|help|learn/internal-link-equity)/</loc>', line):
            line = re.sub(rb"<lastmod>[^<]+", b"<lastmod>2026-12-20", line)
        assert line in sitemap, line
    records = json.loads((ROOT / "data/page-lastmod-checkengine.json").read_text())
    entries = ElementTree.fromstring(sitemap).findall("{*}url")
    assert len(entries) == len(records) == len(sitemap_paths(sitemap)) >= 448
    for entry in entries:
        path = urlsplit(entry.findtext("{*}loc")).path.lstrip("/") + "index.html"
        assert path in targets and records.pop(path)["date"] == entry.findtext("{*}lastmod")
    assert not records
    assert (ROOT / "data/build-id.txt").read_bytes() == git("show", BASE + ":data/build-id.txt")
    assert (ROOT / "scripts/sale-bar.js").read_bytes() == (OPS / "kit/sale-bar/sale-bar.js").read_bytes()
    reference = verify(ROOT / "site", targets, expected[0], icon, baseline)
    subprocess.run([sys.executable, "-B", "scripts/test_checkout_price_parity.py"], cwd=ROOT, check=True)
    subprocess.run(["node", "scripts/test_checkout_handoff.js"], cwd=ROOT, check=True)
    # Demonstrate the price mismatch itself on the serving revision, before
    # comparing script signatures or stamps that also changed in this build.
    for path, key in (("thank-you/index.html", "crisp"), ("pricing/index.html", "bundle"),
                      ("download/index.html", "bundle")):
        old = git("show", BASE + ":site/" + path).decode()
        errors = problems(old, expected[0])
        assert any(f"wrong {key} checkout text" in error for error in errors), (path, errors)
    path = "thank-you/index.html"
    raw = (ROOT / "site" / path).read_text()
    mutated = raw.replace(expected[0]["labels"]["crisp"].rstrip("."), "$0.01 once", 1)
    assert mutated != raw
    try:
        page(mutated, path, expected[0], targets[path], Counter())
    except AssertionError:
        print("Rejected mutated Crisp quote", flush=True)
    else:
        raise AssertionError("Accepted bad quote")
    doubled = raw.replace("</main>", "<p>Pro costs $0.01 once.</p></main>")
    assert doubled != raw
    try:
        page(doubled, path, expected[0], targets[path], Counter())
    except AssertionError:
        print("Rejected simultaneous quotes", flush=True)
    else:
        raise AssertionError("Accepted two prices")
    subprocess.run(["node", "scripts/test_checkout_cache.js"], cwd=ROOT, check=True,
                   text=True, input=json.dumps(dict(edges=[int(t.timestamp() * 1000) for t in EDGES],
                                                    expected=[quote(t) for t in [EDGES[0] - 2 * SECOND, *EDGES]])))
    for at, q in zip(samples, expected):
        print(at.isoformat(), q["code"] or "ALLTHREE", q["lines"], flush=True)
        with tempfile.TemporaryDirectory() as tmp:
            dest = Path(tmp)
            scratch_copy(dest)
            env = environment(dest)
            if pillow:
                env["PYTHONPATH"] += os.pathsep + str(Path(pillow.origin).parents[1])
            env["DOCKET_OFFER_NOW"] = at.isoformat()
            site = dest / "site"
            for p in site.rglob("*.html"):
                p.unlink()
            (site / "llms.txt").unlink()
            subprocess.run([sys.executable, "-B", "-c", CLOCK, at.isoformat()], cwd=dest,
                           env=env, stdout=subprocess.DEVNULL, check=True)
            assert (site / "sitemap.xml").read_bytes() == sitemap
            assert verify(site, targets, q, icon, baseline) == reference
    print("Verified display for all", len(samples), "instants", flush=True)
    if any(q["conflict"] for q in expected):
        raise SystemExit("WAIT: kit/hub and exclusive checkout evidence disagree in the final second")


if __name__ == "__main__":
    run()
