#!/usr/bin/env python3
"""Guide pages show one line and a priced Buy button straight after their answer, and keep the Buy block at the foot.

Reads every built page of these kinds, then opens one of each kind in WebKit at 390 and 320 px wide, today and on the days
the price changes. Skipping is not passing: with no browser this fails."""
from pathlib import Path
import os
import re
import subprocess
import sys

sys.path.insert(0, str(Path(__file__).resolve().parent))
from render import APP_CRAWLERS, SITE  # noqa: E402

KINDS = ["ai-crawlers/gptbot", "ai-crawlers/cloudflarebrowserrenderingcrawler", "ai-crawlers", "ai-crawlers/hosts",
         "ai-crawlers/hosts/cloudflare", "checks/perf-page-weight", "checks", "index/ai-crawler-blocking-2026-10",
         "index/ai-directives", "index/llms-txt-adoption-2026-10", "tools/title-ii-date", "tools"]

CHECK = r"""
const fs = require('node:fs'), path = require('node:path');
const {webkit, devices} = require('playwright');
const [site, ...kinds] = process.argv.slice(1), origin = 'https://checkengineseo.com';
const types = {'.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.svg': 'image/svg+xml',
               '.png': 'image/png', '.webp': 'image/webp', '.woff2': 'font/woff2', '.json': 'application/json'};
(async () => {
  const browser = await webkit.launch(), bad = [];
  for (const [day, price] of [['2026-12-23T12:00:00Z', '50% off, only $19.50 until December 24'],
                              ['2026-12-26T12:00:00Z', '33% off, only $26.13 until January 31'], ['2027-02-02T12:00:00Z', '$39']]) {
    const context = await browser.newContext({...devices['iPhone 13'], viewport: {width: 390, height: 664}, serviceWorkers: 'block'});
    const page = await context.newPage();
    await page.clock.setFixedTime(new Date(day));
    await page.route('**/*', route => {
      const url = new URL(route.request().url());
      if (url.origin !== origin) return route.abort();
      let file = path.join(site, decodeURIComponent(url.pathname));
      if (url.pathname.endsWith('/')) file = path.join(file, 'index.html');
      return fs.existsSync(file) ? route.fulfill({path: file, contentType: types[path.extname(file)]}) : route.abort();
    });
    for (const kind of kinds) for (const width of [390, 320]) {
      await page.setViewportSize({width, height: 664});
      await page.goto(`${origin}/${kind}/`);
      await page.evaluate(() => document.fonts.ready);
      const r = await page.evaluate(() => {
        const buy = document.querySelector('.top-buy .buy-btn'), box = buy.getBoundingClientRect();
        const answer = document.querySelector('.top-buy').previousElementSibling;
        const before = (answer.tagName === 'STYLE' ? answer.previousElementSibling : answer).getBoundingClientRect();
        return {top: Math.round(box.top), bottom: Math.round(box.bottom), after: Math.round(box.top - before.bottom), left: box.left, right: box.right,
                words: buy.innerText.replace(/\s+/g, ' ').trim(), wide: document.documentElement.scrollWidth};
      });
      const at = `/${kind}/ at ${width}px on ${day.slice(0, 10)}`;
      if (day.startsWith('2026-12-23')) console.log(at, JSON.stringify(r));
      if (!r.words.startsWith('Buy Check Engine') || !r.words.includes(price)) bad.push(`${at}: Buy says "${r.words}"`);
      if (r.wide > width || r.left < 0 || r.right > width) bad.push(`${at}: the page is ${r.wide}px wide`);
      // The October survey's answer is itself most of a screen, so Buy may end on the second screen, never later.
      if (r.after > 200 || r.bottom > 2 * 664) bad.push(`${at}: Buy is ${r.after}px after the answer and ends ${r.bottom}px down`);
    }
    await context.close();
  }
  await browser.close();
  for (const line of bad.slice(0, 12)) console.log('FAIL ' + line);
  process.exit(bad.length ? 1 : 0);
})().catch(error => { console.log('FAIL ' + error.message.split('\n')[0]); process.exit(1) });
"""


def built() -> list[Path]:
    pages = [p for part in ("ai-crawlers", "checks") for p in sorted((SITE / part).rglob("index.html"))]
    pages += [SITE / kind / "index.html" for kind in KINDS if kind.startswith(("index/", "tools"))]
    return [p for p in pages if 'http-equiv="refresh"' not in p.read_text()]


def main() -> int:
    bad, seen = [], set()
    pages = built()
    for page in pages:
        name = "/" + str(page.parent.relative_to(SITE)) + "/"
        main_part = page.read_text().partition('<main id="main">')[2]
        noindex = 'content="noindex' in page.read_text()[:6000]
        tags = re.findall(r'href="/buy/\?src=([^"&]+)"', main_part)
        top = [t for t in tags if t.endswith("-top-buy")]
        if noindex and not top:
            continue
        if len(top) != 1 or tags[0] != top[0]:
            bad.append(f"{name}: Buy after the answer is missing, repeated or not first: {top}")
        elif len(tags) < 2:
            bad.append(f"{name}: the Buy block at the foot is gone")
        elif len(top[0]) > 60 or top[0] in seen:
            bad.append(f"{name}: tag {top[0]} is too long or used twice")
        seen.update(top)
    app = Path(os.environ.get("DOCKET_APP", "")) / "backend/seo_engine/robots.py"
    if not app.is_file():
        bad.append("set DOCKET_APP: the crawler names were not compared with the app")
    else:
        listed = app.read_text().partition("AI_USER_AGENTS: Dict")[2].partition("\n}")[0]
        names = set(re.findall(r'^    "([^"]+)": \{', listed, re.M))
        if names != APP_CRAWLERS:
            bad.append(f"the app's crawler list differs: {sorted(names ^ APP_CRAWLERS)}")
    print(f"{len(pages)} pages read, {len(seen)} with Buy after the answer")
    run = subprocess.run(["node", "-e", CHECK, str(SITE), *KINDS], text=True, capture_output=True, timeout=240, env=os.environ)
    print((run.stdout + run.stderr[-600:]).strip())
    for line in bad[:12]:
        print("FAIL " + line)
    ok = not bad and seen and run.returncode == 0
    print("TOP BUY ok" if ok else "TOP BUY failed")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
