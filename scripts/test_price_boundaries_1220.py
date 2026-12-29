#!/usr/bin/env python3
"""Offline display regression. Requires the local read-only price book and Git fixtures.

At each end of a sale (next: 05:00:00 UTC on Feb 1) publish a freshly stamped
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
from importlib.util import find_spec
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from urllib.parse import urlsplit
from xml.etree import ElementTree

from build import page_fingerprint
from test_buy_links_stay_on_our_domain import Anchors
from test_checkout_price_parity import paths as sitemap_paths
from test_thank_you_review_ask import environment, scratch_copy
from offer_clock import snapshot
from verify_offer_matches_clock import NODE, SCHEMA, objects, plain, problems
from verify_structured_data_matches_page import visible

ROOT = Path(__file__).resolve().parents[1]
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


RIVALS = {
    "mac-seo-audit-tool/index.html": "$149 $99 $496",
    "vs/bumblecrawl-alternative/index.html": "$99",
    "vs/crawlraven-alternative/index.html": "$190 $390 $990",
    "best/seo-crawler-for-windows/index.html": "$99 $496 $9.99 $159",
    "best/screaming-frog-alternatives/index.html": "$99",
    "best/seo-audit-software-no-subscription/index.html": "$49 $99 $27",
}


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
        found = [c for c in codes if c.code == name]
        if not found and end < datetime.now(timezone.utc):
            continue  # over, and out of the price book
        code, = found
        assert code.bp == bp and set(APPS).issubset(code.products)
        assert code.ends_at == end
        if name == "NEWYEAR27":
            assert code.starts_at == EDGES[1]

    def amounts(code):
        lines = {key: prices.discounted_price(book.prices[key], code.bp)
                 if code and key in code.products else book.prices[key] for key in APPS}
        # The bundle's own checkout takes 33% off through the New Year sale. Its line names no percentage.
        off = 3300 if code and code.code == "NEWYEAR27" else code.bp if code else 0
        return dict(lines, bundle=sum(prices.discounted_price(book.prices[key], off) for key in APPS) if code else fixed)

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
            if key == "bundle" and name == "NEWYEAR27":  # its own code, so a price without a percentage
                labels[key] = f"only {value} until {until}. Then ${fixed // 100}"
            elif key == "bundle" and not code:
                labels[key] = f"for {value} once"
            else:
                labels[key] = f"{code.bp // 100}% off, only {value} until {until}" if code else f"{value} once."
        # What a buyer pays once this sale ends, from the price book and not from the page's own clock.
        later = ""
        if code:
            after = amounts(next((c for c in codes if prices.is_active(c, calendar[name][1] + SECOND)), None))["checkengine"]
            later = f"Then ${after // 100}.{after % 100:02d}".removesuffix(".00") + "."
        return dict(labels=labels, text=labels["checkengine"], cents=lines["checkengine"], then=later, sale=bool(code),
                    valid=valid, code=name, standard=fixed, lines=lines, conflict=shown != name)
    return quote


def pictures(icon):
    """The icon's three pictures, dot for dot: two versions of Pillow pack the same dots into different bytes."""
    if not find_spec("PIL"):
        return icon
    from PIL import Image
    with Image.open(io.BytesIO(icon)) as ico:
        assert sorted(ico.ico.sizes()) == [(16, 16), (32, 32), (48, 48)]
        return [ico.ico.getimage(size).convert("RGBA").tobytes() for size in sorted(ico.ico.sizes())]


def manifest(site, icon):
    assert pictures((site / "favicon.ico").read_bytes()) == pictures(icon)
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
    """Every page of the current build and its links: a build at another moment changes prices and nothing else."""
    return {file.relative_to(ROOT / "site").as_posix(): links(Anchors(file.read_text()).anchors)
            for file in (ROOT / "site").rglob("*.html")}


def check_copy(text, q, path="llms.txt"):
    rest = " ".join(unescape(text).split()).replace(q["text"].rstrip("."), "")
    # Other sellers' own one-time prices, each only on the page that compares them.
    for price in RIVALS.get(path, "").split():
        rest = rest.replace(price + " once", "")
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
    # Every page with a Buy button carries today's price, as a price or in a sentence; problems() has read the words of both.
    if any(attrs.get("href", "").startswith("/buy/") for attrs, _ in anchors):
        assert 'data-checkout-price="checkengine"' in raw or "<span data-offer-copy=" in raw, (path, "Buy without a price")
        stats["sells"] += 1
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
        # The home page keeps room for its price in its own way: test_new_home_1227.py.
        assert path == "index.html" or '.offer-slot::before' in raw and "grid-area:1/1" in raw
        assert 'integrity="sha384-' in raw and raw.count(q["src"]) == 1
    assert "kc-sale-space" not in raw and 'src="/sale-bar.js"' not in raw
    for hidden, text in re.findall(r'<small data-checkout-time(.*?)>(.*?)</small>', raw):
        assert (hidden, text) == (("", "Ends at midnight Eastern.") if q["code"] else (" hidden", ""))
        # The line keeps its room when it is empty, so nothing moves. The home page's rule is in its own style file.
        assert "small[hidden]{display:block!important;visibility:hidden}" in raw or path == "index.html" and (
            ".offer [data-checkout-time][hidden] { visibility:hidden }" in (ROOT / "site/css/check-engine-home.css").read_text())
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
    if '"SoftwareApplication"' in raw:
        assert ('"name": "Pro"' in raw or '"name":"Pro"' in raw) != (path in NO_PAID_OFFER), (path, "the paid price in its data")
    stats["checks"] += len(NODE.findall(raw)) + raw.count("<span data-offer-copy=") + raw.count("data-ev-price=")
    stats["pages"] += 1


