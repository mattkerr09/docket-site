#!/usr/bin/env python3
"""Check the chat launcher and footer control in WebKit with every request served offline."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

from test_thank_you_review_ask import environment, scratch_copy

ROOT = Path(__file__).resolve().parents[1]

# Match the widget's fixed host, 44px phone circle, intrinsic desktop pill,
# checkout avoidance and 72px end space. No conversation or network code.
EMBED = r"""
(() => {
  const host = document.createElement('div');
  host.id = 'kc-agent-host';
  host.style.cssText = 'position:fixed;right:16px;bottom:16px;z-index:2147483000';
  const root = host.attachShadow({mode: 'open'});
  root.innerHTML = `<style>
    :host{all:initial}
    *{box-sizing:border-box;font-family:ui-sans-serif,-apple-system,BlinkMacSystemFont,"Segoe UI",Inter,sans-serif}
    button{display:inline-flex;align-items:center;gap:.5rem;min-height:44px;padding:.6rem 1.05rem;
      border:0;border-radius:100px;background:#111114;color:#fff;font-size:.88rem;font-weight:600}
    @media(max-width:640px){span{display:none}button{width:48px;height:48px;padding:0;justify-content:center}}
    @media(max-width:480px){button{width:44px;height:44px}}
    [role="dialog"]{position:fixed;right:16px;bottom:72px;width:240px;padding:16px;background:white}
    [hidden]{display:none!important}
  </style><button class="kcw-btn" part="button" aria-label="Ask a question">
    <svg width="16" height="16" viewBox="0 0 24 24"><circle cx="12" cy="12" r="9" fill="currentColor"/></svg>
    <span>Ask a question</span></button><div role="dialog" hidden>How can I help?</div>`;
  const button = root.querySelector('button');
  const panel = root.querySelector('[role="dialog"]');
  button.addEventListener('click', () => { panel.hidden = false; });
  const space = document.createElement('div');
  space.id = 'kc-agent-space';
  space.setAttribute('aria-hidden', 'true');
  const css = document.createElement('style');
  css.textContent = '#kc-agent-space{display:none}@media(max-width:480px){#kc-agent-space{display:block;height:72px}}';
  document.head.append(css);
  document.body.append(host, space);
  const cta = 'a[href*="/buy/"],a[href*="/dl/"],a[href*="checkout.dodopayments"],a[href$=".dmg"],'
    + 'a[href*="#download"],a[href*="#pricing"],a[href$="/download/"],[data-kc-cta]';
  function stepAside() {
    const pill = button.getBoundingClientRect();
    const hit = [...document.querySelectorAll(cta)].some(link => {
      const box = link.getBoundingClientRect();
      return box.width > 0 && box.left < pill.right && box.right > pill.left
        && box.top < pill.bottom && box.bottom > pill.top;
    });
    host.style.visibility = hit ? 'hidden' : '';
  }
  addEventListener('scroll', stepAside, {passive: true});
  addEventListener('resize', stepAside);
  stepAside();
})();
"""

CHECK = r"""
const assert = require('node:assert/strict');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
function playwright() {
  try {
    return require('playwright');
  } catch (error) {
    if (error.code !== 'MODULE_NOT_FOUND') throw error;
    // The offline worktree can be outside the home directory's Node module search path.
    return require(require.resolve('playwright-core', {paths: [process.cwd(), os.homedir()]}));
  }
}
const {webkit, devices} = playwright();
const [site, mode, sealPath] = process.argv.slice(1);
const {sealedProxy} = require(sealPath);
const embed = fs.readFileSync(0, 'utf8');
const origin = 'https://checkengineseo.com';
const pages = ['/', '/pricing/', '/download/'];
const viewports = [{width: 390, height: 664}, {width: 1280, height: 800}];

function serve(context, baseline) {
  return context.route('**/*', route => {
    const url = new URL(route.request().url());
    if (url.origin + url.pathname === 'https://kerr-lead-agent.kerrco.workers.dev/embed.js')
      return route.fulfill({body: embed, contentType: 'application/javascript'});
    if (url.origin !== origin || (baseline && url.pathname === '/js/chat-clear.js')) return route.abort();
    const file = path.join(site, decodeURIComponent(url.pathname), url.pathname.endsWith('/') ? 'index.html' : '');
    return fs.existsSync(file) && fs.statSync(file).isFile() ? route.fulfill({path: file}) : route.abort();
  });
}

