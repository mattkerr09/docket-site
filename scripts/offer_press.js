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
  window.addEventListener("click", function (event) {
    var link = action(event.target);
    var press = pressed;
    var stopped = cancelled || (press && press.link !== link);
    cancel();
    cancelled = false;
    if (!link) { return; }
    if (event.detail && stopped) {
      event.preventDefault();
      event.stopImmediatePropagation();
      return;
    }
    if (download(link)) { return; }
    var price = label(link);
    if (!price) { return; }
    var before = event.detail && press ? press.text : price.textContent;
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
  }, true);

  function measureStack() {
    document.documentElement.style.scrollPaddingTop = (nav.offsetHeight + 8) + "px";
  }
  var nav = document.querySelector("body > nav");
  if (!nav) { return; }
  measureStack();
  if (window.ResizeObserver) { new ResizeObserver(measureStack).observe(nav); }
  else { window.addEventListener("resize", measureStack); }
  document.addEventListener("focusin", function (event) {
    if (!action(event.target)) { return; }
    var menu = nav.querySelector("details[open]");
    if (menu) { menu.open = false; }
  });
})();
