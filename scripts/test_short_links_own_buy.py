#!/usr/bin/env python3
"""Check the built social redirects and the site's checkout address."""
from html import escape
import json
from pathlib import Path
import re
from xml.etree import ElementTree

SITE = Path(__file__).resolve().parent.parent / "site"
HOME = "https://checkengineseo.com/"
BUY_ENDPOINT = "https://kerr-affiliate-hub.kerrco.workers.dev/buy/docket"


def main() -> None:
    sitemap = ElementTree.parse(SITE / "sitemap.xml")
    urls = {element.text for element in sitemap.findall(".//{*}loc")}
    llms = (SITE / "llms.txt").read_text(encoding="utf-8")
    for slug, platform in (("yt", "youtube"), ("tt", "tiktok"), ("ig", "instagram")):
        raw = (SITE / slug / "index.html").read_text(encoding="utf-8")
        destination = f"{HOME}?utm_source={platform}&utm_medium=social"
        escaped = escape(destination)
        assert '<meta name="robots" content="noindex">' in raw, slug
        assert f'<link rel="canonical" href="{HOME}">' in raw, slug
        assert len(re.findall(r"<script\b", raw, flags=re.I)) == 1, slug
        assert f'<script>location.replace({json.dumps(destination)});</script>' in raw, slug
        assert f'<noscript><meta http-equiv="refresh" content="0; url={escaped}"></noscript>' in raw, slug
        assert f'<a href="{escaped}">' in raw, slug
        assert not re.search(r"<(nav|footer)\b", raw, flags=re.I), slug
        assert f"{HOME}{slug}/" not in urls, slug
        assert f"{HOME}{slug}/" not in llms, slug

    buy = (SITE / "buy/index.html").read_text(encoding="utf-8")
    assert f'id="buy-go" href="{BUY_ENDPOINT}?src=site-buy"' in buy
    assert re.search(rf'<noscript>.*<a [^>]*href="{re.escape(BUY_ENDPOINT)}\?src=site-buy"', buy)
    forwarder = re.search(r'<script id="buy-forward">(.*?)</script>', buy, re.S)
    assert forwarder, "checkout forwarding script is missing"
    assert f"var to = {json.dumps(BUY_ENDPOINT)} + '?' + params.toString();" in forwarder[1]
    assert "location.replace(to);" in forwarder[1]
    offer = json.loads((SITE / "offer.json").read_text(encoding="utf-8"))
    # offer.json is read only by the installed app, and every shipped build (to 1.3.169) accepts a buy_url only when it
    # starts with docketseo.app/buy/ or the hub's /buy/ (docket-app backend/seo_engine/offer.py _BUY_PREFIXES). So it
    # stays the hub address until an app release accepts checkengineseo.com/buy/ too.
    assert offer["buy_url"] == BUY_ENDPOINT
    print("OK: social redirects, offer Buy URL and checkout forwarding")


if __name__ == "__main__":
    main()
