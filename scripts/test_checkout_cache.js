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
const {buy, edges, expected} = JSON.parse(fs.readFileSync(0, "utf8"));
assert.equal(edges.length,3);

// Model the hub's ownPrice branch for direct links from old apps as well
// as the site's new forwarder. A legacy sb must never add a checkout code.
function checkout(url, at) {
  const {pathname, searchParams} = new URL(url, "https://example.test");
  const product = buy[pathname.split("/").pop()];
  const sale = at >= edges[1] && at < edges[2];
  const shown = searchParams.get("sb");
  const code = product.ownPrice || !sale ? "" : shown === "27" ? "NEWYEAR27" : "NEWYEAR";
  return {cents: sale ? product.sale : product.after, code};
}
for (const app of ["docket", "crisp"]) {
  for (const suffix of ["", "&sb=27"]) {
    const url = "/buy/" + app + "?src=app-menu" + suffix;
    for (const delta of [-1000, -1, 0, 1]) {
      const cents = app === "docket" ? (delta < 0 ? 1999 : 3900) : (delta < 0 ? 999 : 2999);
      assert.deepEqual(checkout(url, edges[2] + delta), {cents, code:""});
    }
  }
}

function page(html, key, ms, streaming = false) {
  const tag = html.match(/<script src="\/(sale-bar|checkout-offers)\.js(?:\?v=[a-f0-9]{16})?" [^>]*>/)[0];
  // Older pages put a note element before the inline script. Current pages do not.
  const guard = html.match(/id="offer-change"[^>]*><\/div>\s*<script>([\s\S]*?)<\/script>/)?.[1] ||
    Array.from(html.matchAll(/<script>([\s\S]*?)<\/script>/g), m => m[1]).find(s => s.includes("window.checkoutGuard"));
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
  // A page may give its price in a marked sentence instead; check() reads those words too.
  if (!price && !copies.length) {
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
    closest: s => s.includes("data-ev=") && !s.includes(`data-ev="${link.dataset.ev}"`) ? null : link,
    contains: el => el === link,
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
    clearTimeout:id=>timers.delete(id), 
    // The same function may wait twice, once for the sale's end and once after a press.
    setTimeout(fn, delay){const id = () => fn(); timers.set(id,ms+delay); return id;},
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
    const waiting = new Set(timers.keys());
    const e = {type, target:link, detail:1, preventDefault(){this.defaultPrevented=true;},
      stopImmediatePropagation(){stopped=true;}, ...extra};
    for (const fn of listeners[type] || []) { fn(e); if (stopped) break; }
    if (type.endsWith("click")) {
      if (!stopped) deliveries.push(link.href);
      if (!e.defaultPrevented) navs.push(link.href);
      // Buy brings the prices up to date right after the press, in a timer without a delay.
      for (const [fn, due] of Array.from(timers)) if (!waiting.has(fn) && due === ms) { timers.delete(fn); fn(); }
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
        for (const [fn, due] of Array.from(timers)) if (due <= ms) { timers.delete(fn); fn(); }
      } else if (wake) fire(wake);
    },
    delivered(n) {
      assert.equal(link.href, href);
      for (const hits of [navs, deliveries]) assert.deepEqual(hits, Array(n).fill(href));
    }
  };
}

