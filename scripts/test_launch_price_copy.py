#!/usr/bin/env python3
"""Offline launch-copy gate. Generated files and worker build output stay in scratch."""
from __future__ import annotations

from datetime import datetime, timedelta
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
from test_rename_brand import Page, json_values
from test_sitewide_copy import without_llms_discounts
from verify_structured_data_matches_page import blocks as schema_blocks, visible

ROOT = Path(__file__).resolve().parent.parent
BASE = "31f4693d7f73a39d7dc155f5d544ef62bb486132"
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


def stale_promo(text):
    # Only the exact model-built sale sentence is allowed to carry promotional wording.
    for phrase in RIVAL_SALE_PHRASES:
        text = text.replace(phrase, "")
    return STALE_PROMO.search(text.replace(R.founding_price_sentence(), "")
                             if R.FOUNDING_OPEN else text)


def stale_list_price(text):
    # The bundle costs $79 after this sale. Do not mistake its labelled
    # amount for the obsolete single-app list price this check guards against.
    bundle = R._bundle()
    amount = R._usd(bundle["standard_price"])
    for allowed in (f"{amount} together", f"through {R.FOUNDING_END_DAY_US}, then {amount}",
                    f"From {R.FOUNDING_AFTER_DAY} it is {amount}"):
        text = text.replace(allowed, "")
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


def baseline(path):
    return subprocess.check_output(["git", "show", f"{BASE}:{path}"], cwd=ROOT)


def current_copy(raw, path):
    # Historical prices describe past bugs. Check each exact release record
    # before excluding it from checks of current prices and instalment claims.
    if path.as_posix().endswith("learn/what-docket-got-wrong/index.html"):
        from articles import corrections
        import brand
        for entry in corrections.load():
            section = brand.html(corrections._entry(entry))
            assert section in raw, (path, entry["release"])
            raw = raw.replace(section, "", 1)
    page = Page(raw)
    return " ".join(" ".join(page.words).split()), page.json_ld


