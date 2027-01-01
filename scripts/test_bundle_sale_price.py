#!/usr/bin/env python3
"""Check bundle checkout links, fallback prices, and structured data after building offline."""

from collections import Counter
import csv
import io
import json

import facts
import render
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from test_buy_links_stay_on_our_domain import Anchors, SALE_BAR_TAG
from test_thank_you_review_ask import environment, run, scratch_copy

ROOT = Path(__file__).resolve().parent.parent
BASE = "99fdf2ea9bf003ea4ac919382cfed31e9ab7314c"
BUNDLE = 'https://kerr-affiliate-hub.kerrco.workers.dev/buy/bundle?src='
JSON_LD = re.compile(r'<script type="application/ld\+json">.*?</script>', re.S)
DATE_MODIFIED = re.compile(r'"dateModified": "[0-9-]+"')
PRICING_AUDIT_LINKS = ["/for/agencies/", "/best/white-label-seo-audit-tools/", "/vs/bumblecrawl-alternative/",
                       # 2026-12-21: the page that lists every tool sold once.
                       "/best/seo-audit-software-no-subscription/",
                       # 2026-12-22: the monthly email form links the privacy page.
                       "/legal/privacy/"]
# 2026-12-18: the download page opens with a free Download row, one link for the Mac and one for Windows.
DOWNLOAD_FREE_LINKS = [
    "/dl/?src=download-top-free&to=https://github.com/mattkerr09/docket-site/releases/download/v{release}/Check-Engine-SEO-{release}-arm64.dmg",
    "/dl/?src=download-top-free-win&to=https://github.com/mattkerr09/docket-site/releases/download/v{release}/Check-Engine-SEO-{release}-x64-setup.exe",
]
# 2026-12-22: both pages carry one line with the support address and a link to the support page.
SUPPORT_LINKS = ["mailto:support@checkengineseo.com", "/support/"]
ROUTES = {
    "pricing": ("docket-pricing", "All three apps, Check Engine SEO, Crisp and Outlier,"),
    "download": ("docket-download-bundle", "Or all three of our apps, Check Engine SEO, Crisp and Outlier,"),
}


def normalize_download(href):
    # The reviewed baseline used numeric tags. Resolve its placeholders against the build below.
    match = re.search(r"/releases/download/v(1\.3\.[0-9]+)/([^/?&#]+)", href or "")
    if not match:
        return href
    version, filename = match.groups()
    filename = filename.replace(f"-{version}-", "-{release}-", 1)
    return href[:match.start(1)] + "{release}/" + filename + href[match.end():]


def destinations(raw):
    return Counter(normalize_download(attrs.get("href")) for attrs, _ in Anchors(raw).anchors)


def build_destination(href, download):
    if not href or "/releases/download/v{release}/" not in href:
        return href
    prefix, filename = href.split("v{release}/", 1)
    if filename == "Check-Engine-SEO-{release}-x64-setup.exe":
        tag = facts.win_tag(download)
        version = download.get("win_version") or download["version"]
    else:
        tag, version = download["tag"], download["version"]
    return f"{prefix}{tag}/{filename.replace('{release}', version)}"


def update_check_count(block, base_count, build_count):
    # These are the only catalogue counts printed in the two base pages' JSON-LD.
    for prefix, suffix in (
        ('"description": "Check Engine crawls a website, runs ', ' checks across '),
        ('"featureList": "', ' checks,'),
    ):
        block = block.replace(f"{prefix}{base_count}{suffix}", f"{prefix}{build_count}{suffix}")
    return block


