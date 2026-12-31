#!/usr/bin/env python3
"""Check shared header links and phone layout. Rendered checks run outside the sandbox."""

from html.parser import HTMLParser
import os
from pathlib import Path
import re
import unittest
from urllib.parse import urlsplit


SITE = Path(__file__).resolve().parents[1] / "site"
HEADER = re.compile(r"<header\b[^>]*>.*?</header>", re.S | re.I)
BUY = {
    "href": "/download/#buy",
    "data-ev": "Buy",
    "data-ev-button": "nav",
}
PHONE_WIDTHS = (320, 339, 340, 360, 361, 375, 390, 414, 520)
MASTHEAD = ":where(.check-engine-page) .masthead"
NAV = ":where(.check-engine-page .masthead) nav"
BRAND = ":where(.check-engine-page) .brand"


def at_most(css, width):
    match = re.search(r"@media \(max-width:" + str(width) + r"px\) \{(.*?)^}", css, re.M | re.S)
    return match[1] if match else ""


def declarations(css, selector):
    match = re.search(r"^\s*" + re.escape(selector) + r" \{([^{}]*)\}", css, re.M)
    if not match:
        return {}
    properties = (item.split(":", 1) for item in match[1].split(";") if item.strip())
    return {key.strip(): value.strip() for key, value in properties}


class Header(HTMLParser):
    def __init__(self, markup):
        super().__init__()
        self.markup = markup
        self.shared = False
        self.links = []
        self.link_text = None
        self.feed(markup)

    def handle_starttag(self, tag, attrs):
        attrs = dict(attrs)
        if tag == "header":
            self.shared = "masthead" in attrs.get("class", "").split()
        if tag == "a":
            self.link_text = []
            self.links.append((attrs, self.link_text))

    def handle_endtag(self, tag):
        if tag == "a":
            self.link_text = None

    def handle_data(self, data):
        if self.link_text is not None:
            self.link_text.append(data)


class ContentLinks(HTMLParser):
    def __init__(self, markup):
        super().__init__()
        self.content_depth = 0
        self.destinations = set()
        self.feed(markup)

    def handle_starttag(self, tag, attrs):
        if tag in {"main", "footer"}:
            self.content_depth += 1
        if tag == "a" and self.content_depth:
            self.destinations.add(dict(attrs).get("href"))

    def handle_endtag(self, tag):
        if tag in {"main", "footer"}:
            self.content_depth -= 1


