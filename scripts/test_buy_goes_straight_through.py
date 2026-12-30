#!/usr/bin/env python3
"""One press on Buy opens checkout, even when this page still shows an amount that has ended.

The case that matters: the visitor's page shows the sale price, the sale ends, and checkout is already at
full price. The press must reach checkout with no second question, and it must not carry the old amount,
because checkout charges the price that is current when it opens.

This serves the built site on a loopback address and answers the checkout address itself. Nothing is
bought and no request leaves the computer.
"""
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import re
import threading
from urllib.parse import parse_qs, urlsplit

from offer_browser import BUY, OWN, SITE, WIDTHS, instant, launch_sealed, playwright, snapshot

HUB = "https://kerr-affiliate-hub.kerrco.workers.dev/buy/docket"
STEP = re.compile(r'The price changed\.|Tap Buy again|data-confirm|offer-change|quote=|checkoutRevision')
START = ("/", "/pricing/", "/vs/screaming-frog-alternative/")


class Local(SimpleHTTPRequestHandler):
    def log_message(self, *args):
        pass


def served_files_have_no_step():
    files = [p for p in SITE.rglob("*") if p.suffix in (".html", ".js")]
    assert len(files) > 400, len(files)
    found = [str(p.relative_to(SITE)) for p in files if STEP.search(p.read_text(encoding="utf-8", errors="replace"))]
    assert not found, found[:10]
    print("PASS no second question in", len(files), "served files")


def shown(page):
    """The first of our own prices on the page. A comparison page marks it as a sentence, a price box as a price."""
    return page.locator(OWN).first.text_content().rstrip(".")


def one_press(browser, origin, size, path, ends, blocked, hash_=""):
    """Load during the sale, keep that page's clock there, and open /buy/ after the sale."""
    ctx = browser.new_context(viewport=dict(zip(("width", "height"), size)), is_mobile=size[0] == 375,
                              has_touch=True, reduced_motion="reduce", service_workers="block")
    ctx.set_default_timeout(8000)
    ctx.add_init_script(f"Date.now = () => location.pathname === '/buy/' ? {ends + 60000} : {ends - 1}")
    opened, dialogs = [], []

    def serve(route):
        url = route.request.url
        if url.startswith(HUB):
            opened.append(url)
            return route.fulfill(status=200, content_type="text/html", body="<title>checkout</title>")
        if not url.startswith(origin + "/") or (blocked and "/checkout-offers.js" in url):
            return route.abort()
        return route.continue_()

    ctx.route("**/*", serve)
    page = ctx.new_page()
    page.on("dialog", lambda d: (dialogs.append(d.message), d.dismiss()))
    page.goto(origin + path, wait_until="commit" if path.startswith("/buy/") else "load")
    sale, full = (snapshot(instant(at))["text"].rstrip(".") for at in (ends - 1, ends))
    assert sale != full
    if not path.startswith("/buy/"):
        assert shown(page).casefold() == sale.casefold(), shown(page)
        buy = page.locator(BUY).first
        buy.evaluate("a => a.scrollIntoView({block:'center',behavior:'instant'})")
        if hash_:
            buy.evaluate("(a, h) => a.hash = h", hash_)
        buy.tap() if size[0] == 375 else buy.click()
    page.wait_for_url(HUB + "*")
    assert page.title() == "checkout" and not dialogs, dialogs
    assert len(opened) == 1, opened
    query = parse_qs(urlsplit(opened[0]).query)
    assert query.get("src") and "sb" not in query and "q" not in query and not urlsplit(opened[0]).fragment, opened
    ctx.close()


def sale_word(browser, origin, loaded, pressed, path):
    """A stale page or app link must not select a discount at checkout."""
    ctx = browser.new_context(viewport={"width": 1280, "height": 800}, reduced_motion="reduce", service_workers="block")
    ctx.set_default_timeout(8000)
    ctx.add_init_script(f"Date.now = () => location.pathname === '/buy/' ? {pressed} : {loaded}")
    opened = []

    def serve(route):
        url = route.request.url
        if url.startswith(HUB):
            opened.append(url)
            return route.fulfill(status=200, content_type="text/html", body="<title>checkout</title>")
        return route.continue_() if url.startswith(origin + "/") else route.abort()

    ctx.route("**/*", serve)
    page = ctx.new_page()
    page.goto(origin + path, wait_until="commit" if path.startswith("/buy/") else "load")
    if not path.startswith("/buy/"):
        assert shown(page).casefold() == snapshot(instant(loaded))["text"].rstrip(".").casefold(), shown(page)
        # The computer slept: the clock moved on, the words on the page did not, and Buy is pressed at once.
        page.evaluate("ms => Date.now = () => ms", pressed)
        page.locator(BUY).first.click()
    page.wait_for_url(HUB + "*")
    assert len(opened) == 1 and "sb" not in parse_qs(urlsplit(opened[0]).query, keep_blank_values=True), (path, opened)
    ctx.close()


def main():
    served_files_have_no_step()
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Local, directory=str(SITE)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    origin = f"http://127.0.0.1:{server.server_port}"
    runs = 0
    try:
        with playwright() as pw:
            browser = launch_sealed(pw, [origin[len("http://"):]])
            try:
                holiday, january = snapshot()["sales"]
                hour = 3600000
                for path in START:
                    sale_word(browser, origin, january["starts"], january["starts"] + hour, path)
                    sale_word(browser, origin, holiday["ends"] - hour, january["starts"] + hour, path)
                    sale_word(browser, origin, january["ends"] - hour, january["ends"] + hour, path)
                sale_word(browser, origin, january["starts"], january["starts"], "/buy/?src=app-menu")
                sale_word(browser, origin, january["starts"], january["starts"], "/buy/?src=app-menu&sb=27")
                print("PASS no sale selector on current or legacy presses")
                for sale in snapshot()["sales"]:
                    for size in WIDTHS:
                        for blocked in (False, True):
                            for path in START:
                                one_press(browser, origin, size, path, sale["ends"], blocked)
                                runs += 1
                        # A page cached before this change adds the amount it showed.
                        one_press(browser, origin, size, "/", sale["ends"], False, "quote=1950")
                        # An address from the app, an email or a release note.
                        one_press(browser, origin, size, "/buy/?src=app-menu", sale["ends"], False)
                        runs += 2
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
    print("PASS one press opened checkout in", runs, "runs with an ended price on the page")


if __name__ == "__main__":
    main()
