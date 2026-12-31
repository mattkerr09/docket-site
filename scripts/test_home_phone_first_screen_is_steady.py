#!/usr/bin/env python3
"""Check the built offer placement, countdown, and phone button clearance."""
from html.parser import HTMLParser
from pathlib import Path
import re
import subprocess
import unittest

from node_guard import finishing
from test_sale_bar_tag import OFFER_URL
from render import HAS_SAMPLE, INTEL, WINDOWS

HOME_PAGE = Path(__file__).resolve().parent.parent / "site/index.html"
HERO_BUY = '.hero .buy[data-ev="Buy"]:visible'
HERO_SEND = ".hero [data-phone-send]"
OFFER = '[data-checkout-price="checkengine"]'

# Node also runs the existing phone download test. Playwright is optional.
BROWSER_CHECK = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const [homePath, buySelector, sendSelector, offerSelector, sealPath] = process.argv.slice(1);
const origin = 'https://docket.test';
const saleBarPath = path.join(path.dirname(homePath), 'sale-bar.js');

// Every request is answered below. The browser itself has no route to the internet, so no press can reach the checkout.
async function sealedBrowser() {
  let playwright;
  try {
    playwright = require('playwright');
  } catch (error) {
    if (error.code === 'MODULE_NOT_FOUND') return;
    throw error;
  }
  const {launchSealed} = require(sealPath);
  const {chromium, webkit} = playwright;
  const chrome = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome';
  const args = ['--mute-audio', '--disable-background-networking'];
  // Never add --single-process: it crashes headless Chromium on macOS, one crash box each time.
  const start = options => launchSealed(chromium, {...options, args});
  try {
    return await start({});
  } catch (error) {
    if (!error.message.includes("Executable doesn't exist at")) throw error;
  }
  const chromiumPath = chromium.executablePath();
  if (fs.existsSync(chromiumPath)) return start({executablePath: chromiumPath});
  if (fs.existsSync(webkit.executablePath())) return launchSealed(webkit);
  if (fs.existsSync(chrome)) return start({executablePath: chrome});
}

const site = path.dirname(homePath);
const api = require(saleBarPath);
const [first, second] = api.SALES;
const offer = api.offer(first.starts, 'checkengine');
// The bundle has its own fixed price.
const holidayCart = 'only $34.99 until December 24. Then $69';
const januaryCart = 'only $34.99 until January 31. Then $69';
const standardCart = 'for $69 once';
const hub = 'https://kerr-affiliate-hub.kerrco.workers.dev';
const routes = { '/': 'home-hero', '/pricing/': 'pricing-page', '/download/': 'download-steps' };

