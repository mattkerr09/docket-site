// The offer may expire between an accepted press and the /buy/ response.
"use strict";
const assert = require("node:assert/strict");
const vm = require("node:vm");
const raw = require("node:fs").readFileSync("site/buy/index.html","utf8");
const script = raw.match(/<script id="buy-forward">([\s\S]*?)<\/script>/)[1];
for (const [old, current] of [[1950,3900],[3900,2613],[2613,3900],[1950,1950]]) {
  const link = {}, lede = {}, sent = [];
  const win = {
    URLSearchParams, location:{search:"?src=pricing-page&ct=1",hash:"#quote="+old,replace:u=>sent.push(u)},
    document:{getElementById:id=>id === "buy-go" ? link : lede},
    checkoutCents:old, refreshCheckout(){win.checkoutCents = current;}
  };
  win.window = win;
  vm.runInNewContext(script,win);
  assert.match(link.href,/\/buy\/docket\?src=pricing-page&ct=1$/);
  assert.deepEqual(sent, old === current ? [link.href] : []);
  if (old !== current) assert.match(lede.textContent,/price changed/i);
}