async function sweep(page, phone) {
  return page.evaluate(async phone => {
    await document.fonts.ready;
    const host = document.getElementById('kc-agent-host');
    const button = host.shadowRoot.querySelector('button');
    const scroller = document.scrollingElement;
    const firstBuy = document.querySelector('.buy-block .buy-btn');
    const range = document.createRange();
    const target = 'td,th,a[href],button,input,select,textarea,summary,[role="link"],[role="button"],'
      + '[data-checkout-price],[data-offer-copy],[data-checkout-time],.checkout-price';
    const label = element => element.textContent.trim().replace(/\s+/g, ' ').slice(0, 70);
    const inClosedDetails = element => {
      const details = element.closest('details:not([open])');
      return details && !details.querySelector(':scope > summary')?.contains(element);
    };
    const collides = (rect, pill) => rect.width > 0 && rect.height > 0 && rect.left < pill.right
      && rect.right > pill.left && rect.top < pill.bottom && rect.bottom > pill.top;
    function obstruction(pill) {
      for (const element of document.querySelectorAll(target)) {
        if ([...element.getClientRects()].some(box => collides(box, pill)) &&
            getComputedStyle(element).visibility === 'visible' && !inClosedDetails(element))
          return `${element.localName} ${JSON.stringify(label(element))}`;
      }
      const text = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT);
      for (let node; (node = text.nextNode());) {
        const parent = node.parentElement;
        if (!parent || !node.data.trim() || parent.matches('script,style,noscript,template')) continue;
        range.selectNodeContents(node);
        if ([...range.getClientRects()].some(box => collides(box, pill)) &&
            getComputedStyle(parent).visibility === 'visible' && !inClosedDetails(parent))
          return `text ${JSON.stringify(node.data.trim().replace(/\s+/g, ' ').slice(0, 70))}`;
      }
    }

    const issues = [];
    let shown = 0, samples = 0, freeY;
    const start = phone && {
      width: document.documentElement.scrollWidth,
      buyBottom: document.querySelector('.checkout-cta .buy-btn').getBoundingClientRect().bottom,
      priceTop: document.querySelector('.checkout-price strong').getBoundingClientRect().top,
      titleBottom: document.querySelector('h1').getBoundingClientRect().bottom,
    };
    const pill = button.getBoundingClientRect();
    const geometry = {width: pill.width, height: pill.height,
      right: document.documentElement.clientWidth - pill.right, bottom: innerHeight - pill.bottom};
    for (let step = 0; ; step += 40) {
      const end = scroller.scrollHeight - scroller.clientHeight;
      scrollTo(0, Math.min(step, end));
      await new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
      const rect = button.getBoundingClientRect();
      samples++;
      if (rect.width > 0 && getComputedStyle(button).visibility === 'visible') {
        shown++;
        const hit = obstruction(rect);
        if (hit) issues.push({y: scrollY, hit});
        else freeY = scrollY;
        if (phone && firstBuy.getBoundingClientRect().bottom > rect.top)
          issues.push({y: scrollY, early: 'chat shows before Buy has cleared it'});
      }
      if (step >= scroller.scrollHeight - scroller.clientHeight) break;
    }
    return {start, geometry, samples, shown, issues, freeY};
  }, phone);
}

async function checkLateText(page, freeY) {
  return page.evaluate(async y => {
    const settle = () => new Promise(resolve => requestAnimationFrame(() => requestAnimationFrame(resolve)));
    const button = document.getElementById('kc-agent-host').shadowRoot.querySelector('button');
    const visible = () => getComputedStyle(button).visibility === 'visible';
    scrollTo(0, y);
    await settle();
    const initiallyVisible = visible();
    const {left, top} = button.getBoundingClientRect();
    const text = document.createElement('span');
    text.style.cssText = `position:fixed;left:${left + 4}px;top:${top + 4}px;font:16px sans-serif`;
    text.textContent = 'Late';
    document.body.append(text);
    await settle();
    const hidForText = !visible();
    text.remove();
    await settle();
    return initiallyVisible && hidForText && visible();
  }, freeY);
}

async function checkFooterChat(page, where) {
  const ask = page.locator('footer').getByRole('button', {name: 'Ask a question', exact: true});
  assert.equal(await ask.count(), 1, `${where}: missing the footer chat button`);
  const launcher = page.locator('#kc-agent-host [part~="button"]');
  const panel = page.locator('#kc-agent-host [role="dialog"]');
  assert.equal(await panel.isVisible(), false, `${where}: chat must start closed`);
  // Put text under the floating launcher so the footer is the only way in.
  await launcher.evaluate(button => {
    const {left, top} = button.getBoundingClientRect();
    const text = document.createElement('span');
    text.style.cssText = `position:fixed;left:${left + 4}px;top:${top + 4}px;font:16px sans-serif`;
    text.textContent = 'Late';
    document.body.append(text);
  });
  await launcher.waitFor({state: 'hidden'});
  await ask.click();
  await panel.waitFor({state: 'visible'});
  console.log(`${where}: footer button opened the chat panel while the launcher was hidden`);
}