class HeaderButtonTest(unittest.TestCase):
    def test_every_shared_header_ends_with_one_purchase_button(self):
        checked = 0
        for page in sorted(SITE.rglob("*.html")):
            raw = page.read_text(encoding="utf-8")
            headers = [Header(match[0]) for match in HEADER.finditer(raw)]
            shared = [header for header in headers if header.shared]
            if not shared:
                continue
            checked += 1
            with self.subTest(page=page.relative_to(SITE)):
                self.assertEqual(len(shared), 1)
                links = [(attrs, " ".join("".join(parts).split()))
                         for attrs, parts in shared[0].links]
                candidates = [(attrs, label) for attrs, label in links
                              if attrs.get("data-ev") == "Buy"
                              or attrs.get("href") == BUY["href"]
                              or label in {"Buy", "Get Check Engine"}
                              or "btn" in attrs.get("class", "").split()]
                self.assertEqual(len(candidates), 1, candidates)
                button, label = candidates[0]
                self.assertIn("btn", button.get("class", "").split())
                self.assertEqual({key: button.get(key) for key in BUY}, BUY)
                self.assertEqual(label, "Get Check Engine")
                self.assertNotIn("data-ev-price", button)
                self.assertEqual(links[-1], (button, label))
                self.assertRegex(shared[0].markup, r"</a>\s*</nav>\s*</header>\Z")
                self.assertEqual({"/help/", "/pricing/"} - ContentLinks(raw).destinations, set(),
                                 "The hidden phone links need a destination in main or footer")
                self.assertIn('href="/css/check-engine-home.css"', raw)
        self.assertGreater(checked, 0, "No pages with the shared header were tested")
        print(f"Checked {checked} pages with the shared header")

    def test_phone_rules(self):
        css = (SITE / "css/check-engine-home.css").read_text(encoding="utf-8")
        phone = at_most(css, 520)
        self.assertEqual(declarations(css, ".check-engine-page")["--pad"], "clamp(20px,4vw,64px)")
        self.assertEqual(declarations(css, ":where(.check-engine-page) .wrap")["width"],
                         "min(1184px,100% - 2 * var(--pad))")
        with self.subTest(rule="content gutters and original logo"):
            for limit in (520, 430, 388):
                rules = at_most(css, limit)
                self.assertNotIn("width", declarations(rules, MASTHEAD))
                for suffix in (".brand", ".brand svg", ".brand span"):
                    self.assertFalse(declarations(rules, f"{MASTHEAD} {suffix}"))
            for width, size, shield in ((710, "18px", "30px"), (339, "16px", "26px")):
                rules = at_most(css, width)
                self.assertEqual(declarations(rules, BRAND)["font-size"], size)
                icon = declarations(rules, f"{BRAND} svg")
                self.assertEqual((icon["width"], icon["height"]), (shield, shield))
            self.assertEqual(declarations(css, f"{BRAND} span")["font"], "var(--mono)")
            self.assertEqual(declarations(css, f"{BRAND} span")["padding"], "0 3px")
        with self.subTest(rule="12px gaps and alternate links"):
            self.assertEqual(declarations(at_most(css, 710), MASTHEAD).get("gap"), "12px")
            self.assertEqual(declarations(phone, NAV).get("gap"), "12px")
            self.assertEqual(declarations(phone, f'{NAV} a[href="/help/"]').get("display"), "none")
            self.assertEqual(declarations(at_most(css, 430), f'{NAV} a[href="/pricing/"]').get("display"),
                             "none")
        with self.subTest(rule="44 to 48px button and complete words"):
            button = declarations(phone, f"{NAV} .btn")
            self.assertIn(button.get("block-size"), {f"{height}px" for height in range(44, 49)})
            self.assertEqual(button.get("white-space"), "normal")
            self.assertEqual(button.get("overflow-wrap"), "normal")

    @unittest.skipIf(os.environ.get("KERR_CODEX_SANDBOX") == "1",
                     "The runner checks rendered layout outside the browser-free sandbox")
    def test_rendered_phone_header(self):
        from offer_browser import playwright
        from sealed import launch_sealed

        origin = "https://check-engine.test"
        with playwright() as pw, launch_sealed(pw.webkit) as browser:
            for fallback in (False, True):
                page = browser.new_page(service_workers="block")  # sealed already; offline=True breaks fulfil in WebKit

                def serve(route):
                    url = urlsplit(route.request.url)
                    asset = (SITE / url.path.lstrip("/")).resolve()
                    if asset.is_dir():
                        asset /= "index.html"
                    if (route.request.url.startswith(origin + "/") and SITE in asset.parents
                            and asset.is_file() and not (fallback and url.path.startswith("/fonts/"))):
                        return route.fulfill(path=asset)
                    return route.abort()

                page.route("**/*", serve)
                for path in ("/", "/pricing/", "/download/"):
                    self.assertEqual(page.goto(origin + path).status, 200)
                    for width in (*PHONE_WIDTHS, 521, 1280):
                        with self.subTest(path=path, width=width, fallback=fallback):
                            page.set_viewport_size({"width": width, "height": 800})
                            row = page.evaluate(MEASURE)
                            labels = ["Check Engine SEO"]
                            if width == 1280:
                                labels += ["Free tools", "Guides"]
                            if width > 430:
                                labels += ["Pricing"]
                            if width > 520:
                                labels += ["Help"]
                            self.assertEqual(row["labels"], [*labels, "Get Check Engine"])
                            pad = max(20, width * .04)
                            self.assertAlmostEqual(row["left"], pad, delta=.1)
                            self.assertAlmostEqual(row["right"], width - pad, delta=.1)
                            if width > 520:
                                self.assertEqual((row["buttonWidth"], row["height"]),
                                                 (154, 48) if width == 521 else (184, 54))
                                continue
                            self.assertAlmostEqual(row["left"], row["contentLeft"], delta=.1)
                            self.assertAlmostEqual(row["right"], row["contentRight"], delta=.1)
                            self.assertEqual(row["logo"], [16, 26, 26, 14] if width <= 339 else [18, 30, 30, 14])
                            self.assertTrue(all(gap >= 11.99 for gap in row["gaps"]), row)
                            self.assertLessEqual(max(row["centers"]) - min(row["centers"]), .1, row)
                            self.assertTrue(44 <= row["height"] <= 48, row)
                            self.assertTrue(row["labelFits"], row)
                            if width >= 360:
                                self.assertEqual(row["buttonWidth"], 136, "one line needs the full button")
                            print(path, width, "fallback" if fallback else "webfont", row)
                page.close()


MEASURE = r"""
async () => {
  await document.fonts.ready;
  const masthead = document.querySelector('.masthead');
  const box = el => el.getBoundingClientRect();
  const brand = masthead.querySelector('.brand');
  const shield = box(brand.querySelector('svg'));
  const links = [...masthead.querySelectorAll('a')].filter(el => box(el).width > 0);
  const button = masthead.querySelector('.btn');
  const cta = box(button);
  const firstContent = box(document.querySelector('main.wrap, main .wrap'));
  const boxes = links.map(box);
  const range = document.createRange();
  range.selectNodeContents(button);
  const text = [...range.getClientRects()];
  const labelFits = text.length > 0 && text.every(rect => rect.left >= cta.left &&
    rect.right <= cta.right && rect.top >= cta.top && rect.bottom <= cta.bottom);
  const size = el => parseFloat(getComputedStyle(el).fontSize);
  return {
    labels: links.map(link => link.getAttribute('aria-label') || link.textContent.trim()),
    left: boxes[0].left, right: cta.right, contentLeft: firstContent.left,
    contentRight: firstContent.right, height: cta.height, buttonWidth: cta.width,
    gaps: boxes.slice(1).map((rect, i) => rect.left - boxes[i].right),
    centers: boxes.map(rect => rect.top + rect.height / 2),
    logo: [size(brand), shield.width, shield.height, size(brand.querySelector('span'))],
    labelFits,
  };
}
"""


if __name__ == "__main__":
    unittest.main()
