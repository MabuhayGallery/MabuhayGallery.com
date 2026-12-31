/* Counts visits, and which rings people try to buy or hold. No cookies, nothing that names a visitor.
   ACCOUNT is the shop's GoatCounter name (goatcounter.com). Empty means nothing is counted.
   To leave your own phone out: open mabuhaygallery.com/#not-me once. #count-me undoes it. */
(function () {
  var ACCOUNT = "mabuhaygallery";
  try {
    if (location.hash === "#not-me") localStorage.setItem("not-me", "1");
    if (location.hash === "#count-me") localStorage.removeItem("not-me");
    if (localStorage.getItem("not-me")) return;
  } catch (e) {}
  if (!ACCOUNT || navigator.webdriver || !/(^|\.)mabuhaygallery\.com$/.test(location.hostname)) return;

  // The business card opens /?from=card. The counter only reads "ref", so pass it on as business-card.
  // ?from=card-test is for our own checks and shows as business-card-test.
  var card = /[?&]from=(card(?:-test)?)(?:&|$)/.exec(location.search);
  var query = card ? "?ref=business-" + card[1] : location.search;

  function send(path, title, event) {
    var q = "?p=" + encodeURIComponent(path) + "&t=" + encodeURIComponent(title) +
      "&r=" + encodeURIComponent(event ? "" : document.referrer) + "&s=" + screen.width +
      "&q=" + encodeURIComponent(event ? "" : query) + (event ? "&e=true" : "") +
      "&rnd=" + Math.random().toString(36).slice(2, 7);
    var url = "https://" + ACCOUNT + ".goatcounter.com/count" + q;
    if (!navigator.sendBeacon || !navigator.sendBeacon(url)) new Image().src = url;
  }

  send(document.title.indexOf("Page not found") === 0 ? "not-found" : location.pathname, document.title, false);

  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest("a, #copy");
    if (!a) return;
    var href = a.getAttribute("href") || "";
    var kind = /square\.link/.test(href) ? "buy" : /^sms:/.test(href) || a.id === "copy" ? "text" : /^tel:/.test(href) ? "call" : "";
    if (!kind) return;
    var box = a.closest(".ring, figure[id]");
    var piece = box ? box.id.replace("ring-", "") : (location.pathname.split("/")[2] || location.pathname.split("/")[1] || "home");
    send(kind + "-" + piece, kind + ": " + piece, true);
  }, true);
})();
