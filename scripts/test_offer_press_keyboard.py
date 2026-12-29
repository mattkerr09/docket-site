#!/usr/bin/env python3
"""No earlier gesture may block Buy: every activation is delivered, at the current price."""
from offer_browser import BUY, SITE, WIDTHS, instant, launch_sealed, pages, playwright, snapshot


def keyboard_presses(page):
    buy = page.locator(BUY).first
    results = {}
    for key, modifier in (("Enter", "ctrlKey"), ("Enter", "metaKey"), ("Enter", None),
                          (" ", "ctrlKey"), (None, "ctrlKey")):
        results[key, modifier] = buy.evaluate("""async (link, [key, modifier]) => {
          const options = {bubbles:true, cancelable:true, detail:0};
          link.dispatchEvent(new PointerEvent('pointerdown', options));
          link.dispatchEvent(new PointerEvent('pointercancel', options));
          if (modifier) options[modifier] = true;
          let delivered = 0, refreshed = 0, early = 0, prevented;
          const refresh = window.refreshCheckout;
          window.refreshCheckout = () => { refreshed++; refresh(); };
          function intercept(e) {
            delivered++;
            early = refreshed;
            prevented = e.defaultPrevented;
            e.preventDefault();  // Keep the test on this page after observing delivery.
          }
          document.addEventListener('click', intercept, true);
          if (key) {
            link.focus();
            link.dispatchEvent(new KeyboardEvent('keydown', {...options, key}));
          }
          const click = new MouseEvent('click', options);
          link.dispatchEvent(click);
          document.removeEventListener('click', intercept, true);
          // The price is read again only after the press is on its way, so the link keeps the sale the visitor saw.
          early += refreshed;
          await new Promise(done => setTimeout(done, 20));
          window.refreshCheckout = refresh;
          return [prevented ?? click.defaultPrevented, delivered, early, refreshed];
        }""", [key, modifier])
    for result in results.values():
        assert result == [False, 1, 0, 1], results


def held_middle_press(page, boundary):
    # The sale ends while the button is held. The press still opens checkout.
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
      return [delivered, document.querySelector('[data-checkout-price="checkengine"]').textContent,
              document.querySelectorAll('#offer-change, [data-confirm]').length];
    }""", boundary)
    assert result == [1, snapshot(instant(boundary))["text"], 0], result


def main():
    with playwright() as pw:
        sale = snapshot()["sales"][0]
        for size in WIDTHS:
            with pages(pw, SITE, size, sale["starts"], start=lambda pw, local: launch_sealed(pw, local)) as (opened, held, navs, server):
                opened[0].wait_for_load_state("domcontentloaded")
                keyboard_presses(opened[0])
                held_middle_press(opened[0], sale["ends"])
                assert not navs, navs
            print("PASS keyboard after cancelled press", size)


if __name__ == "__main__":
    main()
