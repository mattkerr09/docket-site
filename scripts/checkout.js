// One formatter for the static generator and the browser. Keep inactive
// amounts in integer cents so they never appear as alternative price copy.
function formatOffer(row) {
  var sale = row.sale;
  function money(cents) { return "$" + (cents / 100).toFixed(2); }
  function whole(cents) { return money(cents).replace(/\.00$/, ""); }
  function label(cents) {
    if (!sale) { return whole(cents) + " once."; }
    var pct = Math.round(sale.bp / 100) + "%";
    return pct + " off, only " + money(cents) + " until " + sale.endsShort;
  }
  var labels = {
    checkengine: label(row.cents), crisp: label(row.crisp), outlier: label(row.outlier),
    // Where the bundle keeps its own code, its line is a price without a percentage.
    bundle: sale && row.total < row.standard
      ? (row.bundleBp === sale.bp ? label(row.total)
                                  : "only " + money(row.total) + " until " + sale.endsShort + ". Then " + whole(row.standard))
      : "for " + whole(row.standard) + " once"
  };
  return {
    sale: sale, then: row.then || "", sisterThen: row.sisterThen, labels: labels,
    bundleCents: row.standard, text: labels.checkengine, cents: row.cents,
    price: sale ? money(row.cents) : whole(row.cents), valid: row.valid,
    deadline: sale ? "Ends " + sale.endsText.slice(sale.endsShort.length + 1) + "." : ""
  };
}

