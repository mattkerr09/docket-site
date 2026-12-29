"""Check the built pages offline with a persistent vertical scrollbar."""
import os
from pathlib import Path
import re
from urllib.parse import urlsplit

from offer_browser import launch_sealed

SITE = Path(__file__).resolve().parents[1] / "site"
ORIGIN = "https://check-engine.test"
WIDTHS = (320, 390, 820, 1280, 1512)


def shared_pages():
    pages = {}
    for path in sorted(SITE.rglob("*.html")):
        html = path.read_text(encoding="utf-8")
        if "/css/check-engine-home.css" in html:
            route = "/" + path.relative_to(SITE).as_posix().removesuffix("index.html")
            # A navigation during parsing can cancel the fallback page's load
            # even when the destination returns 204. Suppress only the automatic
            # redirects in these offline copies, leaving the visible links intact.
            html = re.sub(r'<meta http-equiv="refresh"[^>]*>', "", html, flags=re.I)
            if route == "/buy/":
                html = html.replace("location.replace(to);", "")
            pages[route] = re.sub(r'<script>location\.replace\("[^"]+"\);</script>', "", html)
    return pages


def width_errors(viewport, client, scroll):
    errors = []
    if not 0 < client < viewport:
        errors.append(f"no scrollbar gutter: viewport={viewport}, clientWidth={client}")
    if scroll > client:
        errors.append(f"scrollWidth={scroll} exceeds clientWidth={client}")
    return errors


MEASURE = r"""
async ({width, home}) => {
  const root = document.documentElement;
  const errors = [], sizes = [];
  await document.fonts.ready;
  if (innerWidth !== width) errors.push('unexpected viewport ' + innerWidth);
  for (const link of document.querySelectorAll('link[rel="stylesheet"]')) {
    if (!link.sheet) errors.push('missing stylesheet ' + link.href);
  }
  if (!getComputedStyle(root).getPropertyValue('--pad')) errors.push('missing shared CSS');

  function measure(state) {
    sizes.push([state, root.clientWidth, root.scrollWidth]);
  }

  // overflow-x:clip can hide parts of an element without a visible scrollbar.
  function checkBox(el, name, hitTest = false) {
    const box = el.getBoundingClientRect();
    if (!box.width || !box.height || box.left < 0 || box.right > root.clientWidth ||
        getComputedStyle(el).visibility !== 'visible') {
      errors.push(name + ' outside content area: ' + JSON.stringify(box));
      return;
    }
    if (!hitTest) return;
    window.scrollTo(0, scrollY + box.top + box.height / 2 - innerHeight / 2);
    const r = el.getBoundingClientRect();
    // Sample inside the circular dial and near both edges of each link.
    for (const x of [0.05, 0.5, 0.95]) {
      if (!el.contains(document.elementFromPoint(r.left + r.width * x, r.top + r.height / 2))) {
        errors.push(name + ' clipped or covered at ' + x);
      }
    }
  }

  measure('closed');
  for (const link of document.querySelectorAll('a[data-ev="Buy"], a[data-ev="Download"]')) {
    if (link.getClientRects().length && !link.closest('details:not([open])')) {
      checkBox(link, link.dataset.evButton || link.textContent.trim());
    }
  }
  if (home) {
    checkBox(document.querySelector('.hero-background'), 'hero background');
    checkBox(document.querySelector('.hero'), 'hero');
    checkBox(document.querySelector('.ticket .gauge'), 'gauge', true);
    const menus = document.querySelectorAll('details.choose');
    if (menus.length !== 2) errors.push('expected both download menus');
    for (const [index, menu] of menus.entries()) {
      const name = 'download menu ' + (index + 1);
      const summary = menu.querySelector('summary');
      checkBox(summary, name + ' trigger', true);
      summary.click();
      await document.fonts.ready;
      if (!menu.open) errors.push(name + ' did not open');
      measure(name);
      checkBox(menu.querySelector('.mac-list'), name);
      const links = menu.querySelectorAll('.mac-list a');
      if (links.length !== 2) errors.push(name + ' missing chip choices');
      for (const link of links) checkBox(link, name + ' ' + link.textContent.trim(), true);
      summary.click();
      if (menu.open) errors.push(name + ' did not close');
    }
  }
  return {sizes, errors};
}
"""


def check_pages(browser):
    pages = shared_pages()
    # Keep the desktop download controls available even at narrow window widths.
    page = browser.new_page(offline=True, service_workers="block", reduced_motion="reduce",
                            user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)")
    page.set_default_timeout(10000)

    def serve(route):
        url = urlsplit(route.request.url)
        if route.request.resource_type == "document":
            if route.request.url == ORIGIN + current:
                return route.fulfill(content_type="text/html; charset=utf-8", body=pages[current])
            # Never serve another document in place of the page under test.
            return route.fulfill(status=204)
        if route.request.url.startswith(ORIGIN + "/"):
            path = (SITE / url.path.lstrip("/")).resolve()
            if SITE in path.parents and path.is_file():
                return route.fulfill(path=path)
        route.abort()

    page.route("**/*", serve)
    failures = []
    for current in pages:
        page.goto(ORIGIN + current, wait_until="load")
        if page.url != ORIGIN + current:
            raise AssertionError(f"left {current} for {page.url}")
        page.add_style_tag(content="""
            html { overflow-y:scroll !important }
            html::-webkit-scrollbar { width:16px }
        """)
        for width in WIDTHS:
            page.set_viewport_size({"width": width, "height": 900})
            options = {"width": width, "home": current == "/"}
            result = page.evaluate(MEASURE, options)
            errors = result["errors"]
            for state, client, scroll in result["sizes"]:
                errors.extend(f"{state}: {msg}" for msg in width_errors(width, client, scroll))
            if errors:
                failures.append(f"{current} at {width}px: " + ", ".join(errors))
            elif current == "/" and width == 1280:
                # Prove the probe can see the overhang even with root clipping.
                style = page.add_style_tag(content=".hero-background { width:calc(100% + 8px) }")
                counterexample = page.evaluate(MEASURE, options)
                style.evaluate("el => el.remove()")
                if not any(e.startswith("hero background outside") for e in counterexample["errors"]):
                    failures.append("The hero check missed an injected 8px overhang")
    print(f"Checked {len(pages)} shared pages at {WIDTHS} with persistent scrollbars, "
          f"including the gauge and both open download menus. Failures: {len(failures)}")
    if failures:
        raise AssertionError("\n".join(failures[:20]))


def run(pw):
    browser = launch_sealed(pw, persistent_scrollbars=True)
    try:
        check_pages(browser)
    finally:
        browser.close()


if __name__ == "__main__":
    if os.environ.get("KERR_CODEX_SANDBOX") == "1":
        raise SystemExit("Run the rendered check outside the browser-free sandbox")
    from offer_browser import playwright

    with playwright() as pw:
        run(pw)
