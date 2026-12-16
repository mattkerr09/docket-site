// Install before deferred scripts, including analytics and checkout decoration.
(function () {
  var pressed, cancelled, watch;
  function action(target) {
    return target.closest('a[data-ev="Buy"], a[data-ev="Download"], a[href^="/buy/"], a[href^="/dl/"]');
  }
  function label(link) {
    var row = link.closest(".checkout-cta, [data-sister-offer]") || link;
    return row.querySelector("[data-checkout-price]") ||
      document.querySelector('[data-checkout-price="checkengine"], [data-offer-copy]');
  }
  function download(link) {
    return link.dataset.ev === "Download" || link.pathname === "/dl/";
  }
  function cancel() {
    if (watch) { watch.disconnect(); watch = null; }
    cancelled = !!pressed || cancelled;
    pressed = null;
  }
  function start(event) {
    cancel();
    cancelled = false;
    var link = action(event.target);
    if (!link) { return; }
    var price = download(link) ? null : label(link);
    pressed = {link: link, text: price && price.textContent};
    if (!price && link.pathname === "/dl/") {
      var href = link.getAttribute("href");
      watch = new MutationObserver(function () {
        if (link.getAttribute("href") !== href) { link.setAttribute("href", href); }
      });
      watch.observe(link, {attributes: true, attributeFilter: ["href"]});
    }
  }
  function move(event) {
    if (!pressed) { return; }
    var point = event.changedTouches ? event.changedTouches[0] : event;
    if (!pressed.link.contains(document.elementFromPoint(point.clientX, point.clientY))) { cancel(); }
  }
  var pointer = !!window.PointerEvent;
  window.addEventListener(pointer ? "pointerdown" : "touchstart", start, true);
  window.addEventListener(pointer ? "pointermove" : "touchmove", move, true);
  window.addEventListener(pointer ? "pointerup" : "touchend", move, true);
  window.addEventListener("pointercancel", cancel, true);
  window.addEventListener("touchcancel", cancel, true);
  window.addEventListener("keydown", function (event) {
    if (!cancelled || (event.key !== "Enter" && event.key !== " ")) { return; }
    var link = action(event.target);
    if (link && !download(link)) { cancelled = false; }
  }, true);
  function activate(event) {
    var link = action(event.target);
    var buy = link && !download(link);
    var middle = event.type === "auxclick";
    if (middle && (event.button !== 1 || !buy)) { return; }
    var press = pressed;
    var fromPress = event.detail || middle || (buy && (event.ctrlKey || event.metaKey));
    var stopped = cancelled || (press && press.link !== link);
    cancel();
    cancelled = false;
    if (!link) { return; }
    if (fromPress && stopped) {
      event.preventDefault();
      event.stopImmediatePropagation();
      return;
    }
    if (!buy) { return; }
    var price = label(link);
    if (!price) { return; }
    var before = fromPress && press ? press.text : price.textContent;
    if (window.refreshCheckout) { window.refreshCheckout(); }
    var note = document.getElementById("offer-change");
    var confirmation = link.querySelector("[data-confirm]");
    if (before === price.textContent) {
      if (confirmation) { confirmation.textContent = ""; }
      note.textContent = "";
      return;
    }
    event.preventDefault();
    event.stopImmediatePropagation();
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