def check_page(destination, route, src, lead, base_count):
    path = f"site/{route}/index.html"
    raw = (destination / path).read_text(encoding="utf-8")
    base = subprocess.check_output(["git", "show", f"{BASE}:{path}"], cwd=ROOT, text=True)
    download = json.loads((destination / "data/download.json").read_text())
    links = Counter(attrs.get("href") for attrs, _ in Anchors(raw).anchors)
    expected = destinations(base)
    # 2026-12-16 (CEO, lever L13): The Index, Best and Fix it left the menu (two copies each: the desktop row and the
    # phone menu), and the footer gained Best and Fix it. /index/ was already in the footer.
    expected.subtract({"/index/": 2, "/best/": 1, "/how-to/": 1})
    expected = +expected
    if route == "pricing":
        expected.update(PRICING_AUDIT_LINKS)
    if route == "download":
        expected.update(DOWNLOAD_FREE_LINKS)
        # 29 Dec 2026 (CEO GO): one line on the download page names two pages a buyer choosing an app reads.
        expected.update({"/best/seo-audit-software-no-subscription/": 1, "/best/free-seo-audit-tools/": 1})
        # 22 Dec 2026: the crawl size section no longer sends a buyer to a rival.
        expected.subtract({"/vs/screaming-frog-alternative/": 1})
        expected = +expected
    expected.update(SUPPORT_LINKS)
    # 22 Dec 2026: the footer's Contact column gained the affiliate program's page.
    expected.update({"https://kerrandcompanyholdings.com/affiliates/": 1})
    # 22 Dec 2026: every footer links the price and the facts page, and /pricing/ names the facts page in its text too.
    expected.update({"/pricing/": 1, "/facts/": 2 if route == "pricing" else 1})
    # 27 Dec: the home header replaces the two menus. For you moved to the footer.
    expected.subtract({"/tools/": 1, "/learn/": 1, "/vs/": 2, "/for/": 1, "/about/": 2})
    expected.update({"/pricing/": 1, "/help/": 1})
    expected = Counter(build_destination(href, download) for href in expected.elements())
    if route == "download" and download.get("win_setup_name") and "win_tag" in download:
        windows_tag = facts.win_tag(download)
        if windows_tag != download["tag"]:
            expected.update([f"https://github.com/mattkerr09/docket-site/releases/download/{windows_tag}/SHA256SUMS"])
    assert links == expected, (path, links - expected, expected - links)
    expected_ld = base.replace(render.OFFER["variants"][0]["checkengine"], render.price_sentence())
    # The structured download URL must match the build's exact release.
    version = download["version"]
    assert re.fullmatch(r"1\.3\.[0-9]+", version)
    base_download = ('"downloadUrl": "https://github.com/mattkerr09/docket-site/releases/download/'
                     'v1.3.169/Check-Engine-SEO-1.3.169-arm64.dmg"')
    expected_ld = expected_ld.replace(base_download, base_download.replace("1.3.169", version))
    paid, = render._price_offers(False)
    original = dict(paid, price=f"{render.PRICE:.2f}")
    original.pop("priceValidUntil", None)
    expected_ld = expected_ld.replace(json.dumps(original), json.dumps(paid))
    expected_blocks = [
        update_check_count(block, base_count, render.N_CHECKS)
        for block in JSON_LD.findall(expected_ld)
    ]
    blocks = JSON_LD.findall(raw)
    if route == "pricing":
        # 22 Dec 2026: the page gained five short questions, which the visible page and this block both carry.
        questions = [json.loads(b.split(">", 1)[1].rsplit("<", 1)[0]) for b in blocks if '"FAQPage"' in b]
        assert len(questions) == 1 and len(questions[0]["mainEntity"]) == 5, path
        blocks = [b for b in blocks if '"FAQPage"' not in b]
    # A vendor price re-read moves dateModified (the date is the page's, not this test's subject); everything else must match.
    assert [DATE_MODIFIED.sub('"dateModified": "-"', block) for block in blocks] == [
        DATE_MODIFIED.sub('"dateModified": "-"', block) for block in expected_blocks], f"{path}: JSON-LD changed"

    assert raw.count(f'href="{BUNDLE}{src}"') == 1, path
    cents = round(render._bundle()["standard_price"] * 100)
    span = f'<span class="offer-slot bundle-slot" data-kc-cta><span data-checkout-price="bundle" data-list-cents="{cents}">{render.OFFER["labels"]["bundle"]}</span></span>'
    assert raw.count(span) == 1, path
    assert f'>{lead} {span}</a>' in raw, path
    assert raw.count(SALE_BAR_TAG) == 1, path


def check_build(destination):
    base_catalogue = subprocess.check_output(
        ["git", "show", f"{BASE}:data/checks.csv"], cwd=ROOT, text=True
    )
    base_count = sum(1 for _ in csv.DictReader(io.StringIO(base_catalogue)))
    for route, (src, lead) in ROUTES.items():
        check_page(destination, route, src, lead, base_count)


def main():
    sample = ('{"description": "Check Engine crawls a website, runs 7 checks across SEO.", '
              '"featureList": "7 checks, PDF report", "other": "7 checks", "count": 7}')
    built = ('{"description": "Check Engine crawls a website, runs 12 checks across SEO.", '
             '"featureList": "12 checks, PDF report", "other": "7 checks", "count": 7}')
    different = sample.replace("7 checks across", "8 checks across").replace("7 checks,", "8 checks,")
    assert update_check_count(sample, 7, 12) == built
    assert update_check_count(different, 7, 12) == different != built
    assert update_check_count(sample, 7, 12) != sample

    link = ('<a href="/dl/?src=download-page&to=https://github.com/mattkerr09/docket-site/'
            'releases/download/v1.3.169/Check-Engine-SEO-1.3.169-arm64.dmg"></a>')
    original = destinations(link)
    assert original == destinations(link.replace("1.3.169", "1.3.170"))
    assert original != destinations(link.replace("github.com", "example.org"))
    assert original != destinations(link.replace("download-page", "download-steps"))
    assert original != destinations(link.replace("arm64", "x86_64"))
    assert original != destinations(link.replace("arm64", "x64-setup"))
    assert original != destinations(link.replace(".dmg", ".exe"))
    assert original != destinations(link + link)
    assert original != destinations("")

    with tempfile.TemporaryDirectory(prefix="test-bundle-sale-price-") as temporary:
        destination = Path(temporary)
        scratch_copy(destination)
        for route in ROUTES:
            (destination / f"site/{route}/index.html").unlink(missing_ok=True)
        run(destination, [sys.executable, "-B", "scripts/build.py"], environment(destination), quiet=True)
        check_build(destination)
    print("Both bundle checkout links, no-script prices, and structured data passed")


if __name__ == "__main__":
    main()
