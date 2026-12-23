#!/usr/bin/env python3
"""After a sale the thank-you page shows the buyer's 25% price on the other two apps, and only then.

The hub is answered here, so no code is made and no checkout opens. Run after scripts/build.py."""
from functools import partial
from http.server import ThreadingHTTPServer
import json
import os
from pathlib import Path
import sys
import threading

from offer_browser import SITE, WIDTHS, Local, instant, launch, playwright

HUB = "https://kerr-affiliate-hub.kerrco.workers.dev"
PID = "pay_TestOnly123"  # made up
AFTER_SALES = 1801526400000  # 2027-02-02, when no public sale runs


def answer(**changes):
    offers = [{"app": app, "name": name, "price_usd": price,
               "buy_url": f"{HUB}/owner/go?payment_id={PID}&app={app}&q={round(price * 100)}"}
              for app, name, price in (("crisp", "Crisp", 21.75), ("outlier", "Outlier", 29.25))]
    return {"code": "OWNABCDEFGH2", "expires": "2027-04-03", "offers": offers, **changes}


def visit(browser, origin, size, status=200, body=None, query=f"?status=succeeded&payment_id={PID}", shot=None):
    ctx = browser.new_context(viewport=dict(zip(("width", "height"), size)), reduced_motion="reduce", service_workers="block")
    ctx.set_default_timeout(8000)
    ctx.add_init_script(f"Date.now = () => {AFTER_SALES}; window.opened = []; window.open = (...a) => opened.push(a)")
    asked, errors = [], []

    def serve(route):
        url = route.request.url
        if url.startswith(origin + "/"):
            return route.continue_()
        if url.startswith(HUB + "/owner?"):
            asked.append(url)
            return route.fulfill(status=status, body=body if isinstance(body, str) else json.dumps(body),
                                 headers={"access-control-allow-origin": "*", "content-type": "application/json"})
        route.abort()

    ctx.route("**/*", serve)
    page = ctx.new_page()
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(origin + "/thank-you/" + query, wait_until="load")
    page.wait_for_timeout(300)
    rows = page.locator("[data-sister-offer]")
    result = {"rows": rows.all_inner_texts(), "note": page.locator("#ty-owner").text_content(), "asked": len(asked),
              "links": rows.locator("a").evaluate_all("els => els.map(a => a.href)"), "buttons": rows.locator("button").count(),
              "leak": PID in page.content(), "fits": page.evaluate("document.documentElement.scrollWidth <= innerWidth")}
    for i in range(result["buttons"]):
        rows.locator("button").nth(i).click()
    result["opened"] = page.evaluate("opened")
    if shot:
        rows.first.scroll_into_view_if_needed()
        page.screenshot(path=shot)
    assert not errors, errors
    ctx.close()
    return result


def main():
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Local, directory=str(SITE)))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    origin = f"http://127.0.0.1:{server.server_port}"
    shots = os.environ.get("SHOTS")
    try:
        with playwright() as pw:
            browser = launch(pw)
            try:
                for size in WIDTHS:
                    good = visit(browser, origin, size, body=answer(), shot=shots and f"{shots}/owner-{size[0]}.png")
                    assert good["asked"] == 1 and good["buttons"] == 2 and not good["links"], good
                    assert "$21.75 once, your owner price" in good["rows"][0] and "$29.25 once" in good["rows"][1], good
                    assert "OWNABCDEFGH2" in good["note"] and "April 3, 2027" in good["note"], good
                    assert good["opened"] == [[o["buy_url"], "_blank", "noopener"] for o in answer()["offers"]], good
                    assert not good["leak"] and good["fits"], good

                plain = visit(browser, origin, size, status=404, body={"error": "not found"})
                assert plain["asked"] == 1 and len(plain["links"]) == 2 and not plain["buttons"] and not plain["note"], plain
                no_price = answer()
                no_price["offers"][0]["price_usd"] = None
                assert "25% off, your owner price" in visit(browser, origin, size, body=no_price)["rows"][0]

                other_host = answer()
                other_host["offers"][1]["buy_url"] = "https://example.com/owner/go?x"
                same_app = answer()
                same_app["offers"][1] = same_app["offers"][0]
                for status, body in ((503, answer()), (200, "not json"), (200, answer(code="<b>x")), (200, answer(expires="soon")),
                                     (200, answer(offers=[])), (200, other_host), (200, same_app), (200, answer(offers=[None, None]))):
                    got = visit(browser, origin, size, status=status, body=body)
                    assert {**got, "asked": 1} == plain, (status, body, got)
                for query in ("", "?status=failed&payment_id=" + PID, "?status=succeeded"):
                    got = visit(browser, origin, size, body=answer(), query=query)
                    assert not got["asked"] and not got["buttons"], (query, got)
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()
    print("PASS the owner price shows for a real hub answer only, and the payment id never enters the page")


if __name__ == "__main__":
    main()
