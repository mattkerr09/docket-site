#!/usr/bin/env python3
"""Use the real boundaries for builds, browser timers and trusted touch events."""
from pathlib import Path
import tempfile

from offer_browser import BUY, WIDTHS, build, check, instant, pages, playwright, snapshot


def press_across(page, end, navs):
    buy = page.locator(BUY).first
    buy.evaluate("a => a.scrollIntoView({block:'center',behavior:'instant'})")
    box = buy.bounding_box()
    point = dict(x=box["x"] + box["width"] / 2, y=box["y"] + box["height"] / 2)
    session = page.context.new_cdp_session(page)

    def touch(kind):
        session.send("Input.dispatchTouchEvent", dict(type="touch" + kind,
                     touchPoints=[point] if kind == "Start" else []))

    page.evaluate("""() => {
      window.delivered = 0;
      document.addEventListener('click', () => window.delivered++, true);
    }""")
    touch("Start")
    touch("Cancel")
    assert not navs and page.evaluate("delivered") == 0
    page.mouse.move(**point)
    page.mouse.down()
    page.mouse.move(1, 1)
    page.mouse.move(**point)
    page.mouse.up()
    assert not navs and page.evaluate("delivered") == 0
    touch("Start")
    # The table uses inclusive millisecond endpoints. Let the real timer fire.
    page.evaluate("ms => Date.now = () => ms", end + 1)
    expected = snapshot(instant(end + 1))
    page.wait_for_function("text => document.querySelector('[data-checkout-price]').textContent === text",
                           arg=expected["text"])
    assert buy.bounding_box() == box, (page.url, box, buy.bounding_box())
    touch("End")
    note = page.locator("#offer-change")
    page.wait_for_function("document.getElementById('offer-change').textContent.length > 0")
    assert expected["text"] in note.text_content()
    assert expected["text"] in buy.inner_text()
    assert buy.bounding_box() == box
    assert not navs and page.evaluate("delivered") == 0
    check(page, expected)
    buy.tap()
    page.wait_for_timeout(250)
    assert len(navs) == 1 and "/buy/?src=home-hero" in navs[0], navs
    assert page.evaluate("delivered") == 1


def main():
    with playwright() as pw:
        sales = snapshot()["sales"]
        first = sales[0]
        for ms in (first["starts"], first["ends"], first["ends"] + 1000, sales[-1]["ends"] + 1000):
            with tempfile.TemporaryDirectory() as temp:
                site = build(Path(temp), ms)
                expected = snapshot(instant(ms))
                for size in WIDTHS:
                    with pages(pw, site, size, ms) as (opened, held, navs, server):
                        for page in opened:
                            page.wait_for_load_state("domcontentloaded")
                            check(page, expected)
                        if ms == first["ends"]:
                            press_across(opened[0], ms, navs)
                            for page in opened[1:]:
                                page.evaluate("ms => Date.now = () => ms", ms + 1000)
                                page.wait_for_timeout(100)
                                check(page, snapshot(instant(ms + 1000)))
                    print("PASS boundary", instant(ms), size, flush=True)


if __name__ == "__main__":
    main()
