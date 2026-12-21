// Install before deferred scripts, including analytics and checkout decoration.
(function () {
  if (window.checkoutGuard) { return; }
  window.checkoutGuard = true;
  var presses = new Map(), keyboard, repeating;
  var pointer = !!window.PointerEvent;
  function identity(event) {
    if (event.changedTouches) { return event.changedTouches[0].identifier; }
    return event.pointerId == null ? 0 : event.pointerId;
  }
  function action(target) {
    return target.closest && target.closest('a#buy-go, a[data-ev="Buy"], a[data-ev="Download"], a[href^="/buy/"], a[href^="/dl/"]');
  }
  function label(link) {
    var row = link.closest(".checkout-cta, [data-sister-offer]") || link;
    return row.querySelector("[data-checkout-price]") ||
      document.querySelector('[data-checkout-price="checkengine"], [data-offer-copy]') || window.checkoutQuote;
  }
  function download(link) {
    return link.dataset.ev === "Download" || link.pathname === "/dl/";
  }
  function stop(event) {
    event.preventDefault();
    event.stopImmediatePropagation();
  }
  function finish(press) {
    if (press && press.watch) { press.watch.disconnect(); }
  }
  function cancel(event) {
    var press = presses.get(identity(event));
    if (press) {
      finish(press);
      press.cancelled = true;
    }
  }
  function start(event) {
    var link = action(event.target);
    if (!link) { return; }
    var price = download(link) ? null : label(link);
    var press = {link: link, text: price && price.textContent, key: event.key,
      revision: window.checkoutRevision};
    if (event.key) { keyboard = press; return; }
    repeating = false;
    var id = identity(event);
    // A cancelled scroll often has no subsequent click. Release its link
    // before the next gesture, without discarding any other pending press.
    presses.forEach(function (prior, key) {
      if (prior.cancelled) { presses.delete(key); }
    });
    finish(presses.get(id));
    presses.set(id, press);
    if (link.pathname === "/dl/") {
      var href = link.getAttribute("href");
      press.watch = new MutationObserver(function () {
        if (link.getAttribute("href") !== href) { link.setAttribute("href", href); }
      });
      press.watch.observe(link, {attributes: true, attributeFilter: ["href"]});
    }
  }
  function move(event) {
    var press = presses.get(identity(event));
    if (!press || press.cancelled) { return; }
    var point = event.changedTouches ? event.changedTouches[0] : event;
    if (!press.link.contains(document.elementFromPoint(point.clientX, point.clientY))) { cancel(event); }
  }
  window.addEventListener(pointer ? "pointerdown" : "touchstart", start, true);
  window.addEventListener(pointer ? "pointermove" : "touchmove", move, true);
  window.addEventListener(pointer ? "pointerup" : "touchend", move, true);
  window.addEventListener("pointercancel", cancel, true);
  window.addEventListener("touchcancel", cancel, true);
  window.addEventListener("keydown", function (event) {
    if (event.key !== "Enter" && event.key !== " ") { return; }
    var link = action(event.target);
    if (!link) { return; }
    repeating = event.repeat && !download(link);
    if (repeating) { stop(event); return; }
    if (!event.repeat) { start(event); }
  }, true);
  window.addEventListener("keyup", function (event) {
    if (keyboard && keyboard.key === event.key) { keyboard = null; }
    if (event.key === "Enter" || event.key === " ") { repeating = false; }
  }, true);
  function activate(event) {
    var link = action(event.target);
    var buy = link && !download(link);
    var middle = event.type === "auxclick";
    if (middle && (event.button !== 1 || !buy)) { return; }
    if (!link) { return; }
    // Keyboard clicks have no pointer. Older browsers also omit the ID
    // from mouse and touch clicks. Never guess between two pending quotes.
    if (buy && repeating) { stop(event); return; }
    var id = identity(event);
    var press = presses.get(id);
    if (!middle && keyboard && (!press || press.cancelled || event.detail === 0)) {
      press = keyboard;
      keyboard = null;
    } else {
      if (!press && event.pointerId == null && presses.size) {
        if (presses.size > 1) { stop(event); return; }
        id = presses.keys().next().value;
        press = presses.get(id);
      }
      finish(press);
      presses.delete(id);
    }
    if (press && (press.cancelled || press.link !== link)) { stop(event); return; }
    if (!buy) { return; }
    var price = label(link);
    if (!price) { return; }
    var before = press ? press.text : price.textContent;
    var refresh = window.refreshCheckout || window.checkoutClock;
    if (refresh) { refresh(); }
    var note = document.getElementById("offer-change");
    var confirmation = link.querySelector("[data-confirm]");
    if (before === price.textContent && (!press || press.revision === window.checkoutRevision)) {
      if (link.pathname === "/buy/" && window.checkoutCents) {
        link.hash = "quote=" + window.checkoutCents;
      }
      if (confirmation) { confirmation.textContent = ""; }
      if (note) { note.textContent = ""; }
      return;
    }
    stop(event);
    if (!note) {
      note = document.createElement("div");
      note.id = "offer-change";
      note.setAttribute("role", "status");
      note.style.cssText = "position:fixed;bottom:1rem;left:1rem;right:1rem;background:white;color:black;z-index:99;pointer-events:none";
      document.body.appendChild(note);
    }
    if (confirmation) { confirmation.textContent = "Buy: " + price.textContent; }
    note.textContent =
      "The price changed. " + price.textContent + " Tap Buy again to confirm.";
  }
  window.addEventListener("click", activate, true);
  window.addEventListener("auxclick", activate, true);

  var nav = document.querySelector("body > nav");
  if (!nav) { return; }
  document.addEventListener("focusin", function (event) {
    if (!action(event.target)) { return; }
    var menu = nav.querySelector("details[open]");
    if (menu) { menu.open = false; }
  });
})();
