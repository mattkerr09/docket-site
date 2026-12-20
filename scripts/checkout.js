// Keep the existing checkout rows in place. The build supplies the same
// labels and structured prices it used for static HTML, including full price.
function mountCheckoutOffers(win, offers) {
  "use strict";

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
    var remaining = info.sale.ends + 1000 - now;
    var days = Math.floor(remaining / 86400000);
    var left = days ? plural(days, "day") + " left" : leftText(remaining);
    return (remaining >= 60000 ? left : "Less than 1 minute left") + ". " + info.deadline;
  }

  var doc = win.document;
  var nodes = doc.querySelectorAll("[data-checkout-price], [data-offer-copy]");
  var clocks = doc.querySelectorAll("[data-checkout-time]");
  var previous = doc.querySelector("[data-offer-copy], [data-checkout-price='checkengine']");
  var compact = previous && previous.textContent.replace(/\.$/, "");
  var timer;

  function write(el, text) {
    if (el.textContent !== text) { el.textContent = text; }
  }
  function refresh(now, info) {
    var next = info.text.replace(/\.$/, "");
    nodes.forEach(function (el) {
      var key = el.getAttribute("data-checkout-price");
      if (key) {
        var text = info.labels[key];
        write(el, el.closest("[data-sister-offer]") ? text.replace(/\.$/, "") : text);
      } else {
        write(el, next + (el.dataset.offerCopy === "sentence" ? "." : ""));
      }
    });
    doc.querySelectorAll("[data-offer-once]").forEach(function (el) {
      if (el.hidden !== !info.sale) { el.hidden = !info.sale; }
    });
    clocks.forEach(function (clock) {
      write(clock, countdown(now, info));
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
    var now = Date.now();
    var active = offers.find(function (item) {
      return item.sale && now >= item.sale.starts && now < item.sale.ends + 1000;
    });
    refresh(now, active || offers[0]);
    var next = offers.find(function (item) { return item.sale && item.sale.starts > now; });
    var boundary = active ? active.sale.ends + 1000 : next && next.sale.starts;
    win.clearTimeout(timer);
    if (boundary) { timer = win.setTimeout(tick, Math.min(30000, boundary - now)); }
  }
  win.addEventListener("pageshow", tick);
  doc.addEventListener("visibilitychange", tick);
  win.refreshCheckout = tick;
  tick();
}
