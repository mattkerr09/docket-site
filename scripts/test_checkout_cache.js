// Execute the actual inline and deferred bytes, with a clock and a small DOM.
// No browser, network, layout engine or real analytics. Check geometry separately.
"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const {execFileSync} = require("node:child_process");
const {createHash} = require("node:crypto");
const base = "7314eb262d", legacy = "5eb48e9140";
const read = file => fs.readFileSync("site/" + file, "utf8");
const past = (rev, file) => execFileSync("git", ["show", rev + ":site/" + file], {encoding:"utf8"});
const oldKit = past(legacy, "sale-bar.js"), generic = past(base, "sale-bar.js");
const oldAdapter = past(base, "checkout-offers.js");
const {edges, expected} = JSON.parse(fs.readFileSync(0, "utf8"));
assert.equal(edges.length,3);

function page(html, key, ms, streaming = false) {
  const tag = html.match(/<script src="\/(sale-bar|checkout-offers)\.js(?:\?v=[a-f0-9]{16})?" [^>]*>/)[0];
  const guard = html.match(/id="offer-change"[^>]*><\/div>\s*<script>([\s\S]*?)<\/script>/)?.[1];
  const listeners = {}, timers = new Map(), banners = [], deliveries = [], navs = [];
  function element(textContent = "") {
    return {textContent, style:{}, dataset:{}, addEventListener(){}, setAttribute(){}, appendChild(){}};
  }
  const prices = Array.from(html.matchAll(/<(?:strong|span) data-checkout-price="(\w+)"([^>]*)>([^<]+)</g),
    ([,app,attrs,text]) => ({
      ...element(text), app,
      getAttribute: name => name === "data-list-cents" ? attrs.match(/data-list-cents="(\d+)"/)?.[1] : app,
      closest: () => ["crisp","outlier"].includes(app)
    }));
  const copies = Array.from(html.matchAll(/<span data-offer-copy="(\w+)">([^<]+)<\/span>/g),
    ([,kind,text]) => ({...element(text),dataset:{offerCopy:kind},getAttribute:()=>null}));
  const price = prices.find(el => el.app === (key === "download" ? "checkengine" : key));
  if (!price) {
    assert.equal(key, "checkengine");
    assert(!guard && html.includes("$39 once"), "only pre-marker pages have no price node");
  }
  const action = key === "download" ? html.match(/<a [^>]*href="(\/dl\/\?[^"]+)"[^>]*>/) : Array.from(html.matchAll(/<a [^>]*href="([^"]+)"[^>]*data-ev="Buy"[^>]*>/g))
    .find(([,url]) => url.startsWith(key === "checkengine" ? "/buy/?" :
      "https://kerr-affiliate-hub.kerrco.workers.dev/buy/" + key + "?"));
  const href = action[1], note = element(), confirm = element(), clock = element();
  const link = {
    getAttribute: name => name === "href" ? link.href : null,
    setAttribute(name, value) { if (name === "href") link.href = value; },
    dataset:{ev:key === "download" ? "Download" : "Buy", evPrice:action[0].match(/data-ev-price="([^"]+)"/)?.[1]},
    pathname:new URL(href,"https://example.test").pathname, href,
    closest: () => link, contains: el => el === link,
    querySelector: s => s === "[data-confirm]" ? (key === "checkengine" ? confirm : null) : price
  };
  const metadata = Array.from(html.matchAll(/<meta [^>]+content="([^"]*)"/g), m => ({content:m[1]}));
  metadata.push({tagName:"TITLE",textContent:html.match(/<title>(.*?)<\/title>/)[1]});
  const schema = Array.from(html.matchAll(/<script type="application\/ld\+json">([\s\S]*?)<\/script>/g), m => element(m[1]));
  const addEventListener = (name, fn) => (listeners[name] ||= []).push(fn);
  // Old pages have prices in ordinary text nodes, including headings,
  // comparison cells and FAQ answers. Keep each node independently readable.
  const prose = html.split("<body")[1].split("</body>")[0]
    .replace(/<(script|style)\b[^>]*>[\s\S]*?<\/\1>/gi,"")
    .replace(/<(strong|span) data-(?:checkout-price|offer-copy)[^>]*>[^<]*<\/\1>/g,"")
    .split(/<[^>]*>/).map(text => ({...element(text),parentElement:{closest:()=>null}}));
  let parsed = !streaming;
  const doc = {
    createTreeWalker() {
      const it = prose.values();
      return {nextNode: () => it.next().value};
    },
    addEventListener, readyState:streaming ? "loading" : "complete", currentScript:{getAttribute: () => "checkengine"},
    body:{insertBefore(bar){banners.push(bar);}}, createElement: () => element(),
    getElementById: () => note, elementFromPoint: () => link,
    querySelector: s => parsed && s.includes("data-checkout-price") ? prices.find(p => p.app === "checkengine") : null,
    querySelectorAll: s => ({
      "[data-checkout-price], [data-offer-copy]": parsed ? prices.concat(copies) : [], "[data-checkout-time]":parsed ? [clock] : [],
      "[data-confirm], #offer-change":[confirm,note], "title, meta[content]":metadata,
      'script[type="application/ld+json"]':schema, "a[data-ev-price]":key === "checkengine" ? [link] : []
    }[s] || [])
  };
  const win = {document:doc, PointerEvent:true, addEventListener, Date:class extends Date {static now(){return ms;}},
    clearTimeout:id=>timers.delete(id), setTimeout(fn, delay){timers.set(fn,ms+delay); return fn;},
    setInterval(){}, clearInterval(){}};
  let onChange;
  win.MutationObserver = class {
    constructor(fn) { onChange = fn; }
    observe() {}
    disconnect() { onChange = null; }
  };
  win.window = win;
  const run = code => vm.runInNewContext(code, win);
  if (guard) run(guard);
  else assert(tag.includes("sale-bar.js") && !html.includes("offer-change"));
  function fire(type, extra={}) {
    let stopped = false;
    const e = {type, target:link, detail:1, preventDefault(){this.defaultPrevented=true;},
      stopImmediatePropagation(){stopped=true;}, ...extra};
    for (const fn of listeners[type] || []) { fn(e); if (stopped) break; }
    if (type.endsWith("click")) {
      if (!stopped) deliveries.push(link.href);
      if (!e.defaultPrevented) navs.push(link.href);
    }
  }
  return {win, prose, price, prices, copies, link, note, confirm, clock, metadata, schema, banners, fire,
    parseRows() {
      parsed = true;
      assert.equal(typeof onChange, "function");
      onChange();
    },
    decorate() { link.href += "&ls=late"; onChange(); },
    load(bytes) {
      const hash = tag.match(/integrity="sha384-([^"]+)"/);
      if (hash && hash[1] !== createHash("sha384").update(bytes).digest("base64")) return false;
      run(bytes);
      return true;
    },
    advance(to, wake) {
      ms = to;
      if (wake === "timer") {
        assert(timers.size && Math.min(...timers.values()) <= ms);
        for (const [fn, due] of Array.from(timers)) if (due <= ms) fn();
      } else if (wake) fire(wake);
    },
    delivered(n) {
      assert.equal(link.href, href);
      for (const hits of [navs, deliveries]) assert.deepEqual(hits, Array(n).fill(href));
    }
  };
}

