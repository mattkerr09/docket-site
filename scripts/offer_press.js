// Install before deferred scripts, including analytics and checkout decoration.
// A Buy press is never stopped. Checkout charges the current price, so the
// click only brings the amounts on this page up to date on its way through.
// A download press keeps the link that it started on.
(function () {
  if (window.checkoutGuard) { return; }
  window.checkoutGuard = true;
  var presses = new Map(), keyboard;
  var pointer = !!window.PointerEvent;
  function identity(event) {
    if (event.changedTouches) { return event.changedTouches[0].identifier; }
    return event.pointerId == null ? 0 : event.pointerId;
  }
  function buy(target) {
    return target.closest && target.closest('a#buy-go, a[data-ev="Buy"], a[href^="/buy/"]');
  }
  function download(target) {
    return target.closest && target.closest('a[data-ev="Download"], a[href^="/dl/"]');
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
    var link = download(event.target);
    if (!link) { return; }
    var press = {link: link, key: event.key};
    if (event.key) { keyboard = press; return; }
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
    if ((event.key === "Enter" || event.key === " ") && !event.repeat) { start(event); }
  }, true);
  window.addEventListener("keyup", function (event) {
    if (keyboard && keyboard.key === event.key) { keyboard = null; }
  }, true);
  function activate(event) {
    if (buy(event.target)) {
      var refresh = window.refreshCheckout || window.checkoutClock;
      // After every click handler has run: the link must say the sale the visitor saw,
      // not the one this refresh writes a moment later.
      if (refresh) { setTimeout(refresh, 0); }
      return;
    }
    var link = download(event.target);
    if (!link || event.type === "auxclick") { return; }
    // Keyboard clicks have no pointer. Older browsers also omit the ID
    // from mouse and touch clicks. Never guess between two pending presses.
    var id = identity(event);
    var press = presses.get(id);
    if (keyboard && (!press || press.cancelled || event.detail === 0)) {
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
    if (press && (press.cancelled || press.link !== link)) { stop(event); }
  }
  window.addEventListener("click", activate, true);
  window.addEventListener("auxclick", activate, true);

  var nav = document.querySelector("body > nav");
  if (!nav) { return; }
  document.addEventListener("focusin", function (event) {
    if (!buy(event.target) && !download(event.target)) { return; }
    var menu = nav.querySelector("details[open]");
    if (menu) { menu.open = false; }
  });
})();