def check_site(site, model, opened):
    price = model['price_sentence']()
    bundle = R._bundle()
    regular_bundle = R._usd(bundle['standard_price'])
    end = model['FOUNDING_END_DAY_US']
    bundle_text = (f"{R._usd(bundle['founding_price'])} once through {end}. Then {regular_bundle}."
                   if opened else f"{regular_bundle} once.")
    for route in ("pricing", "download"):
        text = Visible((site / route / 'index.html').read_text()).text()
        assert bundle_text in text, (route, bundle_text)
        assert "bought apart" not in text and "$107" not in text, route
        assert not stale_list_price(text), route
    thanks = visible((site / "thank-you/index.html").read_text())
    for app in ('Crisp', 'Outlier'):
        regular = R._usd(bundle['list_prices'][app])
        expected = (f"{R._usd(bundle['sale_prices'][app])} through {end}, then {regular}"
                    if opened else f"{regular} once")
        assert expected.lower() in thanks, (app, expected)
    help_line = Visible(model['CHECKOUT_HELP']).text()
    assert bool(help_line) == opened
    if opened:
        assert 'no code to type' in help_line
    price_pages = heroes = fallback_count = 0
    price_line = re.compile(r'<p class="price-line"[^>]*>(.*?)</p>', re.S)
    for path in sorted(site.rglob('*.html')):
        raw = path.read_text()
        text, blocks = current_copy(raw, path)
        assert not re.search(r'\bMatt\b', raw), path
        if 'class="byline"' in raw:
            assert 'By Matthew Kerr' in text, path
        for block in blocks:
            if 'author' in block:
                assert block['author']['name'] == 'Matthew Kerr', path
        for _, attrs in Page(raw).tags:
            if 'data-founding' in attrs:
                assert opened and 'data-ref' not in attrs and 'data-pay4' not in attrs, path
                assert attrs['data-was'] == R.LATER_STR and attrs['data-now'] == R.FOUNDING_NOW, path
        if help_line:
            fallback_count += text.count(help_line)
        for value in (text, *(value for block in blocks for value in json_values(block))):
            assert not stale_promo(value.replace(price, '') if opened else value), (path, value)
            assert not PAY4.search(value), (path, value)
        app = next((block for block in schema_blocks(raw) if block.get('@type') == 'SoftwareApplication' and 'offers' in block), None)
        if app:
            paid = [offer for offer in app['offers'] if offer['price'] != '0']
            assert paid == model['_price_offers'](False), (path, paid)
            price_pages += 1
        if path == site / 'index.html':
            hero = re.search(r'<section class="hero-sec">.*?</section>', raw, re.S)
            assert hero, 'missing home hero'
            hero_prices = re.findall(r'<strong data-checkout-price="checkengine">([^<]+)</strong>', hero[0])
            assert hero_prices == [price]
            raw = raw.replace(hero[0], '', 1)
            heroes += 1
        for line in price_line.findall(raw):
            assert visible(line) == price.lower(), (path, line)
            heroes += 1
    assert heroes > 100 and price_pages > 400, (heroes, price_pages)
    raw_llms = re.sub(r'(?m)^> ?', '', (site / 'llms.txt').read_text())
    llms = ' '.join(raw_llms.split())
    assert 'written by Matthew Kerr' in llms and not re.search(r'\bMatt\b', llms)
    assert price in llms
    promo_copy = ' '.join(without_llms_discounts(raw_llms).split())
    assert not stale_promo(promo_copy.replace(price, '') if opened else promo_copy)
    assert not PAY4.search(llms)
    if opened:
        assert help_line in llms
        fallback_count += llms.count(help_line)
    offer = json.loads((site / 'offer.json').read_text())
    assert offer == {
        'schema': 1, 'price_cents': APP_LIST_PRICE_CENTS,
        'checkout_price_cents': R.PRICE * 100, 'currency': 'USD',
        'later_price_cents': R.LATER_PRICE * 100, 'later_from': R.FOUNDING_ENDS_AT[:10],
        'instalments': None, 'refund_days': R.REFUND_DAYS, 'checkout_url': R.CHECKOUT,
        'buy_url': R.HUB + '/buy/docket',
        'sample_report_url': R.APP_SAMPLE_REPORT_URL if R.HAS_SAMPLE else None,
        'founding': {'price_cents': R.PRICE * 100 - R.FOUNDING_OFF_CENTS,
                     'instalment_cents': None, 'code': R.FOUNDING_CODE,
                     'label': f'{R.SALE_NAME}, through {end}', 'ends_at': R.FOUNDING_ENDS_AT} if opened else None,
        'after_launch': {'price_cents': R.LATER_PRICE * 100, 'from': R.FOUNDING_AFTER_DAY,
                         'description': f'From {R.FOUNDING_AFTER_DAY}: {R.LATER_STR}.'} if opened else None,
    }, offer
    return price_pages, heroes, fallback_count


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
    home = visible((site / "index.html").read_text())
    assert f"at least {R.agency_multiple('webfx-audit')} check engine licenses" in home
    mac = visible((site / "mac-seo-audit-tool/index.html").read_text())
    for _, _, _, _, saving in M._cost_rows():
        if saving.startswith("at least"):
            assert saving.lower() in mac, saving
    # Changing checkout PRICE must never move the comparison arithmetic.
    with patch.object(R, "PRICE", 79):
        assert R.agency_multiple("webfx-audit") == int(R.AGENCIES["webfx-audit"]["amount"]) // R.LATER_PRICE