function historical() {
  const dec = edges[0] + 1000, jan = edges[1];
  const old = past(legacy,"index.html"), recent = past(base,"index.html");
  const gap = page(old,"checkengine",dec);
  gap.load(oldKit);
  assert.match(gap.price.textContent,/December 31/);
  const mixed = page(old,"checkengine",jan);
  mixed.load(generic);
  assert.equal(mixed.banners.length,1);
  assert.match(mixed.price.textContent,/December 31/);
  assert.equal(mixed.win.refreshCheckout,undefined);
  for (const html of [old,recent]) {
    const p = page(html,"checkengine",dec-1);
    p.fire("pointerdown");
    p.advance(dec);
    p.fire("click");
    p.delivered(1);
    assert.match(p.price.textContent,/19\.50/);
  }
  console.log("Reproduced old kit gap, second banner and missing refresh, both unguarded stale presses");
}
historical();

assert.equal(expected.length,4);
const adapter = read("checkout-offers.js"), bridge = read("sale-bar.js");
const kit = require("../site/sale-bar.js");
assert.deepEqual([kit.SALES[0].ends, kit.SALES[1].starts, kit.SALES[1].ends], edges);
for (const {ends} of kit.SALES) {
  const p = page(read("index.html"), "checkengine", ends - 60000);
  assert.equal(p.clock.textContent, "1 minute left. Ends at midnight Eastern.");
  p.advance(ends - 59999, "visibilitychange");
  assert.equal(p.clock.textContent, "Less than 1 minute left. Ends at midnight Eastern.");
  p.advance(ends, "timer");
  assert.equal(p.clock.textContent, "");
  assert.equal(p.clock.hidden, true);
}
function check(p, q) {
  assert.equal(p.banners.length,0);
  for (const el of p.copies) {
    assert.equal(el.textContent,q.text.replace(/\.$/,"")+(el.dataset.offerCopy === "sentence" ? "." : ""));
  }
  for (const el of p.prices) {
    const label = q.labels[el.app];
    assert.equal(el.textContent, ["crisp","outlier"].includes(el.app) ? label.replace(/\.$/,"") : label);
    if (el.app === "bundle") assert.equal(Number(el.dataset.listCents),q.standard);
  }
  if (p.link.dataset.evPrice) assert.equal(Math.round(Number(p.link.dataset.evPrice)*100),q.cents);
  assert.equal(p.clock.hidden,!q.code);
  assert.equal(p.clock.textContent.includes("Ends at midnight Eastern."),!!q.code);
  function inspect(o) {
    if (typeof o === "string") {
      if (/\d+% off, \$|\$\d+ once/.test(o)) assert(o.includes(q.text.replace(/\.$/,"")), o);
    } else if (o && typeof o === "object") {
      if (o["@type"] === "Offer") {
        const free = o.name === "Free";
        assert.equal(Math.round(Number(o.price)*100), free ? 0 : q.cents);
        assert.equal(o.priceValidUntil || null, free ? null : q.valid);
      }
      Object.values(o).forEach(inspect);
    }
  }
  for (const el of p.schema) inspect(JSON.parse(el.textContent));
  for (const el of p.metadata) inspect(el.content || el.textContent);
}

