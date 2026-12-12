#!/usr/bin/env python3
"""Check bundle checkout links, fallback prices, and structured data after building offline."""

from collections import Counter
from pathlib import Path
import re
import subprocess
import sys
import tempfile

from test_buy_links_stay_on_our_domain import Anchors
from test_thank_you_review_ask import environment, run, scratch_copy

ROOT = Path(__file__).resolve().parent.parent
BASE = "99fdf2ea9bf003ea4ac919382cfed31e9ab7314c"
BUNDLE = 'https://kerr-affiliate-hub.kerrco.workers.dev/buy/bundle?src='
JSON_LD = re.compile(r'<script type="application/ld\+json">.*?</script>', re.S)
PRICING_AUDIT_LINKS = ["/for/agencies/", "/best/white-label-seo-audit-tools/"]
ROUTES = {
    "pricing": ("docket-pricing", "All three apps, Check Engine SEO, Crisp and Outlier,"),
    "download": ("docket-download-bundle", "Or all three of our apps, Check Engine SEO, Crisp and Outlier,"),
}


def destinations(raw):
    return Counter(attrs.get("href") for attrs, _ in Anchors(raw).anchors)


def check_page(destination, route, src, lead):
    path = f"site/{route}/index.html"
    raw = (destination / path).read_text(encoding="utf-8")
    base = subprocess.check_output(["git", "show", f"{BASE}:{path}"], cwd=ROOT, text=True)
    links = destinations(raw)
    expected = destinations(base)
    if route == "pricing":
        expected.update(PRICING_AUDIT_LINKS)
    assert links == expected, (path, links - expected, expected - links)
    assert JSON_LD.findall(raw) == JSON_LD.findall(base), f"{path}: JSON-LD changed"

    assert raw.count(f'href="{BUNDLE}{src}"') == 1, path
    span = '<span data-checkout-price="bundle" data-list-cents="7900">for $79 once</span>'
    assert raw.count(span) == 1, path
    assert f'>{lead} {span}</a>' in raw, path
    assert 'src="/sale-bar.js" data-app="checkengine"' in raw, path


def main():
    with tempfile.TemporaryDirectory(prefix="test-bundle-sale-price-") as temporary:
        destination = Path(temporary)
        scratch_copy(destination)
        for route in ROUTES:
            (destination / f"site/{route}/index.html").unlink(missing_ok=True)
        run(destination, [sys.executable, "-B", "scripts/build.py"], environment(destination), quiet=True)
        for route, (src, lead) in ROUTES.items():
            check_page(destination, route, src, lead)
    print("Both bundle checkout links, no-script prices, and structured data passed")


if __name__ == "__main__":
    main()
