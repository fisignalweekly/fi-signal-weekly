/* Spec 12: size the institution-page Beehiiv iframe and swap in .embed-ok.
   The iframe src (with utm_campaign=fi_page) is already in the HTML.
   Do not load loader.js or attribution.js on these pages: those read UTMs
   from the page URL or a cookie and would drop or overwrite the placement tag. */
(function () {
  var ORIGIN = "https://subscribe-forms.beehiiv.com";
  var form = document.querySelector("#subscribe .subscribe-form");
  if (!form) return;
  var iframe = form.querySelector("iframe");

  function px(v) {
    if (v == null || v === "") return 0;
    var n = parseInt(v, 10);
    return n > 0 ? n : 0;
  }

  function markOk(h) {
    if (!iframe || !h) return;
    iframe.style.height = h + "px";
    if (!iframe.title) iframe.title = "Friday digest signup";
    form.classList.add("embed-ok");
  }

  addEventListener("message", function (e) {
    if (e.origin !== ORIGIN) return;
    var d = e.data;
    if (!d || d.type !== "beehiiv:styles" || !d.payload) return;
    var h = px(d.payload.height);
    if (h) markOk(h);
  });

  if (iframe) {
    iframe.addEventListener("load", function () {
      try {
        iframe.contentWindow.postMessage(
          { type: "beehiiv:parent-loaded", payload: { handlesRedirect: true } },
          ORIGIN
        );
      } catch (err) {}
    });
  }
})();