def main():
    assert R.LATER_PRICE == R.PRICE
    assert R.FOUNDING_NOW == f"${(R.PRICE * 100 - R.FOUNDING_OFF_CENTS) / 100:.2f}"
    assert not R.BNPL_FOUNDING_OK
    for name in ('PAY4', 'PAY4_BUY', 'PAY4_FOUNDING', 'BNPL_NOTE', 'BNPL_NOTE_HTML'):
        assert getattr(R, name) == '', name
    assert 'data-pay4' not in R.FOUNDING_MOUNT
    # 20 Nov 2026 (Matthew, 13:04:44Z: no page says "November price"): the history keeps the $29.50 fact as "the earlier $29.50 price".
    expected_history = baseline("data/corrections.json").replace(b"launch-price", b"offer").replace(
        b"launch price", b"November price").replace(b"the $29.50 November price", b"the earlier $29.50 price").replace(
        b"November price", b"earlier price")
    # 21 Nov 2026 (Quality Desk, Matthew 20 Nov: no was price anywhere): the history no longer prints our retired figures.
    for old, new in ((b'quoted $59 once or 4 x $14.75 and nothing else at the earlier $29.50 price; only the box further down gave the earlier price.', b'quoted the full list price and its four payments and nothing else; only the box further down gave the lower price a buyer would pay.'),):
        expected_history = expected_history.replace(old, new)
    for old, new in ((b"the command line's footer quoted $59 once or 4 x $14.75 at the earlier $29.50 price in the app.", b"the command line's footer quoted the full list price and its four payments, not the lower price the app showed."),):
        expected_history = expected_history.replace(old, new)
    for old, new in ((b'The app quoted the old price after Docket became $59', b'The app quoted the old price after the list price changed'),):
        expected_history = expected_history.replace(old, new)
    for old, new in ((b"On 2 November Docket's price became $59 once.", b'On 2 November the list price changed.'),):
        expected_history = expected_history.replace(old, new)
    for old, new in ((b'The price change itself: the website moved to $59 the same day,', b'The price change itself: the website moved to the new price the same day,'),):
        expected_history = expected_history.replace(old, new)
    for old, new in ((b"A price under the checkout's $50.01 minimum for paying in four, such as the earlier $29.50 price, is shown", b"A price under the checkout's $50.01 minimum for paying in four is shown"),):
        expected_history = expected_history.replace(old, new)
    assert (ROOT / "data/corrections.json").read_bytes() == expected_history
    assert (ROOT / "scripts/articles/corrections.py").read_bytes() == baseline("scripts/articles/corrections.py")
    expiry = datetime.fromisoformat(R.FOUNDING_ENDS_AT.replace('Z', '+00:00'))
    env = dict(os.environ, PYTHONDONTWRITEBYTECODE='1', SITE_BRAND='checkengine', TZ='UTC',
               DOCKET_SKIP_BRAND_ASSETS='1')
    env.pop('DOCKET_DEPLOY', None)
    env['DOCKET_OFFER_NOW'] = expiry.isoformat()
    with tempfile.TemporaryDirectory(prefix='test-launch-price-') as temporary:
        destination = Path(temporary)
        scratch(destination)
        for opened, moment in ((True, expiry - timedelta(seconds=1)), (False, expiry)):
            build_at(destination, moment, env)
            assert R.founding_open(moment) == opened
            with patch.multiple(R, FOUNDING_OPEN=opened, OFFER=R.snapshot(expiry),
                                PRICE_COMPACT=R.OFFER["variants"][0]["checkengine"].rstrip(".")), patch.object(
                    R, 'PRICE_TODAY', R.PRICE - R.FOUNDING_OFF_CENTS / 100 if opened else R.PRICE):
                model = dict(vars(R), CHECKOUT_HELP=(
                    'The Buy button applies the sale for you; there is no code to type.' if opened else ''))
                counts = check_site(destination / 'site', model, opened)
            print(f'PASS {counts[0]} priced pages, {counts[1]} price blocks, {counts[2]} checkout help lines, sale open={opened}')
        with patch.object(R, "PRICE_TODAY", R.PRICE):
            check_comparisons(destination / 'site')
        for script, args in (
            ('verify_price_claims.py', []), ('verify_founding_offer.py', ['--offline']),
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
