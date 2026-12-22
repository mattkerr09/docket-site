#!/usr/bin/env python3
"""On an iPhone screen, /pricing/ shows the whole Buy button first, and the chat button never covers a price or Buy.

Reads the built pages in WebKit at 390x664 with the real chat button and sale scripts loaded. Skipping is not passing:
with no browser or no chat button this fails and says which."""
from pathlib import Path
import os
import subprocess
import sys

SITE = Path(__file__).resolve().parent.parent / "site"

CHECK = r"""
const fs = require('node:fs'), path = require('node:path');
const {webkit, devices} = require('playwright');
const site = process.argv[1], origin = 'https://checkengineseo.com';
const allowed = ['https://kerr-lead-agent.kerrco.workers.dev/embed.js',
                 'https://kerr-affiliate-hub.kerrco.workers.dev/snippet.js'];
const types = {'.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml',
               '.png': 'image/png', '.webp': 'image/webp', '.woff2': 'font/woff2', '.json': 'application/json'};
(async () => {
  const browser = await webkit.launch(), bad = [];
  const context = await browser.newContext({...devices['iPhone 13'], viewport: {width: 390, height: 664}, serviceWorkers: 'block'});
  const page = await context.newPage();
  await page.route('**/*', route => {
    const url = new URL(route.request().url());
    if (allowed.includes(url.origin + url.pathname)) return route.continue();
    if (url.origin !== origin) return route.abort();
    let file = path.join(site, decodeURIComponent(url.pathname));
    if (url.pathname.endsWith('/')) file = path.join(file, 'index.html');
    return fs.existsSync(file) ? route.fulfill({path: file, contentType: types[path.extname(file)]}) : route.abort();
  });
  for (const where of ['/', '/pricing/', '/download/']) {
    await page.goto(origin + where);
    await page.evaluate(() => document.fonts.ready);
    await page.waitForSelector('#kc-agent-host', {state: 'attached', timeout: 20000})
      .catch(() => { throw new Error(where + ': the chat button did not load, so nothing was checked') });
    await page.waitForTimeout(500);
    const start = await page.evaluate(() => {
      const box = e => { const r = e.getBoundingClientRect(); return {top: Math.round(r.top), bottom: Math.round(r.bottom)} };
      return {buy: box(document.querySelector('.checkout-cta .buy-btn')), price: box(document.querySelector('.checkout-price strong')),
              h1: box(document.querySelector('h1')), wide: document.documentElement.scrollWidth, tall: document.documentElement.scrollHeight};
    });
    console.log(where, JSON.stringify(start));
    if (start.wide > 390) bad.push(`${where}: the page is ${start.wide}px wide on a 390px screen`);
    if (where === '/pricing/' && (start.buy.bottom > 664 || start.price.top < start.h1.bottom))
      bad.push(`${where}: price and Buy are not under the headline on the first screen: ${JSON.stringify(start)}`);
    let shown = 0;
    for (let y = 0; y < start.tall - 664 + 40; y += 40) {
      const r = await page.evaluate(async y => {
        scrollTo(0, y);
        await new Promise(done => setTimeout(done, 130));
        const host = document.getElementById('kc-agent-host');
        const button = host.shadowRoot ? host.shadowRoot.querySelector('button') : host.querySelector('button');
        const b = (button || host).getBoundingClientRect();
        if (getComputedStyle(host).visibility === 'hidden' || !b.width) return {shown: false};
        const first = document.querySelector('.buy-block .buy-btn').getBoundingClientRect();
        const hits = [...document.querySelectorAll('[data-checkout-price],[data-offer-copy],[data-checkout-time],a[href*="/buy/"]')]
          .filter(e => [...e.getClientRects()].some(r => r.width && r.left < b.right && r.right > b.left && r.top < b.bottom && r.bottom > b.top))
          .map(e => e.textContent.trim().slice(0, 60));
        return {shown: true, early: first.bottom > b.top, hits, at: [b.left, b.top, b.width].map(Math.round)};
      }, y);
      if (r.shown) shown++;
      if (r.shown && r.early) bad.push(`${where} at ${y}: the chat button shows before Buy has scrolled up past it`);
      if (r.shown && r.hits.length) bad.push(`${where} at ${y}: the chat button at ${r.at} covers "${r.hits[0]}"`);
    }
    if (!shown) bad.push(`${where}: the chat button never showed at all`);
    console.log(where, 'chat button shown at', shown, 'scroll positions');
  }
  // Long names and addresses must not make a small phone's page slide sideways.
  await page.setViewportSize({width: 320, height: 664});
  for (const where of ['/', '/pricing/', '/download/', '/ai-crawlers/gptbot/', '/ai-crawlers/google-notebooklm/',
                       '/ai-crawlers/cloudflarebrowserrenderingcrawler/']) {
    await page.goto(origin + where);
    await page.evaluate(() => document.fonts.ready);
    const wide = await page.evaluate(() => document.documentElement.scrollWidth);
    console.log(where, 'is', wide, 'px wide on a 320 px screen');
    if (wide > 320) bad.push(`${where}: the page is ${wide}px wide on a 320px screen`);
  }
  await browser.close();
  for (const line of bad.slice(0, 12)) console.log('FAIL ' + line);
  process.exit(bad.length ? 1 : 0);
})().catch(error => { console.log('FAIL ' + error.message.split('\n')[0]); process.exit(1) });
"""


def main() -> int:
    run = subprocess.run(["node", "-e", CHECK, str(SITE)], text=True, capture_output=True, timeout=240, env=os.environ)
    print((run.stdout + run.stderr[-600:]).strip())
    print("PHONE BUY ok" if run.returncode == 0 else "PHONE BUY failed")
    return run.returncode


if __name__ == "__main__":
    sys.exit(main())