async function check(browser, baseline) {
  const label = baseline ? 'BASELINE' : 'FIXED';
  const problems = [];
  let overlaps = 0;
  for (const viewport of viewports) {
    const phone = viewport.width === 390;
    const context = await browser.newContext({...(phone ? devices['iPhone 13'] : {}), viewport,
      serviceWorkers: 'block', reducedMotion: 'reduce'});
    try {
      await serve(context, baseline);
      const page = await context.newPage();
      for (const route of pages) {
        const where = `${label} ${route} ${viewport.width}x${viewport.height}`;
        const response = await page.goto(origin + route);
        assert.equal(response.status(), 200, where);
        await page.waitForSelector('#kc-agent-host', {state: 'attached'});
        const {start, geometry, samples, shown, issues, freeY} = await sweep(page, phone);
        assert.ok(geometry.height >= 44 && geometry.width >= 44 && Math.abs(geometry.right - 16) < 1
          && Math.abs(geometry.bottom - 16) < 1, `${where}: wrong stub geometry ${JSON.stringify(geometry)}`);
        assert.ok(phone ? geometry.width === 44 && geometry.height === 44 : geometry.width > 44, where);
        const hits = issues.filter(issue => issue.hit);
        overlaps += hits.length;
        console.log(`${where}: ${shown}/${samples} positions show chat; ${hits.length} overlaps`);
        const samplesByKind = new Map();
        for (const issue of issues) {
          const kind = issue.hit?.split(' ')[0] || 'early';
          if (!samplesByKind.has(kind)) samplesByKind.set(kind, issue);
        }
        for (const issue of samplesByKind.values()) console.log(`  y=${issue.y}: ${issue.hit || issue.early}`);
        if (baseline && route === '/') assert.ok(hits.length, `${where}: expected to reproduce an overlap`);
        if (!baseline) {
          if (issues.length || !shown) problems.push(where);
          if (phone && (start.width > viewport.width || (route === '/pricing/' &&
              (start.buyBottom > viewport.height || start.priceTop < start.titleBottom))))
            problems.push(`${where}: invalid first screen ${JSON.stringify(start)}`);
          if (route === '/' && freeY !== undefined && !await checkLateText(page, freeY))
            problems.push(`${where}: chat must hide for late text and return when it clears`);
          if (phone) await checkFooterChat(page, where);
        }
      }
      if (phone && !baseline) {
        await page.route('https://kerr-lead-agent.kerrco.workers.dev/embed.js', route => route.abort());
        const response = await page.goto(origin + '/');
        assert.equal(response.status(), 200);
        const ask = page.locator('footer button[data-chat-open]');
        assert.equal(await ask.count(), 1, 'the local script must add the footer button');
        assert.equal(await ask.isVisible(), false, 'the footer button must hide when chat fails to load');
        await page.unroute('https://kerr-lead-agent.kerrco.workers.dev/embed.js');
        await page.setViewportSize({width: 320, height: viewport.height});
        for (const route of [...pages, '/ai-crawlers/gptbot/', '/ai-crawlers/google-notebooklm/',
            '/ai-crawlers/cloudflarebrowserrenderingcrawler/']) {
          const response = await page.goto(origin + route);
          assert.equal(response.status(), 200, route);
          const width = await page.evaluate(async () => {
            await document.fonts.ready;
            return document.documentElement.scrollWidth;
          });
          console.log(`${route}: ${width}px wide on the 320px phone`);
          if (width > 320) problems.push(`${route}: ${width}px wide on the 320px phone`);
        }
      }
    } finally {
      await context.close();
    }
  }
  return {overlaps, problems};
}

async function main() {
  const browser = await webkit.launch({proxy: sealedProxy('webkit')});
  try {
    const before = await check(browser, true);
    assert.ok(before.overlaps, 'The baseline must reproduce an overlap');
    console.log(`BASELINE FAIL reproduced: ${before.overlaps} overlaps`);
    if (mode === 'baseline') {
      process.exitCode = 1;
      return;
    }
    const after = await check(browser, false);
    assert.deepEqual(after.problems, []);
    console.log('CHAT CLEAR ok');
  } finally {
    await browser.close();
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
"""


def build_site(target: Path) -> Path:
    """Build a disposable site tree. Runner scope excludes the generated HTML."""
    scratch_copy(target)
    env = environment(target)
    if "DOCKET_OFFER_NOW" in os.environ:
        env["DOCKET_OFFER_NOW"] = os.environ["DOCKET_OFFER_NOW"]
    run = subprocess.run([sys.executable, "-B", "scripts/build.py"], cwd=target, env=env,
                         stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=120)
    if run.returncode:
        print(run.stdout, file=sys.stderr)
        run.check_returncode()
    print("Built offline with scripts/build.py", flush=True)
    return target / "site"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--site", type=Path, help="use an existing built site directory")
    parser.add_argument("--baseline", action="store_true", help="check the original built pages only")
    args = parser.parse_args()
    if os.environ.get("KERR_CODEX_SANDBOX") == "1":
        print("CHAT CLEAR requires WebKit outside the browser-free Codex sandbox", file=sys.stderr)
        return 2
    with TemporaryDirectory(prefix="docket-chat-") as temp:
        site = args.site or (ROOT / "site" if args.baseline else build_site(Path(temp)))
        return subprocess.run(["node", "-e", CHECK, str(site.resolve()),
                               "baseline" if args.baseline else "full", str(ROOT / "scripts/sealed.cjs")],
                              input=EMBED, text=True, cwd=ROOT, timeout=240).returncode


if __name__ == "__main__":
    sys.exit(main())
