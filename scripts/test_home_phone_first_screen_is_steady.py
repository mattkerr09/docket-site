#!/usr/bin/env python3
"""Check the built offer placement, countdown, and phone button clearance."""
from html.parser import HTMLParser
from pathlib import Path
import re
import subprocess
import unittest

from test_sale_bar_tag import OFFER_URL
from render import HAS_SAMPLE, INTEL, WINDOWS

HOME_PAGE = Path(__file__).resolve().parent.parent / "site/index.html"
HERO_BUY = '.hero-sec [data-ev="Buy"][data-ev-button="home-hero"]'
HERO_SEND = ".hero-sec .phone-download [data-phone-send]"
OFFER = '[data-checkout-price="checkengine"]'

# Node also runs the existing phone download test. Playwright is optional.
BROWSER_CHECK = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const [homePath, buySelector, sendSelector, offerSelector] = process.argv.slice(1);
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
  const args = ['--mute-audio', '--disable-background-networking'];
  // A plain launch first: --single-process crashes headless Chromium on macOS
  // (EXC_BREAKPOINT, one crash box on the desktop each time). Only the macOS job
  // sandbox needs one process, so those flags stay as the fallback.
  async function start(options) {
    try {
      return await chromium.launch({...options, args});
    } catch (error) {
      if (error.message.includes("Executable doesn't exist at") || process.platform !== 'darwin') throw error;
    }
    return chromium.launch({...options, args: [...args, '--single-process', '--disable-gpu']});
  }
  try {
    return await start({});
  } catch (error) {
    if (!error.message.includes("Executable doesn't exist at")) throw error;
  }
  const chromiumPath = chromium.executablePath();
  if (fs.existsSync(chromiumPath)) return start({executablePath: chromiumPath});
  if (fs.existsSync(webkit.executablePath())) return webkit.launch();
  if (fs.existsSync(chrome)) return start({executablePath: chrome});
}

const site = path.dirname(homePath);
const api = require(saleBarPath);
const [first, second] = api.SALES;
const offer = api.offer(first.starts, 'checkengine');
// The discount applies to each of the three lines.
const holidayCart = '50% off, $48.50 until December 24';
const januaryCart = '33% off, $64.99 until January 31';
const standardCart = 'for $69 once';
const hub = 'https://kerr-affiliate-hub.kerrco.workers.dev';
const routes = { '/': 'home-hero', '/pricing/': 'pricing-page', '/download/': 'download-steps' };

async function localPage(browser, viewport) {
  const isMobile = viewport.width === 375;
  const page = await browser.newPage({viewport, isMobile, hasTouch: isMobile,
    reducedMotion: 'reduce', serviceWorkers: 'block', offline: true});
  await page.route('**/*', route => {
    const url = new URL(route.request().url());
    const fromSite = url.origin === origin &&
      (url.pathname.endsWith('/') || url.pathname === '/checkout-offers.js' || /^\/fonts\/[^/]+\.woff2$/.test(url.pathname));
    if (!fromSite) return route.abort();
    const file = path.join(site, url.pathname, url.pathname.endsWith('/') ? 'index.html' : '');
    return fs.existsSync(file) ? route.fulfill({path: file}) : route.abort();
  });
  return page;
}

async function checkFirstScreen(page, route, src, viewport) {
  await page.goto(origin + route);
  await page.evaluate(() => document.fonts.ready);
  const row = page.locator('.checkout-cta').first();
  const price = row.locator(offerSelector);
  const buy = row.locator('a');
  const countdown = row.locator('[data-checkout-time]');
  const where = `${route} at ${viewport.width}x${viewport.height}`;
  assert.equal(await price.textContent(), offer, where);
  assert.equal(await buy.getAttribute('href'), `/buy/?src=${src}`, where);
  assert.equal(await countdown.textContent(), '13 days left. Ends at midnight Eastern.', where);
  assert.equal(await page.locator(`script[src="${hub}/snippet.js"]`).count(), 1, where);
  for (const el of [price, buy, countdown]) {
    const box = await el.boundingBox();
    assert.ok(box && box.x >= 0 && box.y >= 0 && box.x + box.width <= viewport.width
      && box.y + box.height <= viewport.height, `${where}: ${JSON.stringify(box)}`);
  }
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), where);
  if (route === '/pricing/' || route === '/download/') {
    assert.equal(await page.locator('[data-checkout-price="bundle"]').textContent(),
      holidayCart);
  }
  if (route === '/' && viewport.width === 375) {
    const send = await page.locator(sendSelector).boundingBox();
    const primary = await page.locator(buySelector).boundingBox();
    assert.ok(send && send.y >= primary.y + primary.height && send.x + send.width <= viewport.width - 72,
      `Phone send must sit below Buy and clear the launcher: ${JSON.stringify(send)}`);
  }
}