#: Pages that name the app in their data without its paid price: legal pages and pages that only pass a visitor on.
NO_PAID_OFFER = {name + ("" if name.endswith(".html") else "/index.html") for name in (
    "404.html", "bot", "buy", "contact", "dl", "index", "legal/chrome-extension", "legal/privacy", "legal/refunds", "thank-you")}


def verify(site, targets, q, icon):
    assert {p.relative_to(site).as_posix() for p in site.rglob("*.html")} == targets.keys()
    adapter = (site / "checkout-offers.js").read_bytes()
    assert adapter == (ROOT / "site/checkout-offers.js").read_bytes()
    assert (site / "sale-bar.js").read_bytes() == (ROOT / "site/sale-bar.js").read_bytes()
    q["integrity"] = 'integrity="sha384-' + base64.b64encode(hashlib.sha384(adapter).digest()).decode() + '"'
    q["src"] = 'src="/checkout-offers.js?v=' + hashlib.sha256(adapter).hexdigest()[:16] + '"'
    q["inline"] = adapter.decode().split("\n", 1)[1]
    stats = Counter()
    for path, links_here in targets.items():
        try:
            counts = Counter()
            page((site / path).read_text(), path, q, links_here, counts)
            stats.update(counts)
        except AssertionError as exc:
            raise AssertionError((path, exc)) from exc
    # Nearly every page sells, and has the paid price in its data for search engines.
    assert stats["buy"] and stats["sells"] >= 460, stats
    assert stats["adapter"] == stats["SoftwareApplication"] - 1  # 404
    assert stats["Pro"] == stats["SoftwareApplication"] - len(NO_PAID_OFFER), stats
    assert (stats["bundle"], stats["crisp"], stats["outlier"]) == (2, 1, 1), stats
    assert stats["Answer"] and stats["checks"] and stats["links"] and stats["lang en"] >= 514
    llms = re.sub(r"(?m)^> ?", "", (site / "llms.txt").read_text())
    assert not problems(llms, q)
    # The one line in the text file that carries the year, so an assistant reading it later can tell the sale is over.
    year = f', {q["valid"][:4]}' if q["valid"] else ""
    assert f'\nPrice: {q["text"].rstrip(".")}{year}.\n' in llms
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
    pillow = find_spec("PIL")
    quote = oracle()
    now = datetime.now(timezone.utc)
    # Retain the original midnight probes as well as both sides of checkout.
    boundaries = [edge for edge in EDGES + [end + SECOND for end in EDGES[::2]] if edge > now]
    samples = [now] + sorted({edge + timedelta(milliseconds=delta) for edge in boundaries
                              for delta in (-1001, -1000, -1, 0, 1)})
    expected = [quote(t) for t in samples]
    variants = [quote(t)["labels"] for t in [EDGES[0] - 2 * SECOND, *EDGES]]
    for q in expected:
        q["variants"] = variants
    icon = (ROOT / "site/favicon.ico").read_bytes()
    targets = inventory()
    sitemap = (ROOT / "site/sitemap.xml").read_bytes()
    records = json.loads((ROOT / "data/page-lastmod-checkengine.json").read_text())
    entries = ElementTree.fromstring(sitemap).findall("{*}url")
    assert len(entries) == len(records) == len(sitemap_paths(sitemap)) >= 448
    today = set()  # the addresses that carry the build's day
    for entry in entries:
        path = urlsplit(entry.findtext("{*}loc")).path.lstrip("/") + "index.html"
        # A page keeps its recorded date while its own words stand; one whose words changed since carries the build's day.
        record, dated = records.pop(path), entry.findtext("{*}lastmod")
        same = page_fingerprint((ROOT / "site" / path).read_text(encoding="utf-8")) == record["hash"]
        assert path in targets
        assert dated == record["date"] if same else record["date"] <= dated <= now.date().isoformat(), (path, record, dated)
        if not same:
            today.add(entry.findtext("{*}loc"))
    assert not records

    def dates(raw, day):
        """Every address with its date, the build's day written as a word: a build on another day carries that day."""
        rows = [(e.findtext("{*}loc"), e.findtext("{*}lastmod")) for e in ElementTree.fromstring(raw).findall("{*}url")]
        return [(loc, "the build's day" if loc in today and date == day else date) for loc, date in rows]
    sitemap_dates = dates(sitemap, max((e.findtext("{*}lastmod") for e in entries if e.findtext("{*}loc") in today), default=""))
    assert (ROOT / "scripts/sale-bar.js").read_bytes() == (OPS / "kit/sale-bar/sale-bar.js").read_bytes()
    reference = verify(ROOT / "site", targets, expected[0], icon)
    subprocess.run([sys.executable, "-B", "scripts/test_checkout_price_parity.py"], cwd=ROOT, check=True)
    subprocess.run(["node", "scripts/test_checkout_handoff.js"], cwd=ROOT, check=True)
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
            assert dates((site / "sitemap.xml").read_bytes(), at.date().isoformat()) == sitemap_dates
            assert verify(site, targets, q, icon) == reference
    print("Verified display for all", len(samples), "instants", flush=True)
    if any(q["conflict"] for q in expected):
        raise SystemExit("WAIT: kit/hub and exclusive checkout evidence disagree in the final second")


if __name__ == "__main__":
    run()
