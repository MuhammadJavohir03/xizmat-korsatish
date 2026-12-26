/* Admin panel: sidebar menyusi sahifa almashganda o'z joyida qoladi.
   Unfold har yangi sahifada menyuni tanlangan bandga aylantiradi; biz oldingi holatni
   (shu brauzer oynasi uchun) eslab qolamiz va Unfold'dan oldin qaytaramiz. Tanlangan band
   ko'rinib tursa, Unfold menyuni qimirlatmaydi. */
(function () {
  "use strict";
  var KEY = "adminSidebar:scroll";

  function read() {
    try { var v = sessionStorage.getItem(KEY); return v === null ? null : parseInt(v, 10) || 0; } catch (e) { return null; }
  }
  function write(value) {
    try { sessionStorage.setItem(KEY, String(Math.round(value))); } catch (e) { /* maxfiy oyna */ }
  }

  document.addEventListener("DOMContentLoaded", function () {
    var nav = document.getElementById("nav-sidebar-apps");
    if (!nav) return;
    var saved = read();
    if (saved !== null) nav.scrollTop = saved;

    var timer = null;
    nav.addEventListener("scroll", function () {
      if (timer) return;
      timer = setTimeout(function () { timer = null; write(nav.scrollTop); }, 150);
    }, { passive: true });
    // Havola bosilganda va sahifadan chiqishda aniq holat yoziladi.
    nav.addEventListener("click", function () { write(nav.scrollTop); }, true);
    window.addEventListener("pagehide", function () { write(nav.scrollTop); });
  });
})();
