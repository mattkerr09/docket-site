#!/usr/bin/env python3
"""Price words on every page, just before the sale ends and just after. Both builds stay in scratch."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
from unittest.mock import patch

import render as R
from test_measured_answers import Visible
from build import APP_LIST_PRICE_CENTS
from offer_clock import snapshot
from test_rename_brand import Page, json_values
from test_sitewide_copy import without_llms_discounts
from verify_structured_data_matches_page import blocks as schema_blocks, visible

ROOT = Path(__file__).resolve().parent.parent
# Keep recorded image-compression ranges and decimal research figures.
STALE_PROMO = re.compile(r"(?<![\d.\u2013-])50%|\d+%\s*off|Black Friday|\b(?:sale price|launch price|half price)\b", re.I)
PAY4 = re.compile(r"Klarna|Afterpay|four payments|pay in four|instalment|(?:4|four)\s*[×x]\s*\$", re.I)


# 20 Nov 2026 (batch 3, the /best/ comparisons): a RIVAL's own displayed sale price may be named when it is dated, never ours.
# Only these two exact phrases, as the WordPress plugins page writes them, are let through; our own sale wording still has to be the
# model-built sentence.
RIVAL_SALE_PHRASES = ("Black Friday price shown on 20 November 2026", "the displayed Black Friday price",
                      # 21 Nov 2026 re-read of CrawlRaven's own pricing page: its Black Friday code, dated, on its page only.
                      "with a Black Friday code until 30 November 2026", "its Black Friday code until 30 November 2026",
                      "a Black Friday banner offers 50 percent off the lifetime plans with a code until Cyber Monday, 30 November 2026")


# The one standing offer that is not a sale: an owner's code for a second app, in these exact words on the home page.
OWNER_OFFER = "Already own one of our apps? 25% off your second: its thank-you page shows your code, good for 60 days."


def stale_promo(text, offer):
    # Only today's own sale line, word for word, may carry promotional wording.
    for label in offer["labels"].values() if offer["sale"] else ():
        text = text.replace(label.rstrip("."), "")
    for phrase in RIVAL_SALE_PHRASES:
        text = text.replace(phrase, "")
    return STALE_PROMO.search(text)


def stale_list_price(text):
    return re.search(r"(?<!SEOptimer Max )\$59(?![\d.])(?! a month)(?!/mo)", text)


def scratch(destination):
    for directory in ("scripts", "data", "site", "docs"):
        source = ROOT / directory
        if directory == "docs" and not source.is_dir():
            continue
        shutil.copytree(source, destination / directory,
                        ignore=shutil.ignore_patterns("__pycache__", "*.env"))
    worker = Path("workers/ai-crawler-check")
    shutil.copytree(ROOT / worker / "src", destination / worker / "src",
                    ignore=shutil.ignore_patterns(".env*", "*.env"))
    shutil.copy2(ROOT / worker / "package.json", destination / worker / "package.json")


def current_copy(raw, path):
    page = Page(raw)
    return " ".join(" ".join(page.words).split()), page.json_ld


def check_site(site, offer):
    sale, labels = offer["sale"], offer["labels"]
    price = offer["text"].rstrip(".") + "."
    line = price + " " + offer["then"] if sale else price
    for route in ("pricing", "download"):
        text = Visible((site / route / "index.html").read_text()).text()
        assert labels["bundle"] in text, (route, labels["bundle"])
        assert "bought apart" not in text and "$107" not in text, route
        assert not stale_list_price(text), route
    thanks = visible((site / "thank-you/index.html").read_text())
    for app in ("crisp", "outlier"):
        assert labels[app].rstrip(".").lower() in thanks, (app, labels[app])
    price_pages = lines = 0
    for path in sorted(site.rglob("*.html")):
        raw = path.read_text()
        text, blocks = current_copy(raw, path)
        assert not re.search(r"\bMatt\b", raw), path
        if 'class="byline"' in raw:
            assert "By Matthew Kerr" in text, path
        for block in blocks:
            if "author" in block:
                assert block["author"]["name"] == "Matthew Kerr", path
        assert "data-founding" not in raw, path
        if path == site / "index.html":
            assert text.count(OWNER_OFFER) == 1
            text = text.replace(OWNER_OFFER, "")
        for value in (text, *(value for block in blocks for value in json_values(block))):
            found = stale_promo(value, offer)
            assert not found, (path, value[max(0, found.start() - 80):found.end() + 80])
            assert not PAY4.search(value), (path, PAY4.search(value))
        app = next((block for block in schema_blocks(raw) if block.get("@type") == "SoftwareApplication" and "offers" in block), None)
        if app:
            paid = [each for each in app["offers"] if each["price"] != "0"]
            assert [(each["price"], each.get("priceValidUntil")) for each in paid] == [
                (f'{offer["cents"] / 100:.2f}', offer["valid"])], (path, paid)
            price_pages += 1
        if path == site / "index.html":
            near = re.findall(r'<strong data-checkout-price="checkengine">([^<]+)</strong>', raw)
            assert near and {each.rstrip(".") for each in near} == {price.rstrip(".")}, near
        for shown in re.findall(r'<p class="price-line"[^>]*>(.*?)</p>', raw, re.S):
            words = " ".join(re.sub(r"<[^>]+>", "", shown).split())
            assert words == line, (path, words)
            lines += 1
    assert lines > 300 and price_pages > 400, (lines, price_pages)
    raw_llms = re.sub(r"(?m)^> ?", "", (site / "llms.txt").read_text())
    llms = " ".join(raw_llms.split())
    assert "written by Matthew Kerr" in llms and not re.search(r"\bMatt\b", llms)
    assert price.rstrip(".") in llms
    assert not stale_promo(" ".join(without_llms_discounts(raw_llms).split()), offer)
    assert not PAY4.search(llms)
    # Installed copies up to 1.3.161 read this file. It never names a sale: they show the list price alone.
    assert json.loads((site / "offer.json").read_text()) == {
        "schema": 1, "price_cents": APP_LIST_PRICE_CENTS,
        "checkout_price_cents": offer["list"], "currency": "USD",
        "later_price_cents": offer["list"], "later_from": R.FOUNDING_ENDS_AT[:10],
        "instalments": None, "refund_days": R.REFUND_DAYS, "checkout_url": R.CHECKOUT,
        "buy_url": R.HUB + "/buy/docket",
        "sample_report_url": R.APP_SAMPLE_REPORT_URL if R.HAS_SAMPLE else None,
        "founding": None, "after_launch": None,
    }
    return price_pages, lines


CLOCK_BUILD = """
import datetime, runpy, sys
from unittest.mock import patch
instant = datetime.datetime.fromisoformat(sys.argv[1])
class Clock(datetime.datetime):
    @classmethod
    def now(cls, tz=None):
        return instant.astimezone(tz) if tz is not None else instant.replace(tzinfo=None)
