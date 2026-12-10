#!/usr/bin/env python3
"""Check the built home page's sale space and phone button clearance."""
from html.parser import HTMLParser
from pathlib import Path
import re
import subprocess
import unittest

from render import HAS_SAMPLE, INTEL, WINDOWS

HOME_PAGE = Path(__file__).resolve().parent.parent / "site/index.html"
HERO_BUY = '.hero-sec [data-ev="Buy"][data-ev-button="home-hero"]'
HERO_SEND = ".hero-sec .phone-download [data-phone-send]"
SALE_END = "2026-12-03T07:59:59Z"

# Node also runs the existing phone download test. Playwright is optional.
BROWSER_CHECK = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const [homePath, buySelector, sendSelector, saleOpen] = process.argv.slice(1);
const origin = 'https://docket.test';
const saleBarPath = path.join(path.dirname(homePath), 'sale-bar.js');

async function launch() {
  let playwright;
  try {
    playwright = require('playwright');
  } catch (error) {
    if (error.code === 'MODULE_NOT_FOUND') return;
    throw error;
  }
  const {chromium, webkit} = playwright;
  const chrome = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
  const args = ['--mute-audio'];
  // Headless Chromium can run inside the macOS job sandbox in one process.
  if (process.platform === 'darwin') args.push('--single-process', '--disable-gpu');
  try {
    return await chromium.launch({args});
  } catch (error) {
    if (!error.message.includes("Executable doesn't exist at")) throw error;
  }
  const chromiumPath = chromium.executablePath();
  if (fs.existsSync(chromiumPath)) return chromium.launch({executablePath: chromiumPath, args});
  if (fs.existsSync(webkit.executablePath())) return webkit.launch();
  if (fs.existsSync(chrome)) return chromium.launch({executablePath: chrome, args});
}

async function checkLayout(page, width) {
  await page.setViewportSize({width, height: 812});
  await page.goto(origin + '/');
  await page.evaluate(() => document.fonts.ready);

  if (saleOpen === '1') {
    const buy = page.locator(buySelector);
    const before = await buy.boundingBox();
    assert.ok(before, 'Buy is missing or hidden');
    await page.evaluate(() => {
      const bar = document.createElement('div');
      bar.id = 'kc-founding-bar';
      bar.style.cssText = 'position:sticky;top:0';
      const line = bar.appendChild(document.createElement('div'));
      line.textContent = 'Sale ends in 2 days';
      line.style.padding = '.4rem';
      document.body.prepend(bar);
    });
    assert.deepEqual(await buy.boundingBox(), before, 'Buy moved when the sale bar appeared');
    await page.locator('#kc-founding-bar').evaluate(bar => bar.remove());
    assert.deepEqual(await buy.boundingBox(), before, 'Buy moved when the sale bar went away');
  }
  if (width === 375) {
    const launcher = await page.evaluate(() => {
      const square = document.body.appendChild(document.createElement('div'));
      square.style.cssText = 'position:fixed;bottom:20px;right:20px;width:56px;height:56px';
      return square.getBoundingClientRect().toJSON();
    });
    const send = await page.locator(sendSelector).boundingBox();
    assert.ok(send, 'Phone send button is missing or hidden');
    const right = send.x + send.width;
    const overlap = send.x < launcher.right && right > launcher.left
      && send.y < launcher.bottom && send.y + send.height > launcher.top;
    assert.ok(!overlap, 'The phone send button overlaps the launcher');
    assert.ok(right <= width - 72, 'The phone send button reaches into the right-hand clearance');
  }
}

async function checkSaleLine(page) {
  const saleBar = require(saleBarPath);
  const newYear = saleBar.SALES[1].starts;
  await page.route(origin + '/sale-bar.js', route => route.fulfill({path: saleBarPath}));
  await page.clock.install({time: newYear - 15000});
  await page.goto(origin + '/');
  const line = page.locator('[data-hero-sale]');
  for (const instant of [newYear - 15000, newYear + 15000]) {
    const {lead, code, tail} = saleBar.state(instant, 'checkengine');
    assert.equal(await line.textContent(), `${lead} ${code} ${tail}`);
    assert.ok(await line.isVisible());
    if (instant < newYear) await page.clock.fastForward(30000);
  }
  await page.getByRole('button', {name: 'Hide the sale bar'}).click();
  assert.equal(await line.textContent(), '');
  assert.ok(!await line.isVisible());
}

