'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
const site = path.join(__dirname, '../site');
const read = file => fs.readFileSync(path.join(site, file), 'utf8');
const forward = read('buy/index.html').match(/<script id="buy-forward">([\s\S]*?)<\/script>/)[1];
const senders = new Set();
const placements = [];
let pages = 0;
for (const file of fs.readdirSync(site, {recursive: true}).filter(f => f.endsWith('.html'))) {
  const body = read(file);
  const hrefs = [...body.matchAll(/<a\b[^>]* href="(\/buy\/\?src=[^"]+)"/g)];
  if (!hrefs.length) continue;
  const scripts = [...body.matchAll(/<script id="buy-attribution">([\s\S]*?)<\/script>/g)];
  assert.equal(scripts.length, 1, file);
  senders.add(scripts[0][1]);
  pages++;
  placements.push(...hrefs.map(m => m[1].replaceAll('&amp;', '&')));
}
assert.equal(senders.size, 1);
assert.ok(pages >= 442 && placements.length >= 592);
const sender = new vm.Script([...senders][0]);
const base = 'https://checkengineseo.com';
function load(hrefs, search, stored) {
  const links = hrefs.map(href => ({
    href,
    get search() { return new URL(this.href, base).search; },
    getAttribute(key) { return this[key]; },
    setAttribute(key, value) { this[key] = value; },
    closest(selector) { assert.equal(selector, 'a[href^="/buy/?src="]'); return this; }
  }));
  const listeners = [];
  sender.runInNewContext({URLSearchParams, location: {search},
    sessionStorage: {getItem() { if (stored === false) throw Error('blocked'); return stored; }},
    document: {
      querySelectorAll(selector) {assert.equal(selector, 'a[href^="/buy/?src="]'); return links;},
      addEventListener(type, fn) { if (type === 'click') listeners.push(fn); }
    }});
  return {links, press(target, isTrusted) { for (const fn of listeners) fn({target, isTrusted}); }};
}
for (const ct of ['1', '0', '1&ct=0', '0&ct=1']) {
  const {links, press} = load(placements, '?utm_source=google&ct=' + ct);
  links.forEach((a, i) => {
    const before = placements[i] + '&metadata_landing_source=google';
    assert.equal(a.href, before);
    press(a, false);
    assert.equal(a.href, before);
    press(a, true);
    assert.equal(a.href, before + '&ct=1');
    press(a, true);
    assert.equal(a.href, before + '&ct=1');
  });
}
// A previously decorated link must also finish with one confirmation.
const stale = load(['/buy/?src=home-hero'], '');
stale.links[0].href += '&ct=0&ct=1&ct=0';
stale.press(stale.links[0], true);
assert.equal(stale.links[0].href, '/buy/?src=home-hero&ct=1');

let controls = 0;
for (const [query, stored, source] of [
  ['utm_source=Google&utm_content=ad-a', null, 'google'], ['via=bing', null, 'bing'],
  ['ref=chatgpt.com', false, 'chatgpt'], ['utm_source=claude.ai', null, 'claude'],
  ['utm_source=unknown', 'reddit', 'reddit'], ['', false, null],
  ['ref=partner&utm_source=google', null, null], ['ref=github&via=bing', null, 'github'],
  ['utm_source=google&metadata_ref=other', false, 'google'], ['utm_source=bad', false, null],
  ['via=producthunt', 'google', 'producthunt']
]) {
  for (const affiliate of [null, {ref: 'partner', ad: 'ad-a'}, {via: 'partner', landing_source: 'bing'}]) {
    for (const marker of ['', '&ct=0', '&ct=1', '&ct=1&ct=0']) {
      const {links: [link], press} = load(['/buy/?src=pricing-page'], '?' + query + marker, stored);
      const first = new URL(link.href, base);
      assert.equal(first.searchParams.get('metadata_landing_source'), source);
      assert.equal(first.searchParams.has('ct'), false);
      press(link, true);
      const calls = [], retry = {};
      vm.runInNewContext(forward, {URLSearchParams, Date: {now: () => 1},
        location: {search: new URL(link.href, base).search, replace: url => calls.push(url)},
        localStorage: {getItem: () => affiliate && JSON.stringify({exp: 2, v: affiliate})},
        sessionStorage: {getItem: () => stored || null}, document: {getElementById: () => retry}});
      assert.deepEqual(calls, [retry.href]);
      const next = new URL(retry.href);
      assert.equal(next.origin + next.pathname, 'https://kerr-affiliate-hub.kerrco.workers.dev/buy/docket');
      const expected = {src: 'pricing-page', ct: '1'};
      if (source) expected.metadata_landing_source = source;
      for (const [k,v] of Object.entries(affiliate || {})) expected['metadata_' + k] = v;
      assert.deepEqual([...next.searchParams].sort(), Object.entries(expected).sort());
      controls++;
    }
  }
}
console.log(pages, 'identical senders,', placements.length, 'placements,', controls, 'forwarding controls');