sys.path.insert(0, 'scripts')
with patch('datetime.datetime', Clock):
    runpy.run_path('scripts/build.py', run_name='__main__')
"""


def build_at(destination, moment, env):
    result = subprocess.run([sys.executable, '-c', CLOCK_BUILD, moment.isoformat()],
                            cwd=destination, env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


def check_comparisons(site):
    from articles import comparisons as C, pages, mac_options as M, white_label as W
    import facts as F
    assert pages._SF_MONTHS == -(-R.LATER_PRICE * 12 // F.rival_annual_low("screaming-frog"))
    assert C._SEM_WEEKS == round(R.LATER_PRICE / (int(C._SEM_LO) * 12 / 52))
    assert C._months_past_docket(C._SEOPT_LO) == R.LATER_PRICE // C._SEOPT_LO + 1
    assert M._more_than_docket(1000) == f"at least {M._usd(1000 - R.LATER_PRICE)} more"
    with patch.object(W, "render", side_effect=lambda **kwargs: kwargs):
        body = W.white_label_tools()["body"]
    # 20 Nov 2026 (batch 3, no ranking): the white-label page is now a plain comparison of stated facts and no longer says how
    # much cheaper Check Engine is than the cheapest rival, so that derived saving is gone. The guard that matters stays: the page
    # carries no hand-typed Check Engine price, no old list price and no bought-apart total.
    leftover = re.search(r"bought apart|\$59(?![\d.])", body)
    assert not leftover, ("white label page carries an old Check Engine price", body[max(0, leftover.start() - 100):leftover.end() + 60] if leftover else "")
    download = visible((site / "download/index.html").read_text())
    assert f"less than {pages._SF_MONTHS} months of screaming frog" in download
    semrush = visible((site / "vs/semrush-site-audit-alternative/index.html").read_text())
    assert f"roughly {C._SEM_WEEKS} week" in semrush
    seoptimer = visible((site / "vs/seoptimer-alternative/index.html").read_text())
    assert f"from month {C._months_past_docket(C._SEOPT_LO)} it has cost more" in seoptimer
    mac = visible((site / "mac-seo-audit-tool/index.html").read_text())
    for _, _, _, _, saving in M._cost_rows():
        if saving.startswith("at least"):
            assert saving.lower() in mac, saving
    # Changing checkout PRICE must never move the comparison arithmetic.
    with patch.object(R, "PRICE", 79):
        assert R.agency_multiple("webfx-audit") == int(R.AGENCIES["webfx-audit"]["amount"]) // R.LATER_PRICE


def main():
    assert R.LATER_PRICE == R.PRICE
    for name in ('PAY4', 'PAY4_BUY', 'PAY4_FOUNDING', 'BNPL_NOTE', 'BNPL_NOTE_HTML'):
        assert getattr(R, name) == '', name
    assert 'data-pay4' not in R.FOUNDING_MOUNT
    # Words from an ended sale, another percentage or paying in parts are caught beside today's own line.
    today = snapshot()
    for bad in ("50% off", "26% off, only $28.47", "Black Friday", "the launch price"):
        assert stale_promo(today["text"] + " " + bad, today), bad
    assert not stale_promo(today["text"] + " " + today["then"], today)
    ending = max(row["ends"] for row in today["sales"]) / 1000
    expiry = datetime.fromtimestamp(ending, timezone.utc)
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', SITE_BRAND='checkengine', TZ='UTC',
               DOCKET_SKIP_BRAND_ASSETS='1')
    env.pop('DOCKET_DEPLOY', None)
    with tempfile.TemporaryDirectory(prefix='test-launch-price-') as temporary:
        destination = Path(temporary)
        scratch(destination)
        for opened, moment in ((True, expiry - timedelta(seconds=1)), (False, expiry + timedelta(seconds=1))):
            env['DOCKET_OFFER_NOW'] = moment.isoformat()
            build_at(destination, moment, env)
            offer = snapshot(moment)
            assert bool(offer["sale"]) == opened
            counts = check_site(destination / 'site', offer)
            print(f'PASS {counts[0]} priced pages, {counts[1]} price lines, sale open={opened}')
        check_comparisons(destination / 'site')
        for script, args in (
            ('verify_price_claims.py', []), ('verify_founding_offer.py', ['--offline']), ('verify_offer_matches_clock.py', []),
            ('verify_structured_data_matches_page.py', []), ('verify_numbers.py', []),
            ('test_sitewide_copy.py', []), ('test_live_site_fixes.py', []), ('lint.py', ['site']),
        ):
            result = subprocess.run([sys.executable, 'scripts/' + script, *args], cwd=destination,
                                    env=env, capture_output=True, text=True)
            assert result.returncode == 0, script + '\n' + result.stdout + result.stderr
            print(f'PASS python3 scripts/{script}' + (' ' + ' '.join(args) if args else ''))
    print('PASS sale cutoff, consistent sale and list prices, app offers and no expired instalment claims')


if __name__ == "__main__":
    main()