for (const edge of edges) {
  for (const file of ["index.html","pricing/index.html","download/index.html","for/agencies/index.html"]) {
    const p = page(read(file),"download",edge-1);
    p.fire("pointerdown"); p.fire("pointercancel"); p.fire("click"); p.delivered(0);
    p.fire("pointerdown"); p.decorate(); p.advance(edge,"timer"); p.load(adapter);
    p.fire("pointerup"); p.fire("click"); p.delivered(1);
  }
}
// Reproduce the two real pre-marker revisions, including all prose.
for (const rev of ["de145b89da","d5e13f72a5"]) {
  for (const file of ["pricing/index.html","index.html","for/agencies/index.html"]) {
    const html = execFileSync("git", ["show", rev + ":" + file], {encoding:"utf8"});
    const p = page(html,"checkengine",Date.parse("2026-12-20T04:36:01Z"));
    const original = p.prose.map(el => el.textContent);
    assert(original.some(s => s.includes("$39 once")), file);
    assert(p.load(bridge));
    for (const [i,q] of expected.entries()) {
      if (i) p.advance(edges[i-1],"pageshow");
      assert.deepEqual(p.prose.map(el=>el.textContent),
        original.map(s=>s.replaceAll("$39 once", q.text.replace(/\.$/,""))), rev + ":" + file);
      check(p,q);
    }
  }
}

// A partial response must work even while DOMContentLoaded and the
// deferred script are still outstanding.
for (const [i,edge] of edges.entries()) {
  const p = page(read("pricing/index.html"),"bundle",edge-1,true);
  p.parseRows();
  check(p,expected[i]);
  p.fire("pointerdown",{pointerId:1});
  p.advance(edge);
  p.fire("click",{pointerId:1});
  p.delivered(0);
  check(p,expected[i+1]);
  assert(p.note.textContent.includes(p.price.textContent));
}

