#!/usr/bin/env python3
"""Exercise priced routes with a late, blocked or disabled script and cached HTML."""
from datetime import datetime, timezone
import os
from pathlib import Path
import tempfile

from offer_browser import BUY, ROUTES, SITE, WIDTHS, build, check, instant, pages, playwright, snapshot


def boxes(page):
    return page.locator(BUY + ', main a[href^="/dl/"]:visible').evaluate_all(
        "links => links.map(a => a.getBoundingClientRect().toJSON())")


def exercise(pw, site, ms, mode, built=None):
    expected = snapshot(instant(ms))
    for size in WIDTHS:
        with pages(pw, site, size, ms, mode) as (opened, held, navs, server):
            if mode in ("delay", "cached"):
                assert len(held) == len(ROUTES)
                # Static bytes still carry the build quote. The inline clock
                # must already show the visit quote before the deferred load.
                if built is not None:
                    from verify_offer_matches_clock import problems
                    for route in ROUTES:
                        raw = (site / route.lstrip("/") / "index.html").read_text()
                        assert not problems(raw, snapshot(instant(built))), route
                before = []
                for page in opened:
                    check(page, expected)
                    before.append(boxes(page))
                if mode == "delay":
                    opened[0].wait_for_timeout(3000)
                for route in held:
                    if server:
                        route.continue_()
                    else:
                        route.fulfill(path=site / "checkout-offers.js")
            for i, page in enumerate(opened):
                page.wait_for_load_state("domcontentloaded")
                check(page, expected)
                active = page.evaluate("typeof window.refreshCheckout === 'function'")
                assert active == (mode != "off"), (mode, page.url)
                if mode in ("delay", "cached"):
                    assert before[i] == boxes(page), (page.url, before[i], boxes(page))
            assert not navs, navs
        print("PASS", mode, size, len(ROUTES), "routes", instant(ms))


def main():
    with playwright() as pw:
        clock = os.environ.get("DOCKET_OFFER_NOW")
        now = datetime.fromisoformat(clock.replace("Z", "+00:00")) if clock else datetime.now(timezone.utc)
        for mode in ("delay", "blocked", "off"):
            exercise(pw, SITE, round(now.timestamp() * 1000), mode)
        sales = snapshot()["sales"]
        start, end = sales[0]["starts"], sales[-1]["ends"]
        full = sales[0]["ends"]
        january = sales[1]["starts"]
        with tempfile.TemporaryDirectory() as temp:
            for built, visited in ((start - 1000, start), (end + 1000, start), (start, end + 1000),
                                   (full - 1, full), (january - 1, january), (end - 1, end)):
                cached = build(Path(temp) / str(built), built)
                exercise(pw, cached, visited, "cached", built)


if __name__ == "__main__":
    main()
