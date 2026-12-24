// SPDX-License-Identifier: MIT
// Replacement for the inline script of Material for MkDocs (partials/javascripts/base.html, MIT licence), as a file
// for the CSP script-src 'self'; same functions
(function () {
  var s = document.currentScript;
  window.__md_scope = new URL(s.dataset.scope || ".", location);
  window.__md_hash = function (e) { return [...e].reduce(function (a, c) { return (a << 5) - a + c.charCodeAt(0); }, 0); };
  window.__md_get = function (e, st, t) {
    st = st || localStorage; t = t || window.__md_scope;
    return JSON.parse(st.getItem(t.pathname + "." + e));
  };
  window.__md_set = function (e, v, st, t) {
    st = st || localStorage; t = t || window.__md_scope;
    try { st.setItem(t.pathname + "." + e, JSON.stringify(v)); } catch (x) { /* storage full or blocked */ }
  };
})();