(async () => {
  const browser = await launch();
  if (!browser) {
    console.log('NOT RUN: no browser');
    return;
  }
  try {
    const page = await browser.newPage({
      isMobile: true, hasTouch: true, reducedMotion: 'reduce', serviceWorkers: 'block', offline: true
    });
    // Serve the built HTML and local fonts. Block all other requests.
    await page.route('**/*', route => route.abort());
    await page.route(origin + '/', route => route.fulfill({path: homePath}));
    const fonts = path.join(path.dirname(homePath), 'fonts');
    for (const font of fs.readdirSync(fonts).filter(file => file.endsWith('.woff2'))) {
      await page.route(origin + '/fonts/' + font, route => route.fulfill({path: path.join(fonts, font)}));
    }
    for (const width of [375, 1280]) await checkLayout(page, width);
    await checkSaleLine(page);
    console.log('Browser checks ran at 375px and 1280px');
  } finally {
    await browser.close();
  }
})().catch(error => {
  console.error(error);
  process.exitCode = 1;
});
"""


class StartTags(HTMLParser):
    def __init__(self, html):
        super().__init__()
        self.attrs = []
        self.feed(html)

    def handle_starttag(self, tag, attrs):
        self.attrs.append(dict(attrs))


class HomePhoneTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.html = HOME_PAGE.read_text(encoding="utf-8")
        cls.tags = StartTags(cls.html).attrs
        cls.sale_open = '<p class="price-line">Black Friday sale:' in cls.html
        cls.css = "\n".join(re.findall(r"<style\b[^>]*>(.*?)</style>", cls.html, re.S))
        cls.css = re.sub(r"/\*.*?\*/", "", cls.css, flags=re.S)

    def test_sale_bar_has_space_in_the_first_html(self):
        slot = '<div class="home-sale-slot" aria-hidden="true"></div>'
        self.assertEqual(any("data-founding" in attrs for attrs in self.tags), self.sale_open)
        if not self.sale_open:
            self.assertNotIn(slot, self.html)
            return
        self.assertIn(slot, self.html)
        self.assertLess(self.html.index(slot), self.html.index("<nav", self.html.index("<body")))
        self.assertRegex(self.css, r"\.home-sale-slot\s*\{\s*min-height\s*:\s*[^}]+")
        self.assertRegex(self.css, r"#kc-founding-bar\s*\{\s*height\s*:\s*0\s*[;}]")
        self.assertIn(SALE_END, {attrs.get("data-founding-until") for attrs in self.tags})

    def test_phone_clearance_is_inside_the_narrow_media_rule(self):
        narrow = re.findall(r"@media\s*\(max-width:\s*700px\)\s*\{((?:[^{}]|\{[^{}]*\})*)\}", self.css)
        clearance = set()
        for block in narrow:
            for selectors, declarations in re.findall(r"([^{}]+)\{([^{}]*)\}", block):
                inset = re.search(r"(?:^|;)\s*(?:padding|margin)-right\s*:\s*([\d.]+)rem\b", declarations)
                if inset and float(inset[1]) >= 4.5:
                    clearance.update(re.sub(r"\s*>\s*", ">", selector.strip()) for selector in selectors.split(","))
        self.assertIn(".hero-sec .phone-download", clearance)
        self.assertIn(".hero-sec .price-card>.hero-cta", clearance)

    def test_hero_ids_and_events_are_kept(self):
        ids = {
            "main", "phone-download-style", "phone-download-script",
            "product-hunt-welcome", "product-hunt-reveal", "ai-check",
            "hero-check-address", "hero-check-result", "hero-check-status", "hero-check-answer",
            "hero-check-verdict-0", "hero-check-verdict-1", "hero-check-verdict-2",
            "hero-check-summary", "hero-check-fix", "hero-check-fix-google",
            "hero-check-fix-wildcard", "hero-check-fix-snippet", "hero-check-fix-name",
            "hero-check-fix-server", "hero-check-next", "hero-check-every",
        }
        self.assertSetEqual(ids - {attrs.get("id") for attrs in self.tags}, set())

        hero = re.search(r'<section class="hero-sec">.*?</section>', self.html, re.S)
        self.assertIsNotNone(hero, "Missing hero")
        tags = StartTags(hero[0]).attrs
        expected = {("Send Mac Link", "phone-card"), ("Buy", "home-hero"), ("Download", "home-try-free")}
        if WINDOWS:
            expected.update({("Download", "home-hero-win"), ("Download", "home-hero-mac")})
        if INTEL:
            expected.add(("Download", "home-try-free-intel"))
        if HAS_SAMPLE:
            expected.add(("Sample report", "home-hero"))
        events = {(attrs.get("data-ev"), attrs.get("data-ev-button")) for attrs in tags}
        self.assertSetEqual(expected - events, set())
        buy = next(attrs for attrs in tags if attrs.get("data-ev") == "Buy")
        self.assertTrue(buy.get("data-ev-price"))
        self.assertEqual(hero[0].count('<p class="hero-note" data-hero-sale hidden></p>'), 1)
        self.assertNotRegex(hero[0], r'HOLIDAY|NEWYEAR|\d+% off')

    def test_in_browser(self):
        result = subprocess.run(["node", "-e", BROWSER_CHECK, str(HOME_PAGE), HERO_BUY, HERO_SEND,
                                 str(int(self.sale_open))], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        print(result.stdout.strip())


if __name__ == "__main__":
    unittest.main()
