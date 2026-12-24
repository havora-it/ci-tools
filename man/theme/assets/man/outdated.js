// SPDX-License-Identifier: MIT
// Replacement for the inline script of Material for MkDocs (partials/javascripts/outdated.html, MIT licence)
(function () {
  var el = document.querySelector("[data-md-component=outdated]");
  var base = new URL(document.currentScript.dataset.base, location);
  if (window.__md_get("__outdated", sessionStorage, base) === true && el) el.hidden = false;
})();
