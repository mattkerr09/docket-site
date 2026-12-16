#!/usr/bin/env python3
"""A cancelled scroll must not block a fresh keyboard activation of Buy."""
from offer_browser import BUY, SITE, WIDTHS, instant, pages, playwright, snapshot


def keyboard_presses(page):
    buy = page.locator(BUY).first
    results = {}
    for key, modifier in (("Enter", "ctrlKey"), ("Enter", "metaKey"), ("Enter", None),
                          (" ", "ctrlKey"), (None, "ctrlKey")):
        results[key, modifier] = buy.evaluate("""(link, [key, modifier]) => {
          const options = {bubbles:true, cancelable:true, detail:0};
          link.dispatchEvent(new PointerEvent('pointerdown', options));
          link.dispatchEvent(new PointerEvent('pointercancel', options));
          if (modifier) options[modifier] = true;
          let delivered = 0, refreshed = 0, prevented;
          const refresh = window.refreshCheckout;
          window.refreshCheckout = () => { refreshed++; refresh(); };
          function intercept(e) {
            delivered++;
            prevented = e.defaultPrevented;
            e.preventDefault();  // Keep the test on this page after observing the guard.
          }
          document.addEventListener('click', intercept, true);
          if (key) {
            link.focus();
            link.dispatchEvent(new KeyboardEvent('keydown', {...options, key}));
          }
          const click = new MouseEvent('click', options);
          link.dispatchEvent(click);
          document.removeEventListener('click', intercept, true);
          window.refreshCheckout = refresh;
          return [prevented ?? click.defaultPrevented, delivered, refreshed];
        }""", [key, modifier])
    assert results[None, "ctrlKey"] == [True, 0, 0], results
    for (key, modifier), result in results.items():
        if key:
            assert result == [False, 1, 1], results


def held_middle_press(page, boundary):
    # Space can scroll without generating a click. Keep the held button's price.
    result = page.locator(BUY).first.evaluate("""(link, boundary) => {
      let delivered = 0;
      function intercept(e) { delivered++; e.preventDefault(); }
      document.addEventListener('auxclick', intercept, true);
      const options = {bubbles:true, cancelable:true, button:1};
      link.focus();
      link.dispatchEvent(new PointerEvent('pointerdown', options));
      link.dispatchEvent(new KeyboardEvent('keydown', {bubbles:true, key:' '}));
      Date.now = () => boundary;
      window.refreshCheckout();
      link.dispatchEvent(new MouseEvent('auxclick', options));
      document.removeEventListener('auxclick', intercept, true);
      return [delivered, document.getElementById('offer-change').textContent];
    }""", boundary)
    assert result[0] == 0 and snapshot(instant(boundary))["text"] in result[1], result


def main():
    with playwright() as pw:
        sale = snapshot()["sales"][0]
        for size in WIDTHS:
            with pages(pw, SITE, size, sale["starts"]) as (opened, held, navs, server):
                opened[0].wait_for_load_state("domcontentloaded")
                keyboard_presses(opened[0])
                held_middle_press(opened[0], sale["ends"] + 1000)
                assert not navs, navs
            print("PASS keyboard after cancelled press", size)


if __name__ == "__main__":
    main()