async function localPage(browser, viewport, options = {}) {
  const isMobile = viewport.width <= 430;
  const page = await browser.newPage({viewport, isMobile, hasTouch: isMobile,
    reducedMotion: 'reduce', serviceWorkers: 'block', offline: true,
    userAgent: isMobile ? 'Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)' :
      'Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)', ...options});
  await page.route('**/*', route => {
    const url = new URL(route.request().url());
    const fromSite = url.origin === origin &&
      (url.pathname.endsWith('/') || url.pathname === '/checkout-offers.js' ||
        /^(?:\/fonts|\/css|\/assets)\//.test(url.pathname));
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
  const isHome = route === '/';
  const buy = isHome ? page.locator(buySelector) : row.locator('a');
  if (isHome && viewport.width <= 430) src = 'home-phone-line';
  const countdown = row.locator('[data-checkout-time]');
  const where = `${route} at ${viewport.width}x${viewport.height}`;
  assert.equal(await price.textContent(), offer, where);
  assert.equal(await buy.getAttribute('href'), `/buy/?src=${src}`, where);
  assert.equal(await countdown.textContent(), '13 days left. Ends at midnight Eastern.', where);
  assert.equal(await page.locator(`script[src="${hub}/snippet.js"]`).count(), 1, where);
  for (const el of [price, buy, countdown]) {
    const box = await el.boundingBox();
    // The download page puts both downloads and the free line first on a phone, so Buy may start below them.
    const below = route === '/download/' && viewport.width === 375;
    assert.ok(box && box.x >= 0 && box.y >= 0 && box.x + box.width <= viewport.width
      && (below || box.y + box.height <= viewport.height), `${where}: ${JSON.stringify(box)}`);
  }
  assert.ok(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), where);
  if (route === '/pricing/' || route === '/download/') {
    assert.equal(await page.locator('[data-checkout-price="bundle"]').textContent(),
      holidayCart);
  }
  if (route === '/' && viewport.width === 375) {
    const send = await page.locator(sendSelector).boundingBox();
    const primary = await page.locator(buySelector).boundingBox();
    assert.ok(send && primary && send.height >= 44 && primary.height >= 44 &&
      send.x + send.width <= viewport.width - 72 && send.y + send.height <= viewport.height,
      `Phone send has its own tap area, clear of the launcher: ${JSON.stringify(send)}`);
    const overlap = send.x < primary.x + primary.width && primary.x < send.x + send.width &&
      send.y < primary.y + primary.height && primary.y < send.y + send.height;
    assert.ok(!overlap, 'Buy and Send do not overlap');
  }
}

async function checkDownloads(page) {
  for (const route of ['/download/', '/pricing/', '/learn/seo-audit/', '/learn/javascript-rendering/',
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
  assert.equal(await page.locator('[data-checkout-price="outlier"]').textContent(), api.offer(first.starts, 'outlier'));
  await page.goto(origin + '/learn/seo-audit/');
  const box = page.locator('main .answer-box');
  assert.equal(await box.locator('a[data-ev="Buy"]').innerText(), 'Buy Check Engine');
  assert.equal(await box.locator('p').textContent(), offer + '. ' + api.after(first.starts, 'checkengine') + ' 30-day refund.');
}

async function checkDateChange(page, route) {
  await page.clock.install({time: new Date(first.ends - 120000)});
  await page.clock.pauseAt(new Date(first.ends - 1000));
  await page.goto(origin + route);
  await page.evaluate(() => document.fonts.ready);
  const bundle = page.locator('[data-checkout-price="bundle"]');
  const row = page.locator('.checkout-cta').first();
  const price = row.locator(offerSelector);
  const homeActions = page.locator('.hero .actions a:visible, #buy a:visible, .close .actions a:visible');
  const positions = async () => homeActions.evaluateAll(controls => controls.map(el => {
    const rect = el.getBoundingClientRect();
    return [rect.x, rect.y, rect.width, rect.height];
  }));
  const before = route === '/' ? await positions() : [];
  assert.equal(await price.textContent(), offer);
  assert.equal(await row.locator('[data-checkout-time]').textContent(),
    'Less than 1 minute left. Ends at midnight Eastern.');
  if (route !== '/') assert.equal(await bundle.textContent(), holidayCart);
  await page.clock.runFor(999);
  assert.equal(await price.textContent(), offer);
  await page.clock.runFor(1);
  assert.equal(await price.textContent(), '$39 once.');
  if (route === '/') assert.deepEqual(await positions(), before, 'offer expiry moved a home action');
  if (route !== '/') assert.equal(await bundle.textContent(), standardCart);
  assert.ok(!await row.locator('[data-checkout-time]').isVisible());
  await page.clock.fastForward(second.starts - first.ends - 1);
  assert.equal(await price.textContent(), '$39 once.');
  await page.clock.runFor(1);
  if (route !== '/') assert.equal(await bundle.textContent(), januaryCart);
  assert.equal(await price.textContent(), api.offer(second.starts, 'checkengine'));
  if (route === '/') {
    assert.deepEqual(await positions(), before, 'next sale moved a home action');
    // The test clock cannot jump more than 2^31 ms (24 days) at once, and this sale is longer than that.
    const half = Math.floor((second.ends - second.starts) / 2);
    await page.clock.fastForward(half);
    assert.equal(await price.textContent(), api.offer(second.starts, 'checkengine'));
    await page.clock.fastForward(second.ends - second.starts - half - 1);
    assert.equal(await price.textContent(), api.offer(second.starts, 'checkengine'));
    await page.clock.runFor(1);
    assert.equal(await price.textContent(), '$39 once.');
    assert.deepEqual(await positions(), before, 'New Year sale expiry moved a home action');
  }
  const afterSale = second.ends;
  await page.clock.setFixedTime(new Date(afterSale));
  await page.reload();
  assert.equal(await price.textContent(), '$39 once.');
  if (route !== '/') assert.equal(await bundle.textContent(), standardCart);
  assert.ok(!await row.locator('[data-checkout-time]').isVisible());
}

// Both downloads show side by side on a computer, the visitor's own first.
async function checkBothDownloads(page, first, second) {
  const a = await page.locator('.hero ' + first).boundingBox();
  const b = await page.locator('.hero ' + second).boundingBox();
  assert.ok(a && b, 'a computer shows both downloads');
  assert.ok(Math.abs(a.y - b.y) < 2, 'the two downloads are side by side');
  assert.ok(a.x + a.width <= b.x, 'the visitor\'s own download comes first');
}

async function checkHomeActions(browser) {
  const mac = await localPage(browser, {width: 1280, height: 800});
  const downloads = [];
  await mac.route(/\/dl\/\?/, route => {
    downloads.push(new URL(route.request().url()));
    return route.fulfill({status: 204});
  });
  for (const [label, source, file] of [
    ['Apple silicon', 'home-try-free', /arm64\.dmg$/],
    ['Intel Mac', 'home-try-free-intel', /x86_64\.dmg$/]
  ]) {
    await mac.goto(origin + '/');
    await checkBothDownloads(mac, '.choose', '.windows');
    const chooser = mac.locator('.hero .choose');
    await chooser.locator('summary').click();
    assert.ok(await chooser.locator('.mac-list').isVisible());
    await chooser.locator('summary').press('Escape');
    assert.ok(!await chooser.locator('.mac-list').isVisible());
    await chooser.locator('summary').click();
    // Read the address from the response: the request is seen before the handler above has noted it.
    const [answer] = await Promise.all([
      mac.waitForResponse(response => response.url().includes('/dl/?src=' + source + '&')),
      chooser.getByText(label, {exact: true}).click()
    ]);
    const asked = new URL(answer.url()).searchParams;
    assert.equal(asked.get('src'), source);
    assert.equal(asked.get('ct'), '1');
    assert.match(asked.get('to'), file);
  }
  assert.equal(downloads.length, 2);

  const win = await localPage(browser, {width: 1280, height: 800},
    {userAgent: 'Mozilla/5.0 (Windows NT 10.0; Win64; x64)'});
  // Include the space taken by the New Year sale bar in the desktop measurements.
  await win.clock.setFixedTime(new Date(second.starts));
  await win.route(origin + '/js/year-sale.js*', route => route.fulfill({path: path.join(site, 'js/year-sale.js')}));
  await win.goto(origin + '/');
  assert.ok(await win.locator('#year-sale').isVisible());
  await checkBothDownloads(win, '.windows', '.choose');
  assert.match(await win.locator('.hero .windows').getAttribute('href'), /-x64-setup\.exe$/);

  for (const [width, height] of [[1280, 720], [1440, 900]]) {
    await win.setViewportSize({width, height});
    await win.evaluate(() => document.fonts.ready);
    const where = `Home at ${width}x${height}`;
    const field = await win.locator('.hero .checker-row').boundingBox();
    const trust = await win.locator('.hero .trust').boundingBox();
    assert.ok(Math.abs(trust.x - field.x) < 1 && Math.abs(trust.width - field.width) < 1, where);
    const items = await win.locator('.hero .trust li').evaluateAll(list => list.map(li => {
      const {left, right, top, height} = li.getBoundingClientRect();
      return {left, right, top, height, line: parseFloat(getComputedStyle(li).lineHeight)};
    }));
    assert.equal(new Set(items.map(item => item.top)).size, 2, where);
    for (const item of items) {
      assert.ok(item.left >= field.x && item.right <= field.x + field.width &&
        item.height <= item.line + 1, `${where}: ${JSON.stringify(item)}`);
    }
    for (const selector of ['.choose summary', '.windows']) {
      const button = await win.locator('.hero ' + selector).boundingBox();
      assert.ok(button && button.y >= 0 && button.y + button.height <= height, `${where}: ${selector}`);
    }
  }

  const phone = await localPage(browser, {width: 375, height: 667});
  await phone.addInitScript(() => {
    window.homePresses = [];
    document.addEventListener('click', event => {
      const control = event.target.closest('.hero .actions a');
      if (control) window.homePresses.push(control.dataset.evButton);
    }, true);
    navigator.share = async info => { window.shared = info.url; };
    Object.defineProperty(navigator, 'clipboard', {
      value: {writeText: async text => { window.copied = text; }}
    });
  });
  await phone.goto(origin + '/?ref=chatgpt');
  await phone.evaluate(() => document.fonts.ready);
  for (const width of [320, 375, 390, 430]) {
    await phone.setViewportSize({width, height: width === 320 ? 568 : 667});
    for (const control of [phone.locator(buySelector), phone.locator(sendSelector), phone.locator('#home-check button')]) {
      const box = await control.boundingBox();
      assert.ok(box && box.x >= 0 && box.x + box.width <= width &&
        box.y + box.height <= phone.viewportSize().height, `${width}: ${JSON.stringify(box)}`);
    }
    assert.ok(await phone.evaluate(() => document.documentElement.scrollWidth <= innerWidth));
  }
  assert.ok(!await phone.locator('.hero .windows').isVisible());
  assert.ok(!await phone.locator('.hero .choose').isVisible());
  assert.match(await phone.locator(sendSelector).getAttribute('href'), /^mailto:\?/);
  if (browser.browserType().name() === 'chromium') {
    const session = await phone.context().newCDPSession(phone);
    for (const selector of [buySelector, sendSelector]) {
      const {x, y, width, height} = await phone.locator(selector).boundingBox();
      await session.send('Input.dispatchTouchEvent', {
        type: 'touchStart', touchPoints: [{x: x + width / 2, y: y + height / 2}]
      });
      await session.send('Input.dispatchTouchEvent', {type: 'touchCancel', touchPoints: []});
    }
    assert.deepEqual(await phone.evaluate(() => window.homePresses), []);
    assert.equal(phone.url(), origin + '/?ref=chatgpt');
    await session.detach();
  }
  await phone.locator('[data-phone-copy]').click();
  assert.equal(await phone.evaluate(() => window.copied), origin + '/download/?ref=chatgpt');
  await phone.locator('[data-send-mac-link]').click();
  assert.match(await phone.evaluate(() => window.shared), /utm_source=phone-share/);

  const siteAddress = 'https://example.test/a?private=1&b=2';
  await phone.locator('#home-check-url').fill(siteAddress);
  await phone.locator('#home-check button').click();
  await phone.waitForURL(url => url.pathname === '/tools/website-checker/');
  const checked = new URL(phone.url());
  assert.equal(checked.search, '');
  // The checker page reads the address after the hash, puts it in its own box and takes it out of the address bar.
  assert.equal(await phone.locator('#checker-url').inputValue(), siteAddress);

  const noScript = await localPage(browser, {width: 375, height: 667}, {javaScriptEnabled: false});
  await noScript.goto(origin + '/');
  const fallback = noScript.locator(sendSelector);
  assert.equal(await fallback.getAttribute('href'), '/download/');
  assert.match(await fallback.innerText(), /Get the app link/);
  assert.ok(await noScript.locator(buySelector).isVisible());
}

async function withBrowser(check) {
  const browser = await sealedBrowser();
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
      await page.clock.setFixedTime(new Date(first.ends - 13 * 86400000 - 60000));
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
  await withBrowser(checkHomeActions);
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
                end = '</section>' if path == HOME_PAGE else '</a></div>'
                row = re.search(r'<div class="checkout-cta" data-kc-cta>.*?' + end, html, re.S)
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
        ids = {"main", "phone-download-script", "ai-check", "home-check", "hero-recording", "watch"}
        self.assertSetEqual(ids - {attrs.get("id") for attrs in self.tags}, set())

        hero = re.search(r'<section class="wrap hero" .*?</section>', self.html, re.S)
        self.assertIsNotNone(hero, "Missing hero")
        tags = StartTags(hero[0]).attrs
        expected = {("Send Mac Link", "phone-card"), ("Buy", "home-hero"),
                    ("Buy", "home-phone-line"), ("Download", "home-try-free")}
        if WINDOWS:
            expected.add(("Download", "home-hero-win"))
        if INTEL:
            expected.add(("Download", "home-try-free-intel"))
            self.assertRegex(hero[0], r'aria-label="Download for Intel Mac"'
                             r'[^>]*data-ev-button="home-try-free-intel">Intel Mac</a>')
        if HAS_SAMPLE:
            expected.add(("Sample report", "home-hero"))
        events = {(attrs.get("data-ev"), attrs.get("data-ev-button")) for attrs in tags}
        self.assertSetEqual(expected - events, set())
        buy = next(attrs for attrs in tags if attrs.get("data-ev") == "Buy")
        self.assertTrue(buy.get("data-ev-price"))

    def test_in_browser(self):
        result = subprocess.run(["node", "-e", finishing(BROWSER_CHECK), str(HOME_PAGE), HERO_BUY, HERO_SEND,
                                 OFFER, str(Path(__file__).with_name("sealed.cjs"))], capture_output=True, text=True, timeout=60)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        print(result.stdout.strip())


if __name__ == "__main__":
    unittest.main()