async function checkDownloads(page) {
  for (const route of ['/', '/download/', '/pricing/', '/learn/seo-audit/', '/learn/javascript-rendering/',
                       '/best/screaming-frog-alternatives/', '/best/seo-audit-software-no-subscription/',
                       '/best/seo-crawler-for-windows/', '/best/white-label-seo-audit-tools/',
                       '/vs/ahrefs-site-audit-alternative/', '/ai-assistants/']) {
    await page.goto(origin + route);
    await page.evaluate(() => document.fonts.ready);
    const failures = await page.evaluate(() => {
      document.documentElement.classList.remove('mac', 'win');
      const buttons = [...document.querySelectorAll('a:is(.btn,.btn-ghost)[href^="/dl/"]')]
        .filter(button => button.offsetWidth);
      const errors = [];
      for (const button of buttons) {
        const box = button.getBoundingClientRect();
        const range = document.createRange();
        range.selectNodeContents(button);
        if (box.left < 0 || box.right > innerWidth || range.getClientRects().length !== 1 ||
            button.scrollWidth > button.clientWidth) errors.push(button.dataset.evButton);
      }
      if (!buttons.length) errors.push('no visible downloads');
      return errors;
    });
    assert.deepEqual(failures, [], route + ' at ' + page.viewportSize().width + 'px: ' + failures);
  }
}

async function checkOtherPages(page) {
  for (const [route, src] of [['/dl/', 'dl-pro'], ['/thank-you/', 'thank-you-pro'],
                              ['/ai-crawlers/hosts/webflow/', 'host-webflow']]) {
    await page.goto(origin + route);
    const buy = page.locator(`main a[href="/buy/?src=${src}"]`);
    assert.ok(await buy.isVisible(), route);
    assert.equal(await buy.locator('..').locator(offerSelector).textContent(), offer, route);
    assert.equal(await page.locator(`script[src="${hub}/snippet.js"]`).count(), 1, route);
  }
  await page.goto(origin + '/thank-you/?status=failed');
  assert.ok(await page.locator('#ty-pro').isVisible());
  assert.ok(!await page.locator('#ty-activate').isVisible());
  await page.goto(origin + '/thank-you/?status=succeeded');
  assert.ok(!await page.locator('#ty-pro').isVisible());
  assert.ok(await page.locator('#ty-activate').isVisible());
  assert.equal(await page.locator('[data-checkout-price="crisp"]').textContent(), api.offer(first.starts, 'crisp'));
  assert.equal(await page.locator('[data-checkout-price="outlier"]').textContent(), offer);
  await page.goto(origin + '/learn/seo-audit/');
  const inlineOffer = page.locator('main a[href^="/buy/?src="] ' + offerSelector).first();
  assert.equal(await inlineOffer.textContent(), offer);
}

async function checkDateChange(page, route) {
  await page.clock.install({time: new Date(first.ends - 120000)});
  await page.clock.pauseAt(new Date(first.ends - 1000));
  await page.goto(origin + route);
  const bundle = page.locator('[data-checkout-price="bundle"]');
  const row = page.locator('.checkout-cta').first();
  const price = row.locator(offerSelector);
  assert.equal(await price.textContent(), offer);
  assert.equal(await row.locator('[data-checkout-time]').textContent(),
    'Less than 1 minute left. Ends at midnight Eastern.');
  if (route !== '/') assert.equal(await bundle.textContent(), holidayCart);
  await page.clock.runFor(999);
  assert.equal(await price.textContent(), offer);
  await page.clock.runFor(1);
  assert.equal(await price.textContent(), '$39 once.');
  if (route !== '/') assert.equal(await bundle.textContent(), standardCart);
  assert.ok(!await row.locator('[data-checkout-time]').isVisible());
  await page.clock.fastForward(second.starts - first.ends - 1);
  assert.equal(await price.textContent(), '$39 once.');
  await page.clock.runFor(1);
  if (route !== '/') assert.equal(await bundle.textContent(), januaryCart);
  assert.equal(await price.textContent(), api.offer(second.starts, 'checkengine'));
  const afterSale = second.ends;
  await page.clock.setFixedTime(new Date(afterSale));
  await page.reload();
  assert.equal(await price.textContent(), '$39 once.');
  if (route !== '/') assert.equal(await bundle.textContent(), standardCart);
  assert.ok(!await row.locator('[data-checkout-time]').isVisible());
}

