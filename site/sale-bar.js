(function (root, factory) {
  var api = factory();
  if (typeof module === "object" && module.exports) { module.exports = api; }
  else if (root && root.document) { api.mount(root); }
})(typeof window !== "undefined" ? window : this, function () {
  "use strict";

  var SALES = [
    { name: "Holiday sale", code: "HOLIDAY", bp: 5000,
      starts: Date.UTC(2026, 11, 6, 8, 16, 44), ends: Date.UTC(2027, 0, 1, 4, 59, 59),
      endsText: "December 31 at midnight Eastern", endsShort: "December 31" },
    { name: "New Year sale", code: "NEWYEAR", bp: 3300,
      starts: Date.UTC(2027, 0, 1, 5, 0, 0), ends: Date.UTC(2027, 1, 1, 4, 59, 59),
      endsText: "January 31 at midnight Eastern", endsShort: "January 31" }
  ];

  var APPS = {
    crisp:          ["Crisp Pro", 2900],
    outlier:        ["Outlier", 3900],
    checkengine:    ["Check Engine SEO", 3900],
    gridhound:      ["Grid Hound Pro", 2900],
    stitchograph:   ["Stitchograph Pro", 2900],
    bedsidereader:  ["Bedside Reader Pro", 2900],
    cardlifeboat:   ["Card Lifeboat", 2900],
    grammarnest:    ["Grammarnest Pro", 2900],
    mindtheminutes: ["Mind the Minutes", 3900],
    adplaybook:     ["AdPlaybook Pro", 3900]
  };

  var OPENS = {
    bedsidereader: [Date.UTC(2026, 11, 10, 0, 0, 0), "December 10"]
  };

  var NOT_ON_SALE = { stitchograph: true, grammarnest: true, adplaybook: true, mindtheminutes: true };

  function money(cents) { return "$" + (cents / 100).toFixed(2); }
  function priceWith(cents, bp) { return cents - Math.round(cents * bp / 10000); }

  // The table names the last whole second of each sale.
  function endExclusive(sale) { return sale.ends + 1000; }

  function current(now) {
    for (var i = 0; i < SALES.length; i++) {
      if (now >= SALES[i].starts && now < endExclusive(SALES[i])) { return SALES[i]; }
    }
    return null;
  }

  function plural(n, word) { return n + " " + word + (n === 1 ? "" : "s"); }

  function leftText(ms) {
    var mins = Math.max(0, Math.floor(ms / 60000));
    var d = Math.floor(mins / 1440), h = Math.floor((mins % 1440) / 60), m = mins % 60;
    if (d >= 1) { return plural(d, "day") + " " + plural(h, "hour") + " left"; }
    if (h >= 1) { return plural(h, "hour") + " " + plural(m, "minute") + " left"; }
    return plural(Math.max(m, 1), "minute") + " left";
  }

  function state(now, app) {
    var s = current(now), a = APPS[app];
    if (!s || !a || NOT_ON_SALE[app]) { return null; }
    var price = money(priceWith(a[1], s.bp));
    var pct = Math.round(s.bp / 100) + "%";
    var o = OPENS[app], soon = !!(o && now < o[0]);
    return {
      name: s.name, code: s.code, app: a[0], pct: pct, price: price, ends: s.ends,
      endsText: s.endsText, endsShort: s.endsShort, soon: soon,
      lead: s.name + ": " + pct + " off " + a[0] + ", " + price + " until " + s.endsText + ", with code",
      tail: (soon ? "when it comes out " + o[1] : "applied for you when you press Buy") + ".",
      left: leftText(endExclusive(s) - now)
    };
  }

  function offerText(st) { return st ? st.pct + " off, " + st.price + " until " + st.endsShort : ""; }

  function offer(now, app) { return offerText(state(now, app)); }

  function css(el, styles) { for (var k in styles) { el.style[k] = styles[k]; } return el; }

  // The static renderer and each browser tick use exactly the same values.
  function checkout(now, key, list) {
    var sale = current(now);
    if (key === "bundle") {
      // The hub tries the code on each cart line before the flat bundle code.
      var total = sale && ["crisp", "checkengine", "outlier"].reduce(function (sum, app) {
        return sum + priceWith(APPS[app][1], sale.bp);
      }, 0);
      return sale && total < list ? "for " + money(total) + " once until " + sale.endsShort
        : "for " + money(list).replace(/\.00$/, "") + " once";
    }
    return offer(now, key) || money(APPS[key][1]).replace(/\.00$/, "") + " once.";
  }

  function deadline(st) {
    return st ? "Ends " + st.endsText.slice(st.endsShort.length + 1) + "." : "";
  }

  function countdown(now) {
    var sale = current(now);
    if (!sale) { return ""; }
    var remaining = endExclusive(sale) - now;
    var days = Math.floor(remaining / 86400000);
    var left = days ? plural(days, "day") + " left" : leftText(remaining);
    return (remaining >= 60000 ? left : "Less than 1 minute left") + ". " + deadline(sale);
  }

  function details(now) {
    var st = state(now, "checkengine");
    var list = APPS.checkengine[1], sale = current(now);
    var price = st ? st.price : money(list).replace(/\.00$/, "");
    return {
      text: checkout(now, "checkengine"), price: price, sale: st, deadline: deadline(st),
      cents: st ? priceWith(list, sale.bp) : list,
      valid: st && new Date(st.ends).toLocaleDateString("sv-SE", {timeZone: "America/New_York"})
    };
  }

  function mountCheckoutOffers(win) {
    var doc = win.document;
    var nodes = doc.querySelectorAll("[data-checkout-price], [data-offer-copy]");
    var clocks = doc.querySelectorAll("[data-checkout-time]");
    var previous = doc.querySelector("[data-offer-copy], [data-checkout-price='checkengine']");
    var compact = previous && previous.textContent.replace(/\.$/, "");
    var timer;

    function write(el, text) {
      if (el.textContent !== text) { el.textContent = text; }
    }
    function refresh(now) {
      var info = details(now);
      var next = info.text.replace(/\.$/, "");
      nodes.forEach(function (el) {
        var key = el.getAttribute("data-checkout-price");
        if (key) {
          var text = checkout(now, key, Number(el.getAttribute("data-list-cents")));
          write(el, el.closest("[data-sister-offer]") ? text.replace(/\.$/, "") : text);
        } else {
          write(el, next + (el.dataset.offerCopy === "sentence" ? "." : ""));
        }
      });
      doc.querySelectorAll("[data-offer-once]").forEach(function (el) {
        if (el.hidden !== !info.sale) { el.hidden = !info.sale; }
      });
      clocks.forEach(function (clock) {
        write(clock, countdown(now));
        if (clock.hidden !== !info.sale) { clock.hidden = !info.sale; }
      });
      if (!compact || compact === next) { return; }

      doc.querySelectorAll("[data-confirm], #offer-change").forEach(function (el) { write(el, ""); });
      // Cached pages need the same change in the FAQ, social cards and paid Offer.
      function replace(text) { return text.split(compact).join(next); }
      doc.querySelectorAll("title, meta[content]").forEach(function (el) {
        if (el.tagName === "TITLE") { write(el, replace(el.textContent)); }
        else if (el.content.includes(compact)) { el.content = replace(el.content); }
      });
      doc.querySelectorAll('script[type="application/ld+json"]').forEach(function (el) {
        var data = replace(el.textContent);
        var parsed = JSON.parse(data, function (key, value) {
          if (value && value["@type"] === "Offer" && value.name === "Pro") {
            value.price = (info.cents / 100).toFixed(2);
            if (info.valid) { value.priceValidUntil = info.valid; }
            else { delete value.priceValidUntil; }
          }
          return value;
        });
        write(el, JSON.stringify(parsed).replace(/<\//g, "<\\/"));
      });
      doc.querySelectorAll('a[data-ev-price]').forEach(function (link) {
        link.dataset.evPrice = String(info.cents / 100);
      });
      compact = next;
    }

    function tick() {
      var now = Date.now(), sale = current(now);
      refresh(now);
      var next = SALES.find(function (s) { return s.starts > now; });
      var boundary = sale ? endExclusive(sale) : next && next.starts;
      win.clearTimeout(timer);
      if (boundary) { timer = win.setTimeout(tick, Math.min(30000, boundary - now)); }
    }
    win.addEventListener("pageshow", tick);
    doc.addEventListener("visibilitychange", tick);
    win.refreshCheckout = tick;
    tick();
  }

  function mount(win) {
    var doc = win.document;
    var tag = doc.currentScript || doc.querySelector('script[src*="sale-bar"][data-app]');
    var app = tag && tag.getAttribute("data-app");
    if (app === "checkengine") { mountCheckoutOffers(win); return; }
    var bar = null, timer = null, shownSoon;

    function hiddenKey(code) { return "kc-sale-hidden-" + code; }

    function ownBars(show) {
      var own = doc.querySelectorAll("[data-sale-bar]");
      for (var i = 0; i < own.length; i++) { css(own[i], { display: show ? "" : "none" }); }
    }

    function render() {
      var now = Date.now();
      var st = state(now, app);
      var text = offerText(st);
      var offers = doc.querySelectorAll("[data-sale-offer]");
      for (var i = 0; i < offers.length; i++) {
        offers[i].textContent = text ? ", " + text : "";
        offers[i].hidden = !text;
      }
      if (bar) { bar.parentNode && bar.parentNode.removeChild(bar); bar = null; }
      ownBars(!st);
      if (!st) {
        // The clock can tick in the gap between promotions. Wake for the next one.
        var pending = !NOT_ON_SALE[app] && SALES.some(function (sale) { return sale.starts > now; });
        if (!pending && timer !== null) { win.clearInterval(timer); timer = null; }
        return;
      }
      try { if (win.sessionStorage.getItem(hiddenKey(st.code))) { return; } } catch (e) {}

      bar = css(doc.createElement("div"), {
        background: "#111827", color: "#ffffff", font: "15px/1.45 system-ui, -apple-system, Segoe UI, sans-serif",
        padding: "9px 44px 9px 14px", textAlign: "center", position: "relative", zIndex: "50"
      });
      bar.className = "kc-sale";
      shownSoon = st.soon;
      bar.setAttribute("role", "region");
      bar.setAttribute("aria-label", st.name);

      var lead = doc.createElement("span");
      lead.textContent = st.lead + " ";
      var code = css(doc.createElement("strong"), {
        fontFamily: "ui-monospace, SFMono-Regular, Menlo, monospace", letterSpacing: "0.06em",
        border: "1px dashed #fbbf24", borderRadius: "4px", padding: "1px 6px", color: "#fbbf24"
      });
      code.textContent = st.code;
      var copy = css(doc.createElement("button"), {
        marginLeft: "6px", font: "inherit", fontSize: "13px", padding: "1px 9px", borderRadius: "4px",
        border: "1px solid #fbbf24", background: "transparent", color: "#fbbf24", cursor: "pointer"
      });
      copy.type = "button";
      copy.textContent = "Copy";
      copy.setAttribute("aria-label", "Copy code " + st.code);
      copy.addEventListener("click", function () {
        var done = function () { copy.textContent = "Copied"; };
        try { win.navigator.clipboard.writeText(st.code).then(done, done); } catch (e) { done(); }
      });
      var tail = doc.createElement("span");
      tail.textContent = " " + st.tail + " ";
      var left = css(doc.createElement("span"), { fontWeight: "600", whiteSpace: "nowrap" });
      left.className = "kc-sale-left";
      left.textContent = st.left;
      var close = css(doc.createElement("button"), {
        position: "absolute", right: "8px", top: "50%", transform: "translateY(-50%)", font: "inherit",
        fontSize: "18px", lineHeight: "1", padding: "4px 8px", border: "0", background: "transparent",
        color: "#ffffff", cursor: "pointer"
      });
      close.type = "button";
      close.textContent = "\u00d7";
      close.setAttribute("aria-label", "Hide the sale bar");
      close.addEventListener("click", function () {
        try { win.sessionStorage.setItem(hiddenKey(st.code), "1"); } catch (e) {}
        if (bar && bar.parentNode) { bar.parentNode.removeChild(bar); }
        bar = null;
      });

      bar.appendChild(lead); bar.appendChild(code); bar.appendChild(copy);
      bar.appendChild(tail); bar.appendChild(left); bar.appendChild(close);
      doc.body.insertBefore(bar, doc.body.firstChild);
    }

    function tick() {
      var st = state(Date.now(), app);
      var shown = bar && bar.getAttribute("aria-label");
      if (!st || !bar || shown !== st.name || shownSoon !== st.soon) { render(); return; }
      var left = bar.querySelector(".kc-sale-left");
      if (left) { left.textContent = st.left; }
    }

    if (!app || !APPS[app]) { return; }
    function start() {
      timer = win.setInterval(tick, 30000);
      render();
    }
    if (doc.readyState === "loading") { doc.addEventListener("DOMContentLoaded", start); } else { start(); }
  }

  return { SALES: SALES, APPS: APPS, OPENS: OPENS, NOT_ON_SALE: NOT_ON_SALE, state: state, leftText: leftText, priceWith: priceWith, money: money, mount: mount,
    offer: offer, offerText: offerText, checkout: checkout, details: details, countdown: countdown };
});
