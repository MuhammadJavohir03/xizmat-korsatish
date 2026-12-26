/* Admin panel chap menyusi:
   1) sahifa almashganda menyu o'z joyida qoladi (aylantirish holati shu oyna uchun eslab qolinadi);
   2) tanlangan bo'lim ostida logo rangidagi fon turadi va bosilgan bo'limga sirpanib boradi
      (saytdagi mobil pastki panel kabi). Bosilganda sahifa darhol ochiladi, fon esa yangi sahifa
      to'liq chizilib bo'lgach sirpanadi: ikkalasi bir vaqtda bo'lmagani uchun qotish yo'q;
   3) qotish yo'q: menyu bandi ustiga kelinganda brauzer o'sha sahifani oldindan tayyorlab qo'yadi
      (Chrome/Edge: Speculation Rules, prerender) — bosilganda sahifa darhol ochiladi.
   Holat sahifa birinchi marta chizilishidan oldin tiklanadi. Bezagi — static/css/admin.css (.mt-pill). */
(function () {
  "use strict";
  var KEY_SCROLL = "adminSidebar:scroll";
  var KEY_MOVE = "adminSidebar:move";

  function read(key) {
    try { var v = sessionStorage.getItem(key); return v === null ? null : JSON.parse(v); } catch (e) { return null; }
  }
  function write(key, value) {
    try { sessionStorage.setItem(key, JSON.stringify(value)); } catch (e) { /* maxfiy oyna */ }
  }

  // --- Oldindan tayyorlash (prerender) -------------------------------------------------------
  // Faqat menyu havolalari; ustiga ~0,2 soniya kelinsa yoki bosila boshlaganda. Admin GET
  // sahifalari ma'lumotni o'zgartirmaydi. Boshqa brauzerlarda bu qism shunchaki ishlamaydi.
  if (window.HTMLScriptElement && HTMLScriptElement.supports && HTMLScriptElement.supports("speculationrules")) {
    var rules = document.createElement("script");
    rules.type = "speculationrules";
    rules.textContent = JSON.stringify({
      prerender: [{
        where: { and: [
          { selector_matches: "#nav-sidebar-apps a[href]" },
          { not: { selector_matches: "[target=_blank], [download]" } },
          { not: { href_matches: "*/logout*" } }
        ] },
        eagerness: "moderate"
      }]
    });
    document.head.appendChild(rules);
  }

  var started = false;

  function start(nav) {
    if (started) return;
    started = true;
    var reduce = window.matchMedia && window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    var active = nav.querySelector("a.active");

    var pill = document.createElement("span");
    pill.className = "mt-pill no-anim";
    pill.setAttribute("aria-hidden", "true");
    nav.insertBefore(pill, nav.firstChild);
    nav.classList.add("mt-has-pill", "mt-init"); // birinchi chizishda rang o'tishlari yo'q

    var current = null;
    var clicked = false;
    var restored = false;

    function box(link) {
      var n = nav.getBoundingClientRect(), r = link.getBoundingClientRect();
      return { x: r.left - n.left + nav.scrollLeft, y: r.top - n.top + nav.scrollTop, w: r.width, h: r.height };
    }
    // Hozir ko'rinib turgan joy (harakat o'rtasida bo'lsa ham).
    function pillBox() {
      var m = new DOMMatrixReadOnly(getComputedStyle(pill).transform);
      return { x: m.m41, y: m.m42, w: pill.offsetWidth, h: pill.offsetHeight };
    }
    var moving = false; // harakat ketyapti: o'lcham o'zgarishi uni to'xtatmasin
    pill.addEventListener("transitionend", function (e) { if (e.propertyName === "transform") moving = false; });
    function show(b, animate) {
      moving = !!animate && !reduce;
      pill.classList.toggle("no-anim", !moving);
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

    // Sahifa ko'rsatilganda: menyu joyi va fon. Fon eski joyida turadi va sahifa to'liq
    // chizilib, brauzer bo'shagandan keyin sirpanadi — sahifa ochilishi bilan bir vaqtga
    // to'g'ri kelmaydi, shuning uchun qotmaydi.
    function whenIdle(fn) {
      var run = function () {
        var idle = window.requestIdleCallback || function (f) { setTimeout(f, 60); };
        idle(function () { requestAnimationFrame(function () { requestAnimationFrame(fn); }); }, { timeout: 250 });
      };
      if (document.readyState === "complete") run();
      else window.addEventListener("load", run, { once: true });
    }
    function activate() {
      restored = false;
      restore();
      mark(active);
      var move = read(KEY_MOVE);
      write(KEY_MOVE, null);
      if (!active) { place(null); return; }
      var target = box(active);
      if (!move || !move.from || Math.abs(move.from.y - target.y) < 2 || reduce) { place(active, false); return; }
      show({ x: move.from.x, y: move.from.y, w: target.w, h: target.h }, false);
      moving = true; // kutish paytida o'lcham kuzatuvchilari fonni joyiga sakratmasin
      whenIdle(function () { place(active, true); });
    }

    if (document.prerendering) {
      // Oldindan tayyorlangan sahifa: hozircha jim turadi, ko'rsatilgan zahoti holatni oladi.
      mark(active);
      place(active, false);
      document.addEventListener("prerenderingchange", activate, { once: true });
    } else {
      activate();
    }
    requestAnimationFrame(function () { requestAnimationFrame(function () { nav.classList.remove("mt-init"); }); });

    nav.addEventListener("click", function (e) {
      var link = e.target.closest && e.target.closest("a[href]");
      if (!link || !nav.contains(link)) {
        setTimeout(function () { place(current, false); }, 60); // guruh ochildi/yopildi
        return;
      }
      if (e.button !== 0 || e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || link.target === "_blank") return;
      // Sahifa darhol ochiladi; fon hozircha joyida, bosilgan band esa yengil yorishadi.
      // Fon yangi sahifada, u to'liq chizilgandan keyin sirpanadi.
      clicked = true;
      write(KEY_MOVE, { from: pill.style.opacity === "1" ? pillBox() : box(link) });
      if (restored) write(KEY_SCROLL, nav.scrollTop);
      if (link !== current) link.classList.add("mt-pending");
    }, true);

    var timer = null;
    nav.addEventListener("scroll", function () {
      if (timer) return;
      timer = setTimeout(function () { timer = null; if (restored) write(KEY_SCROLL, nav.scrollTop); }, 150);
    }, { passive: true });

    window.addEventListener("pagehide", function () {
      if (restored) write(KEY_SCROLL, nav.scrollTop);
      // Menyudan emas (havola, orqaga tugmasi): keyingi sahifa fonni shu joydan olib boradi.
      if (!clicked && current && current.offsetParent) write(KEY_MOVE, { from: box(current), to: null, t: 0 });
    });
    // Orqaga tugmasi (bfcache): sahifa xotiradan qaytsa, fon joyida tursin.
    window.addEventListener("pageshow", function (e) {
      if (e.persisted) {
        clicked = false;
        var p = nav.querySelector(".mt-pending");
        if (p) p.classList.remove("mt-pending");
        mark(active);
        place(active, false);
      }
    });

    // Menyu kengligi o'zgarsa (Unfold sozlaydi yoki foydalanuvchi suradi) — fon moslashadi.
    if (window.ResizeObserver) {
      new ResizeObserver(function () { restore(); if (!moving) place(current, false); }).observe(nav);
    }
    new MutationObserver(function (list) {
      if (moving) return;
      for (var i = 0; i < list.length; i++) if (list[i].target !== pill) { place(current, false); return; }
    }).observe(nav, { subtree: true, attributes: true, attributeFilter: ["style"] });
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
