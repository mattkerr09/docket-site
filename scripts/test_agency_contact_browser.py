"""Run outside the build sandbox with python3.11 -B scripts/test_agency_contact_browser.py."""
import time
from unittest.mock import patch

import offer_browser
from test_sale_bar_tag import OFFER_URL
from test_agency_contact import NAME
from test_offer_five_ways_1216 import boxes


def check_width(pw, width):
    now = int(time.time() * 1000)
    with offer_browser.pages(pw, offer_browser.SITE, (width, 800), now, "delay") as (opened, held, buys, server):
        page, = opened
        script, = held
        link = page.get_by_role("link", name=NAME, exact=True)
        assert link.is_visible() and link.get_attribute("href") == "/contact/"
        lines = link.evaluate("a => Array.from(a.getClientRects(), r => [r.left, r.right])")
        assert lines and all(0 <= left < right <= width for left, right in lines), (width, lines)
        assert width != 320 or len(lines) > 1

        before = boxes(page)
        assert page.locator(offer_browser.BUY).is_visible()
        assert page.locator('main a[href^="/dl/"]:visible').count()
        if server:
            script.continue_()
        else:
            script.fulfill(path=offer_browser.SITE / "checkout-offers.js")
        page.wait_for_load_state("domcontentloaded")
        assert page.evaluate("typeof window.refreshCheckout === 'function'")
        assert boxes(page) == before, width

        page.locator('article a[href="/best/white-label-seo-audit-tools/"]').last.focus()
        page.keyboard.press("Tab")
        assert link.evaluate("a => a.matches(':focus-visible')")
        page.keyboard.press("Tab")
        assert page.locator('main a[href^="/dl/"]:focus').count() == 1
        page.keyboard.press("Shift+Tab")
        assert link.evaluate("a => a === document.activeElement")
        # Let the destination load normally after delaying the agency page's script.
        page.route("**" + OFFER_URL, lambda route: route.fulfill(path=offer_browser.SITE / "checkout-offers.js"))
        page.keyboard.press("Enter")
        page.wait_for_url("**/contact/")
        assert page.get_by_role("heading", name="Contact", level=1, exact=True).is_visible()
        assert not buys
        print("PASS agency contact", width)


if __name__ == "__main__":
    with patch.object(offer_browser, "ROUTES", ("/for/agencies/",)), offer_browser.playwright() as browser:
        for width in (320, 375, 390, 430, 1280):
            check_width(browser, width)