// The clock may be corrected while a press is pending. Once the price
// has changed, returning to the first amount still requires a fresh press.
{
  const p = page(read("index.html"),"checkengine",edges[0]-1);
  p.fire("pointerdown");
  p.advance(edges[0],"timer");
  p.advance(edges[0]-1,"pageshow");
  p.fire("click");
  p.delivered(0);
  assert(p.note.textContent.includes(p.price.textContent));
  p.fire("pointerdown"); p.fire("click"); p.delivered(1);
}
// A keyboard activation may arrive without a reliable click count.
{
  const p = page(read("pricing/index.html"),"checkengine",edges[0]-1);
  p.fire("keydown",{key:"Enter"}); p.advance(edges[0],"timer"); p.fire("click");
  p.delivered(0);
  assert(p.note.textContent.includes(p.price.textContent));
  p.fire("keyup",{key:"Enter"}); p.fire("keydown",{key:"Enter"}); p.fire("click");
  p.delivered(1);
}
let runs = 0;
for (const [file, key] of [["index.html","checkengine"], ["pricing/index.html","bundle"],
    ["download/index.html","bundle"], ["thank-you/index.html","crisp"],
    ["thank-you/index.html","outlier"], ["for/agencies/index.html","checkengine"]]) {
  const fresh = read(file), old = past(legacy,file), previous = past(base,file);
  for (const [i, edge] of edges.entries()) {
    const before = expected[i], after = expected[i+1];
    for (const held of ["pointer","Enter"]) {
      const p = page(fresh,key,edge-1);
      const down = () => held === "pointer" ? p.fire("pointerdown",{pointerId:1}) : p.fire("keydown",{key:"Enter"});
      const click = () => p.fire("click",held === "pointer" ? {pointerId:1} : {detail:0});
      down();
      p.advance(edge,"timer");
      if (held === "pointer") {
        p.fire("pointerdown",{pointerId:2,target:{closest:()=>null}});
        p.fire("pointerup",{pointerId:1});
      }
      click();
      p.delivered(0);
      assert(p.note.textContent.includes(p.price.textContent));
      if (held === "Enter") {
        p.fire("keydown",{key:"Enter",repeat:true});
        click();
        p.delivered(0);
        assert(p.note.textContent.includes(p.price.textContent));
        p.fire("keydown",{key:"Enter",repeat:true});
        p.fire("click"); // synthetic click with a nonzero detail
        p.delivered(0);
        assert(p.note.textContent.includes(p.price.textContent));
        p.fire("keyup",{key:"Enter"});
      }
      down(); click(); p.delivered(1);
      if (key === "checkengine") assert.equal(p.link.hash, "quote=" + after.cents);
    }
    for (const [at,q] of [[edge-1001,before],[edge-1000,before],[edge-1,before],[edge,after],[edge+1,after],
                          [edge+999,after],[edge+1000,after],[edge+1001,after]]) {
      for (const app of ["checkengine","crisp","outlier"]) {
        const st = kit.state(at,app);
        assert.equal(st?.code || null,q.code);
        if (st) assert.equal(st.price,"$"+(q.lines[app]/100).toFixed(2));
      }
      for (const [html,bytes] of [[old,bridge],[previous,adapter],[fresh,adapter]]) {
        const p = page(html,key,at);
        assert(p.load(bytes));
        check(p,q);
        assert.equal(typeof p.win.refreshCheckout,"function");
      }
    }
    for (const [html,script] of [[old,bridge],[previous,adapter]]) {
      const p = page(html,key,edge-1);
      p.fire("pointerdown"); p.advance(edge); p.load(script); p.fire("click");
      check(p,after);
      if (p.note.textContent) {
        p.delivered(0);
        assert(p.note.textContent.includes(p.price.textContent));
        p.fire("pointerdown"); p.fire("click");
      } else {
        // This cached document can already show the amount after the edge.
        const original = page(html,key,edge-1);
        assert.equal(original.price.textContent,p.price.textContent);
      }
      p.delivered(1);
    }
    for (const mode of ["normal","blocked","delayed","cached","missing","legacy","previous"]) {
      const oldPage = mode === "legacy" || mode === "previous";
      const p = page(mode === "legacy" ? old : mode === "previous" ? previous : fresh,key,edge-1);
      if (mode === "normal" || oldPage) assert(p.load(mode === "legacy" ? bridge : adapter));
      if (mode === "cached") assert.equal(p.load(oldAdapter),false);
      if (mode === "missing") delete p.win.refreshCheckout;
      check(p,before);
      p.fire("pointerdown"); p.fire("pointercancel"); p.fire("click");
      p.delivered(0);
      p.fire("pointerdown");
      p.advance(edge, mode === "missing" || mode === "blocked" ? null : mode === "cached" ? "visibilitychange" : "timer");
      p.fire("click");
      p.delivered(0);
      check(p,after);
      assert(p.note.textContent.includes(p.price.textContent));
      if (key === "checkengine") assert(p.confirm.textContent.includes(p.price.textContent));
      if (mode === "delayed") assert(p.load(adapter));
      p.fire("pointerdown"); p.fire("click");
      p.delivered(1);
      assert.equal(p.note.textContent,"");
      assert.equal(p.confirm.textContent,"");
      p.advance(edge-1,"pageshow");
      check(p,before);
      runs++;
    }
    for (const options of [{detail:0}, {ctrlKey:true,detail:0}, {metaKey:true,detail:0}, {button:1}]) {
      const p = page(fresh,key,edge-1);
      const click = options.button ? "auxclick" : "click";
      const start = () => options.button ? p.fire("pointerdown",options) : p.fire("keydown",{key:"Enter"});
      p.fire("pointerdown"); p.fire("pointercancel");
      start(); p.fire(click,options); p.delivered(1); // unchanged quote
      start();
      p.advance(edge,"visibilitychange");
      p.fire(click,options);
      p.delivered(1);
      assert(p.note.textContent.includes(p.price.textContent));
      start(); p.fire(click,options); p.delivered(2);
      runs++;
    }
  }
}
assert.equal(runs,198);

// Space can scroll a focused anchor without creating a click. A subsequent
// Enter must use the price currently on screen, even after the timer ran.
for (const edge of edges) {
  const p = page(read("index.html"),"checkengine",edge-1);
  p.fire("keydown",{key:" "}); p.fire("keyup",{key:" "});
  p.advance(edge,"timer");
  p.fire("keydown",{key:"Enter"}); p.fire("click",{detail:0});
  p.delivered(1);
}
console.log("PASS",runs,"simulated activation sequences, all three edges");
