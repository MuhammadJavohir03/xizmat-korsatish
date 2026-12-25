// Yandex Metrika: inline skriptsiz (CSP). Hisoblagich raqami admin -> Sayt sozlamalari.
// <script src=".../metrika.js" data-counter="98765432" defer></script>
// Ariza qabul qilinganda [data-ym-goal] element paydo bo'ladi -> reachGoal (bir marta).
(function () {
  "use strict";
  var script = document.currentScript;
  var id = script && Number(script.dataset.counter);
  if (!id) return;

  window.ym =
    window.ym ||
    function () {
      (window.ym.a = window.ym.a || []).push(arguments);
    };
  window.ym.l = Date.now();

  var tag = document.createElement("script");
  tag.async = true;
  tag.src = "https://mc.yandex.ru/metrika/tag.js";
  document.head.appendChild(tag);

  window.ym(id, "init", {
    clickmap: true,
    trackLinks: true,
    accurateTrackBounce: true,
    webvisor: true,
  });

  function goals() {
    document.querySelectorAll("[data-ym-goal]:not([data-ym-sent])").forEach(function (el) {
      el.setAttribute("data-ym-sent", "");
      window.ym(id, "reachGoal", el.getAttribute("data-ym-goal"));
    });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", goals);
  else goals();
  document.addEventListener("htmx:afterSettle", goals);
})();
