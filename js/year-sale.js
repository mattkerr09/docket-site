/* The New Year sale bar at the top of the home page. The page itself holds no price for it:
   while the sale runs this script writes the line; a page opened before its start or after its end has no bar at all.
   It runs right after its empty box, before the first paint, so nothing below it moves. */
(function () {
  var bar = document.getElementById("year-sale");
  if (!bar) return;
  // December 25 to January 31, midnight Eastern: the same two moments as in checkout.js.
  var sale = { starts: Date.UTC(2026, 11, 25, 5, 0, 0), ends: Date.UTC(2027, 1, 1, 5, 0, 0) }, timer;
  function add(parent, tag, text) {
    var el = document.createElement(tag);
    el.textContent = text;
    parent.appendChild(el);
    parent.appendChild(document.createTextNode(" "));
    return el;
  }
  function show() {
    var now = Date.now();
    clearTimeout(timer);
    var on = now >= sale.starts && now < sale.ends;
    if (!on) {
      // A page that was open at midnight keeps the bar's height, so Buy does not move under a finger.
      if (bar.firstChild) {
        bar.style.height = bar.offsetHeight + "px";
        bar.style.visibility = "hidden";
        bar.replaceChildren();
      } else if (!bar.style.height) bar.hidden = true;
      return;
    }
    bar.style.height = "";
    bar.style.visibility = "";
    var days = Math.floor((sale.ends - now) / 86400000);
    var left = days > 1 ? days + " days left" : days === 1 ? "1 day left" : "Last day";
    if (!bar.firstChild) {
      var link = document.createElement("a");
      link.href = "/pricing/";
      add(link, "b", "New Year sale:");
      add(link, "span", "Only $19.99 until January 31. Then $39.");
      add(link, "i", left);
      bar.appendChild(link);
    }
    var note = bar.querySelector("i");
    if (note.textContent !== left) note.textContent = left;
    bar.hidden = false;
    timer = setTimeout(show, Math.min(sale.ends - now, 3600000));
  }
  show();
  addEventListener("pageshow", show);
})();
