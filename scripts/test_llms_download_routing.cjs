'use strict';
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');

const read = route => fs.readFileSync(path.join(__dirname, '../site', route, 'index.html'), 'utf8');
const tool = read('tools/llms-txt-generator');
const dl = read('dl');
const forward = dl.match(/<script id="dl-forward">([\s\S]*?)<\/script>/)[1];
const targets = dl.match(/id="dl-targets">([^<]+)</)[1];
const tagger = [...tool.matchAll(/<script>([\s\S]*?)<\/script>/g)].find(m => m[1].includes("K='dk_ls'"));
const links = [...tool.matchAll(/href="(\/dl\/\?src=[^"]+)"/g)].map(m => m[1].replaceAll('&amp;', '&'));
assert.equal(links.length, 3);
const origin = 'https://checkengineseo.com';
for (const platform of ['MacIntel', 'Win32']) for (const hub of [true, false]) for (const href of links) {
  const callbacks = {};
  const a = {href, tagName: 'A', getAttribute(key) {return this[key];}, setAttribute(k,v) {this[k]=v;}};
  if (tagger) vm.runInNewContext(tagger[1], {URLSearchParams, location: {search: '?utm_source=google'},
    sessionStorage: {setItem() {}}, document: {querySelectorAll: () => [a],
      addEventListener: (type, fn) => callbacks[type] = fn}});
  const original = new URL(href, origin).searchParams;
  const src = original.get('src'), to = original.get('to');
  assert.ok(to.endsWith(src.endsWith('-intel') ? '-x86_64.dmg' : src.endsWith('-win') ? '-x64-setup.exe' : '-arm64.dmg'));
  callbacks.click?.({target:a, isTrusted:false});
  assert.ok(!a.href.includes('ct='));
  for (let press = 0; press < 2; press++) {
    callbacks.click?.({target:a, isTrusted:true});
    // A later hub listener reserializes the URL if confirmation is missing.
    const u = new URL(a.href, origin);
    if (hub && !u.searchParams.has('ct')) {
      u.searchParams.set('ct','1');
      a.href = u.href;
    }
    const nodes = {'dl-targets': {textContent: targets}};
    vm.runInNewContext(forward, {URL, URLSearchParams, location: new URL(a.href, origin), navigator:{platform},
      document: {getElementById: id => nodes[id] ||= {}}});
    assert.equal(new URL(nodes['dl-file'].src).searchParams.get('to'), to, src);
    assert.equal(nodes['dl-go'].href, nodes['dl-file'].src);
    assert.equal(a.href, '/dl/?src=' + src + '&ls=google&ct=1&to=' + to);
  }
}
console.log('All three tool links forwarded correctly with and without the hub on Mac and Windows');