// Keep the existing checkout rows in place. The build supplies the same
// labels and structured prices it used for static HTML, including full price.
function mountCheckoutOffers(win, offers) {
  "use strict";

  // Inline and deferred copies share one clock and one set of listeners.
  if (win.checkoutClock) {
    win.refreshCheckout = win.checkoutClock;
    win.checkoutClock();
    return;
  }

  function plural(n, word) { return n + " " + word + (n === 1 ? "" : "s"); }

  function leftText(ms) {
    var mins = Math.max(0, Math.floor(ms / 60000));
    var d = Math.floor(mins / 1440), h = Math.floor((mins % 1440) / 60), m = mins % 60;
    if (d >= 1) { return plural(d, "day") + " " + plural(h, "hour") + " left"; }
    if (h >= 1) { return plural(h, "hour") + " " + plural(m, "minute") + " left"; }
    return plural(Math.max(m, 1), "minute") + " left";
  }

  function countdown(now, info) {
    if (!info.sale) { return ""; }
    var remaining = info.sale.ends - now;
    var days = Math.floor(remaining / 86400000);
    var left = days ? plural(days, "day") + " left" : leftText(remaining);
    return (remaining >= 60000 ? left : "Less than 1 minute left") + ". " + info.deadline;
  }

  var doc = win.document;
  // December 11 and 14 markup has plain text prices in paragraphs, cells,
  // headings and FAQs. Update those text nodes without replacing links or
  // event handlers. A sister price, competitor plan or code sample is separate.
  var prose = [];
  var labels = offers.map(function (item) { return item.text.replace(/\.$/, ""); });
  var initial = doc.querySelector("[data-offer-copy], [data-checkout-price='checkengine']");
  if (initial) {
    var old = initial.textContent.replace(/\.$/, "");
    if (old && labels.indexOf(old) === -1) { labels.push(old); }
  }
  if (doc.readyState !== "loading" && doc.createTreeWalker) {
    var walk = doc.createTreeWalker(doc.body, 4); // SHOW_TEXT
    for (var node = walk.nextNode(); node; node = walk.nextNode()) {
      if (node.parentElement.closest("script, style, noscript, code, pre, [data-checkout-price], [data-offer-copy], [data-sister-offer]")) { continue; }
      if (labels.some(function (label) { return node.textContent.includes(label); })) { prose.push(node); }
    }
  }
  var compact;
  var timer;

  function write(el, text) {
    if (el.textContent !== text) { el.textContent = text; }
  }
  function refresh(now, info) {
    var next = info.text.replace(/\.$/, "");
    // The inline guard starts before the first price arrives. Re-query as
    // the parser adds rows, including a split text node in a partial response.
    var nodes = doc.querySelectorAll("[data-checkout-price], [data-offer-copy]");
    var clocks = doc.querySelectorAll("[data-checkout-time]");
    nodes.forEach(function (el) {
      var key = el.getAttribute("data-checkout-price");
      if (key) {
        var text = info.labels[key];
        if (key === "bundle") { el.dataset.listCents = String(info.bundleCents); }
        write(el, el.closest("[data-sister-offer]") ? text.replace(/\.$/, "") : text);
      } else {
        write(el, next + (el.dataset.offerCopy === "sentence" ? "." : ""));
      }
    });
    // One next-price marker follows each Check Engine sale line.
    doc.querySelectorAll("[data-sale-then]").forEach(function (el) {
      write(el, info.then ? " " + info.then : "");
      if (el.hidden !== !info.then) { el.hidden = !info.then; }
    });
    doc.querySelectorAll("[data-sister-then]").forEach(function (el) {
      var then = info.sisterThen[el.dataset.sisterThen];
      write(el, then ? " " + then : "");
      if (el.hidden !== !then) { el.hidden = !then; }
    });
    doc.querySelectorAll("[data-offer-once]").forEach(function (el) {
      if (el.hidden !== !info.sale) { el.hidden = !info.sale; }
    });
    clocks.forEach(function (clock) {
      write(clock, countdown(now, info));
      if (clock.hidden !== !info.sale) { clock.hidden = !info.sale; }
    });
    doc.querySelectorAll('a[data-ev-price]').forEach(function (link) {
      link.dataset.evPrice = String(info.cents / 100);
    });
    if (compact === next) { return; }
    // Cached pages need the same change in the FAQ, social cards and paid Offer.
    function replace(text) {
      labels.forEach(function (label) {
        if (label !== next) { text = text.split(label).join(next); }
      });
      return text;
    }
    prose.forEach(function (node) { write(node, replace(node.textContent)); });
    doc.querySelectorAll("title, meta[content]").forEach(function (el) {
      if (el.tagName === "TITLE") { write(el, replace(el.textContent)); }
      else if (el.content !== replace(el.content)) { el.content = replace(el.content); }
    });
    doc.querySelectorAll('script[type="application/ld+json"]').forEach(function (el) {
      var data = replace(el.textContent);
      var parsed = JSON.parse(data, function (key, value) {
        if (value && value["@type"] === "Answer" && typeof value.text === "string") {
          value.text = value.text.replace(/data-sale-then(?: hidden)?>[^<]*(?=<\/span>)/g,
            info.then ? "data-sale-then> " + info.then : "data-sale-then hidden>");
        }
        if (value && value["@type"] === "Offer" && value.name === "Pro") {
          value.price = (info.cents / 100).toFixed(2);
          if (info.valid) { value.priceValidUntil = info.valid; }
          else { delete value.priceValidUntil; }
        }
        return value;
      });
      // Keep the FAQ price span paired in serialized HTML as at build time.
      write(el, JSON.stringify(parsed).replace(/<\/(?!span>)/g, "<\\/"));
    });
    compact = next;
  }

  function tick() {
    var now = Date.now();
    var active = offers.find(function (item) {
      return item.sale && now >= item.sale.starts && now < item.sale.ends;
    });
    refresh(now, active || offers[0]);
    var next = offers.find(function (item) { return item.sale && item.sale.starts > now; });
    var boundary = active ? active.sale.ends : next && next.sale.starts;
    win.clearTimeout(timer);
    if (boundary) { timer = win.setTimeout(tick, Math.min(30000, boundary - now)); }
  }
  if (doc.readyState === "loading") {
    var stream = new MutationObserver(tick);
    stream.observe(doc.body, {childList: true, subtree: true, characterData: true});
    doc.addEventListener("DOMContentLoaded", function () { stream.disconnect(); tick(); });
  }
  win.addEventListener("pageshow", tick);
  doc.addEventListener("visibilitychange", tick);
  win.checkoutClock = tick;
  win.refreshCheckout = tick;
  tick();
}