async function withBrowser(check) {
  const browser = await launch();
  if (!browser) {
    console.log('NOT RUN: no browser');
    return false;
  }
  try {
    await check(browser);
    return true;
  } finally {
    await browser.close();
  }
}

(async () => {
  for (const viewport of [{width: 375, height: 667}, {width: 1280, height: 720}]) {
    const checked = await withBrowser(async browser => {
      const page = await localPage(browser, viewport);
      await page.clock.setFixedTime(new Date('2026-12-11T23:42:00Z'));
      for (const [route, src] of Object.entries(routes)) await checkFirstScreen(page, route, src, viewport);
      await checkOtherPages(page);
      if (viewport.width === 375) {
        for (const width of [375, 320, 390, 430]) {
          await page.setViewportSize({width, height: width === 320 ? 568 : 667});
          await checkDownloads(page);
        }
      }
    });
    if (!checked) return;
  }
  for (const route of Object.keys(routes)) {
    await withBrowser(async browser => checkDateChange(await localPage(browser, {width: 375, height: 667}), route));
  }
  console.log('Browser checks passed at 375x667 and 1280x720');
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

    def test_offer_is_in_the_buy_button_row(self):
        for path, button in ((HOME_PAGE, "home-hero"),
                             (HOME_PAGE.parent / "pricing/index.html", "pricing-page"),
                             (HOME_PAGE.parent / "download/index.html", "download-steps")):
            with self.subTest(path=path):
                html = path.read_text(encoding="utf-8")
                row = re.search(r'<div class="checkout-cta">.*?</a></div>', html, re.S)
                self.assertIsNotNone(row)
                self.assertIn(OFFER[1:-1], row[0])
                self.assertIn(f'href="/buy/?src={button}"', row[0])

    def test_download_pages_have_a_tagged_buy_and_hub_snippet(self):
        hub_script = "https://kerr-affiliate-hub.kerrco.workers.dev/snippet.js"
        for path in sorted(HOME_PAGE.parent.rglob("*.html")):
            tags = StartTags(path.read_text(encoding="utf-8")).attrs
            has_download = any(attrs.get("data-ev") == "Download"
                               or attrs.get("href", "").startswith("/dl/?") for attrs in tags)
            if has_download or path.parent.name in {"dl", "thank-you"}:
                with self.subTest(path=path):
                    self.assertTrue(any(re.fullmatch(r"/buy/\?src=[a-z0-9_.-]{1,60}", attrs.get("href", ""))
                                        for attrs in tags))
                    self.assertEqual(sum(attrs.get("src") == hub_script for attrs in tags), 1)
                    self.assertEqual(sum(attrs.get("src") == OFFER_URL for attrs in tags), 1)

    def test_hero_ids_and_events_are_kept(self):
        ids = {
            "main", "phone-download-style", "phone-download-script",
            "ai-check",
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
            self.assertRegex(hero[0], r'Intel Mac\? <a [^>]*aria-label="Get the app for Mac \(Intel\)" '
                             r'[^>]*data-ev-button="home-try-free-intel">Get the app for Mac \(Intel\)</a>')
        if HAS_SAMPLE:
            expected.add(("Sample report", "home-hero"))
        events = {(attrs.get("data-ev"), attrs.get("data-ev-button")) for attrs in tags}
        self.assertSetEqual(expected - events, set())
        buy = next(attrs for attrs in tags if attrs.get("data-ev") == "Buy")
        self.assertTrue(buy.get("data-ev-price"))

    def test_in_browser(self):
        result = subprocess.run(["node", "-e", BROWSER_CHECK, str(HOME_PAGE), HERO_BUY, HERO_SEND,
                                 OFFER], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        print(result.stdout.strip())


if __name__ == "__main__":
    unittest.main()
