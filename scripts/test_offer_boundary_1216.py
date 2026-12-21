#!/usr/bin/env python3
"""Use the real boundaries for builds, browser timers and trusted touch events."""
from pathlib import Path
import tempfile

from offer_browser import BUY, WIDTHS, build, check, instant, pages, playwright, snapshot


def press_across(page, boundary, navs):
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
    # Advance one millisecond and let the real browser timer fire.
    page.evaluate("ms => Date.now = () => ms", boundary)
    expected = snapshot(instant(boundary))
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


def new_tab_presses(page, boundary):
    buy = page.locator(BUY).first
    buy.evaluate("a => a.scrollIntoView({block:'center',behavior:'instant'})")
    expected = snapshot(instant(boundary))["text"]
    for kind, modifier in (("auxclick", None), ("click", "ctrlKey"), ("click", "metaKey")):
        # Observe delivery after the window guard and prevent actual tab creation.
        # Include modified activations with no click count.
        result = buy.evaluate("""(link, [kind, modifier, boundary]) => {
          const options = {bubbles:true, cancelable:true, button:modifier ? 0 : 1};
          if (modifier) options[modifier] = true;
          let delivered = 0;
          function intercept(e) { delivered++; e.preventDefault(); }
          document.addEventListener(kind, intercept, true);
          const press = () => link.dispatchEvent(new PointerEvent('pointerdown', options));
          const activate = () => link.dispatchEvent(new MouseEvent(kind, options));
          const note = () => document.getElementById('offer-change').textContent;
          Date.now = () => boundary - 1;
          window.refreshCheckout();
          press();
          link.dispatchEvent(new PointerEvent('pointercancel', options));
          const cancelled = [activate(), delivered, note()];
          press();
          Date.now = () => boundary;
          if (modifier) window.refreshCheckout();
          const changed = [activate(), delivered, note()];
          press();
          activate();
          document.removeEventListener(kind, intercept, true);
          return [cancelled, changed, [delivered, note()]];
        }""", [kind, modifier, boundary])
        cancelled, changed, confirmed = result
        assert cancelled == [False, 0, ""], (kind, modifier, result)
        assert changed[:2] == [False, 0] and changed[2].count(expected) == 1, (kind, modifier, result)
        assert confirmed == [1, ""], (kind, modifier, result)


def main():
    with playwright() as pw:
        first, second = snapshot()["sales"]
        assert instant(first["ends"] + 999).isoformat() == "2026-12-25T04:59:59.999000+00:00"
        assert instant(second["starts"]).isoformat() == "2027-01-01T05:00:00+00:00"
        assert instant(first["ends"]).isoformat() == "2026-12-25T04:59:59+00:00"
        assert instant(second["ends"]).isoformat() == "2027-02-01T04:59:59+00:00"
        # Test both sides of every transition against the scheduled sale,
        # independently of the state the browser and build agree on.
        edges = (
            (first["starts"] - 1, None, True),
            (first["starts"], first, False),
            (first["ends"] - 1000, first, False),
            (first["ends"] - 1, first, True),
            (first["ends"], None, False),
            (first["ends"] + 999, None, False),
            (first["ends"] + 1000, None, False),
            (second["starts"] - 1, None, True),
            (second["starts"], second, False),
            (second["ends"] - 1000, second, False),
            (second["ends"] - 1, second, True),
            (second["ends"], None, False),
            (second["ends"] + 999, None, False),
            (second["ends"] + 1000, None, False),
        )
        for ms, sale, crosses in edges:
            with tempfile.TemporaryDirectory() as temp:
                expected = snapshot(instant(ms))
                assert (expected["sale"] or {}).get("code") == (sale or {}).get("code"), (ms, expected)
                site = build(Path(temp), ms)
                for size in WIDTHS:
                    with pages(pw, site, size, ms) as (opened, held, navs, server):
                        for page in opened:
                            page.wait_for_load_state("domcontentloaded")
                            check(page, expected)
                        nav = opened[0].locator("body > nav")
                        assert nav.evaluate("el => [getComputedStyle(el).position, getComputedStyle(el).zIndex]") == ["relative", "40"]
                        if crosses:
                            boundary = ms + 1
                            press_across(opened[0], boundary, navs)
                            following = snapshot(instant(boundary))
                            for page in opened[1:]:
                                page.evaluate("ms => Date.now = () => ms", boundary)
                                page.wait_for_timeout(100)
                                check(page, following)
                            if size == WIDTHS[1]:
                                new_tab_presses(opened[0], boundary)
                    print("PASS boundary", instant(ms), size, flush=True)


if __name__ == "__main__":
    main()