function historical() {
  // The dates those two old scripts carry themselves: their New Year sale began on January 1.
  const dec = edges[0] + 1000, jan = Date.UTC(2027, 0, 1, 5);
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
    assert.equal(el.textContent.toLowerCase(),q.text.toLowerCase().replace(/\.$/,"")+(el.dataset.offerCopy === "sentence" ? "." : ""));
  }
  for (const el of p.prices) {
    const label = q.labels[el.app];
    assert.equal(el.textContent, ["crisp","outlier"].includes(el.app) ? label.replace(/\.$/,"") : label);
    if (el.app === "bundle") assert.equal(Number(el.dataset.listCents),q.standard);
  }
  if (p.link.dataset.evPrice) assert.equal(Math.round(Number(p.link.dataset.evPrice)*100),q.cents);
  // A page from this build has no place to ask a second question.
  assert.equal(p.note.textContent + p.confirm.textContent,"");
  assert.equal(p.clock.hidden,!q.sale);
  assert.equal(p.clock.textContent.includes("Ends at midnight Eastern."),!!q.sale);
  function inspect(o) {
    if (typeof o === "string") {
      assert.doesNotMatch(o, /\d+% off, |Then \$39/);
      if (/only \$[\d.]+ until|\$\d+ once/i.test(o)) assert(o.toLowerCase().includes(q.text.toLowerCase().replace(/\.$/,"")), o);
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
  p.delivered(1);
  check(p,expected[i+1]);
}

// The clock may be corrected while a press is pending. The press still counts.
{
  const p = page(read("index.html"),"checkengine",edges[0]-1);
  p.fire("pointerdown");
  p.advance(edges[0],"timer");
  p.advance(edges[0]-1,"pageshow");
  p.fire("click");
  p.delivered(1);
  check(p,expected[0]);
}
// A keyboard activation may arrive without a reliable click count.
{
  const p = page(read("pricing/index.html"),"checkengine",edges[0]-1);
  p.fire("keydown",{key:"Enter"}); p.advance(edges[0],"timer"); p.fire("click");
  p.delivered(1);
  check(p,expected[1]);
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
      p.delivered(1);
      check(p,after);
      assert.equal(p.link.hash,undefined);
    }
    // The Holiday sale ends one second before the New Year sale starts, so each moment is looked up on its own.
    for (const at of [-1001,-1000,-1,0,1,999,1000,1001].map(ms => edge + ms)) {
      const q = expected[edges.filter(e => e <= at).length];
      for (const app of ["checkengine","crisp","outlier"]) {
        const st = kit.state(at,app);
        assert.equal(!!st, q.sale);
        if (st) assert.deepEqual([st.code, st.pct], ["", ""]);
        if (st) assert.equal(st.price,"$"+(q.lines[app]/100).toFixed(2));
      }
      for (const [html,bytes] of [[old,bridge],[previous,adapter],[fresh,adapter]]) {
        const p = page(html,key,at);
        assert(p.load(bytes));
        check(p,q);
        assert.equal(typeof p.win.refreshCheckout,"function");
      }
    }
    // Documents cached before this build keep their own inline copy of the
    // press code. Only their prices can be corrected, which the loop above checks.
    for (const mode of ["normal","blocked","delayed","cached","missing"]) {
      const p = page(fresh,key,edge-1);
      if (mode === "normal") assert(p.load(adapter));
      if (mode === "cached") assert.equal(p.load(oldAdapter),false);
      if (mode === "missing") delete p.win.refreshCheckout;
      check(p,before);
      p.fire("pointerdown");
      p.advance(edge, mode === "missing" || mode === "blocked" ? null : mode === "cached" ? "visibilitychange" : "timer");
      p.fire("click");
      p.delivered(1);
      check(p,after);
      if (mode === "delayed") assert(p.load(adapter));
      p.fire("pointerdown"); p.fire("click");
      p.delivered(2);
      p.advance(edge-1,"pageshow");
      check(p,before);
      runs++;
    }
    for (const options of [{detail:0}, {ctrlKey:true,detail:0}, {metaKey:true,detail:0}, {button:1}]) {
      const p = page(fresh,key,edge-1);
      const click = options.button ? "auxclick" : "click";
      const start = () => options.button ? p.fire("pointerdown",options) : p.fire("keydown",{key:"Enter"});
      p.fire("pointerdown"); p.fire("pointercancel");
      start(); p.fire(click,options); p.delivered(1); // unchanged price
      start();
      p.advance(edge,"visibilitychange");
      p.fire(click,options);
      p.delivered(2);
      check(p,after);
      runs++;
    }
  }
}
assert.equal(runs,162);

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
