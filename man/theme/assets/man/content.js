// SPDX-License-Identifier: MIT
// Replacement for the inline script of Material for MkDocs (partials/javascripts/content.html, MIT licence)
(function () {
  var target = document.getElementById(location.hash.slice(1));
  if (target && target.name) target.checked = target.name.startsWith("__tabbed_");
})();
