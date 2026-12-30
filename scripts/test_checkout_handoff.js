// /buy/ goes straight to checkout, whatever amount an older page displayed.
"use strict";
const assert = require("node:assert/strict");
const vm = require("node:vm");
const raw = require("node:fs").readFileSync("site/buy/index.html","utf8");
const script = raw.match(/<script id="buy-forward">([\s\S]*?)<\/script>/)[1];
// Pages cached before this change still add #quote= with the price they showed.
for (const suffix of ["", "&sb=27"]) for (const hash of ["","#quote=1950","#quote=1999","#quote=3900","#quote=2847","#quote=","#quote=abc","#main"]) {
  const link = {}, sent = [];
  const win = {
    URLSearchParams, location:{search:"?src=pricing-page&ct=1"+suffix,hash,replace:u=>sent.push(u)},
    document:{getElementById:id=>{assert.equal(id,"buy-go"); return link;}},
    refreshCheckout(){ throw new Error("the handoff must not wait for a price"); }
  };
  win.window = win;
  vm.runInNewContext(script,win);
  assert.match(link.href,/\/buy\/docket\?src=pricing-page&ct=1$/);
  assert.deepEqual(sent,[link.href],hash);
  assert.equal(new URL(link.href).searchParams.has("q"),false);
}
assert.doesNotMatch(raw,/price changed|Confirm /i);
assert.match(raw,/<a [^>]*id="buy-go"[^>]*>Continue to checkout/);
console.log("PASS /buy/ goes straight through");
