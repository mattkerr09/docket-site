"""Check the sale bar script and its place on the published pages."""

import base64
import hashlib
from pathlib import Path
import re


SITE = Path(__file__).resolve().parent.parent / "site"
DIGEST = base64.b64encode(hashlib.sha384((SITE / "checkout-offers.js").read_bytes()).digest()).decode()
# A cache key is required for these exact bytes in addition to SRI.
VERSION = hashlib.sha256((SITE / "checkout-offers.js").read_bytes()).hexdigest()[:16]
OFFER_URL = f"/checkout-offers.js?v={VERSION}"
TAG = f'<script src="{OFFER_URL}" data-app="checkengine" defer integrity="sha384-{DIGEST}"></script>'
REDIRECT = re.compile(r'<meta\b[^>]*\bhttp-equiv\s*=\s*["\']?refresh\b', re.I)
TRAILING_ROBOTS = '<meta name="robots" content="noindex,follow">\n'


def test_sale_bar_tag():
    assert (SITE / "sale-bar.js").is_file(), "site/sale-bar.js is missing"

    from offer_clock import browser_script, legacy_script, snapshot
    offer = snapshot()
    assert (SITE / "checkout-offers.js").read_text() == browser_script(offer)
    assert (SITE / "sale-bar.js").read_text() == legacy_script(offer)

    for page in sorted(SITE.rglob("*.html")):
        path = page.relative_to(SITE)
        raw = page.read_text(encoding="utf-8")
        assert "sale-bar.js" not in raw, path  # No second banner above the inline offer.
        parts = {part.lower() for part in path.with_suffix("").parts}
        if {"thankyou", "thanks", "404"}.intersection(parts):
            assert "checkout-offers.js" not in raw, path
            continue
        if "</head>" not in raw.lower() or REDIRECT.search(raw):
            continue
        assert raw.count(TAG) == 1, f"{path}: expected one sale bar tag"
        assert raw.count("checkout-offers.js") == 1, f"{path}: extra sale bar reference"
        head = re.split(r"</head>", raw, maxsplit=1, flags=re.I)[0]
        if 'class="checkout-cta"' in raw:
            hub_tag = '<script src="https://kerr-affiliate-hub.kerrco.workers.dev/snippet.js" defer></script>'
            assert head.index(TAG) < head.index(hub_tag), f"{path}: load the offer before the hub script"
        else:
            assert head.removesuffix(TRAILING_ROBOTS).endswith(f"\n{TAG}\n"), path


if __name__ == "__main__":
    test_sale_bar_tag()
    print("Sale bar tag check passed")
