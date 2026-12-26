/* Admin panel chap menyusi:
   1) sahifa almashganda menyu o'z joyida qoladi (aylantirish holati shu oyna uchun eslab qolinadi);
   2) tanlangan bo'lim ostida logo rangidagi fon turadi va bosilgan bo'limga sirpanib boradi
      (saytdagi mobil pastki panel kabi).
   Holat sahifa birinchi marta chizilishidan oldin tiklanadi: menyu sakramaydi, pirpiramaydi.
   Bezagi — static/css/admin.css (.mt-pill). */
(function () {
  "use strict";
  var KEY_SCROLL = "adminSidebar:scroll";
  var KEY_PILL = "adminSidebar:pill";

  function read(key) {
    try { var v = sessionStorage.getItem(key); return v === null ? null : JSON.parse(v); } catch (e) { return null; }
  }
  function write(key, value) {
    try { sessionStorage.setItem(key, JSON.stringify(value)); } catch (e) { /* maxfiy oyna */ }
  }

  var started = false;

  function start(nav) {
    if (started) return;
    started = true;
    var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;

    var active = nav.querySelector("a.active");
    var restored = false;
    function restore() {
      if (restored || !nav.clientHeight) return; // telefonda menyu yopiq: ochilganda tiklanadi
      restored = true;
      var saved = read(KEY_SCROLL);
      if (typeof saved === "number") nav.scrollTop = saved;
      if (active) {
        // Faol bo'lim ko'rinmay qolsa (boshqa joydan kelindi) — uni o'rtaga olib kelamiz.
        var n = nav.getBoundingClientRect(), r = active.getBoundingClientRect();
        if (r.top < n.top || r.bottom > n.bottom) nav.scrollTop += r.top - n.top - (n.height - r.height) / 2;
      }
    }
    restore();

    var pill = document.createElement("span");
    pill.className = "mt-pill no-anim";
    pill.setAttribute("aria-hidden", "true");
    nav.insertBefore(pill, nav.firstChild);
    nav.classList.add("mt-has-pill", "mt-init"); // birinchi chizishda rang o'tishlari yo'q
    requestAnimationFrame(function () { requestAnimationFrame(function () { nav.classList.remove("mt-init"); }); });

    var current = null;
    var clicked = false;

    function box(link) {
      var n = nav.getBoundingClientRect(), r = link.getBoundingClientRect();
      return { x: r.left - n.left + nav.scrollLeft, y: r.top - n.top + nav.scrollTop, w: r.width, h: r.height };
    }
    function show(b, animate) {
      pill.classList.toggle("no-anim", !animate || reduce);
      pill.style.width = b.w + "px";
      pill.style.height = b.h + "px";
      pill.style.transform = "translate(" + b.x + "px," + b.y + "px)";
      pill.style.opacity = b.w ? "1" : "0";
    }
    function mark(link) {
      if (current) current.classList.remove("mt-current");
      current = link;
      if (link) link.classList.add("mt-current");
    }
    function place(link, animate) {
      if (!link || !link.offsetParent) { pill.style.opacity = "0"; return; }
      show(box(link), animate);
    }

    // Oldingi sahifadagi joydan yangi bo'limga sirpanib keladi (agar joy boshqa bo'lsa).
    var from = read(KEY_PILL);
    mark(active);
    if (active && from && Math.abs(from.y - box(active).y) > 2) {
      show(from, false);
      void pill.offsetWidth;
      requestAnimationFrame(function () { place(active, true); });
    } else {
      place(active, false);
    }

    nav.addEventListener("click", function (e) {
      var link = e.target.closest && e.target.closest("a[href]");
      if (!link || !nav.contains(link)) {
        setTimeout(function () { place(current, false); }, 60); // guruh ochildi/yopildi
        return;
      }
      if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || link.target === "_blank") return;
      clicked = true;
      mark(link);
      place(link, true);
      write(KEY_PILL, box(link));
      if (restored) write(KEY_SCROLL, nav.scrollTop);
    }, true);

    var timer = null;
    nav.addEventListener("scroll", function () {
      if (timer) return;
      timer = setTimeout(function () { timer = null; write(KEY_SCROLL, nav.scrollTop); }, 150);
    }, { passive: true });

    window.addEventListener("pagehide", function () {
      if (restored) write(KEY_SCROLL, nav.scrollTop);
      if (!clicked && current) write(KEY_PILL, box(current));
    });
    // Orqaga tugmasi (bfcache): sahifa xotiradan qaytsa, fon joyida tursin.
    window.addEventListener("pageshow", function (e) {
      if (e.persisted) { clicked = false; mark(active); place(active, false); }
    });

    // Menyu kengligi o'zgarsa (Unfold sozlaydi yoki foydalanuvchi suradi) — fon moslashadi.
    if (window.ResizeObserver) new ResizeObserver(function () { restore(); place(current, false); }).observe(nav);
    new MutationObserver(function (list) {
      for (var i = 0; i < list.length; i++) if (list[i].target !== pill) { place(current, false); return; }
    }).observe(nav, {
      subtree: true, attributes: true, attributeFilter: ["style"]
    });
  }

  // Unfold sahifani Alpine ishga tushguncha yashirib turadi (<html x-cloak>): menyu o'lchami
  // shundan keyin ma'lum bo'ladi. x-cloak olingan zahoti — birinchi chizishdan oldin — boshlaymiz.
  var root = document.documentElement;
  function tryStart(force) {
    var nav = document.getElementById("nav-sidebar-apps");
    // Telefonda menyu yopiq bo'ladi (o'lchami 0): ochilganda fon o'z joyini topadi.
    if (!nav || (!force && (root.hasAttribute("x-cloak") || !nav.clientHeight))) return false;
    start(nav);
    return true;
  }

  if (!tryStart()) {
    var watcher = new MutationObserver(function () { if (tryStart()) watcher.disconnect(); });
    watcher.observe(root, { attributes: true, attributeFilter: ["x-cloak"] });
    window.addEventListener("load", function () { watcher.disconnect(); tryStart(true); });
  }
})();
