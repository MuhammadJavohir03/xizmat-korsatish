/* Admin panel: faolsizlik bo'yicha avtomatik chiqish. Server tomoni: apps/core/idle_logout.py */
(function () {
  "use strict";

  var script = document.currentScript;
  if (!script) return;
  var params = new URL(script.src, location.href).searchParams;
  var timeout = parseInt(params.get("t"), 10) * 1000;
  if (!timeout) return; // login sahifasi yoki o'chirilgan

  var PING_EVERY = 30 * 1000; // faol bo'lsa serverga shuncha vaqtda bir marta xabar
  var WARN_BEFORE = Math.min(60 * 1000, timeout / 2); // oxirgi daqiqada ogohlantirish
  var KEY_ACTIVITY = "adminIdle:lastActivity";
  var KEY_LOGOUT = "adminIdle:logout";

  var TEXT = {
    uz: ["Faolsizlik sababli", "soniyadan keyin tizimdan chiqasiz.", "Davom etish"],
    oz: ["Фаолсизлик сабабли", "сониядан кейин тизимдан чиқасиз.", "Давом этиш"],
    ru: ["Из-за бездействия вы выйдете из системы через", "сек.", "Продолжить"],
  };
  var lang = (document.documentElement.lang || "uz").slice(0, 2);
  var text = TEXT[lang] || TEXT.uz;

  function storageGet(key) {
    try { return parseInt(localStorage.getItem(key), 10) || 0; } catch (e) { return 0; }
  }
  function storageSet(key, value) {
    try { localStorage.setItem(key, String(value)); } catch (e) { /* maxfiy oyna */ }
  }

  var lastActivity = Date.now();
  var lastPing = Date.now(); // sahifa ochilishining o'zi serverga so'rov edi
  var lastStored = 0;
  var done = false;
  storageSet(KEY_ACTIVITY, lastActivity);

  function lastSeen() {
    return Math.max(lastActivity, storageGet(KEY_ACTIVITY));
  }

  function goToLogin() {
    var next = location.pathname + location.search;
    location.replace(params.get("login") + "?next=" + encodeURIComponent(next));
  }

  function csrfToken() {
    var input = document.querySelector("#logout-form input[name=csrfmiddlewaretoken]")
      || document.querySelector("input[name=csrfmiddlewaretoken]");
    if (input) return input.value;
    var match = document.cookie.match(/(?:^|;\s*)csrftoken=([^;]+)/);
    return match ? decodeURIComponent(match[1]) : "";
  }

  function logout() {
    if (done) return;
    done = true;
    storageSet(KEY_LOGOUT, Date.now()); // boshqa tablar ham login sahifasiga o'tadi
    fetch(params.get("out"), {
      method: "POST",
      credentials: "same-origin",
      headers: { "X-CSRFToken": csrfToken() },
    }).then(goToLogin, goToLogin);
  }

  function ping() {
    lastPing = Date.now();
    fetch(params.get("ping"), { credentials: "same-origin", redirect: "manual", cache: "no-store" })
      .then(function (response) {
        // 401 yoki login'ga yo'naltirish: server allaqachon chiqarib yuborgan
        if (response.status !== 204 && !done) { done = true; goToLogin(); }
      }, function () { /* tarmoq uzildi: keyingi safar */ });
  }

  function onActivity() {
    if (done) return;
    var now = Date.now();
    lastActivity = now;
    if (now - lastStored > 1000) { lastStored = now; storageSet(KEY_ACTIVITY, now); }
    if (now - lastPing >= PING_EVERY) ping();
    if (banner && !banner.hidden) banner.hidden = true;
  }

  ["mousemove", "mousedown", "keydown", "wheel", "scroll", "touchstart", "input"].forEach(
    function (name) {
      window.addEventListener(name, onActivity, { passive: true, capture: true });
    }
  );

  window.addEventListener("storage", function (event) {
    if (event.key === KEY_LOGOUT && event.newValue && !done) { done = true; goToLogin(); }
  });

  // Ogohlantirish oynachasi (admin.css'dagi .admin-idle-banner)
  var banner = null;
  var counter = null;
  function ensureBanner() {
    if (banner || !document.body) return;
    banner = document.createElement("div");
    banner.className = "admin-idle-banner";
    banner.setAttribute("role", "alert");
    banner.hidden = true;
    var message = document.createElement("span");
    counter = document.createElement("strong");
    message.append(text[0] + " ", counter, " " + text[1]);
    var button = document.createElement("button");
    button.type = "button";
    button.textContent = text[2];
    button.addEventListener("click", onActivity);
    banner.append(message, button);
    document.body.appendChild(banner);
  }

  function tick() {
    if (done) return;
    var left = timeout - (Date.now() - lastSeen());
    if (left <= 0) { logout(); return; }
    if (left <= WARN_BEFORE) {
      ensureBanner();
      if (banner) {
        counter.textContent = String(Math.ceil(left / 1000));
        banner.hidden = false;
      }
    } else if (banner && !banner.hidden) {
      banner.hidden = true; // boshqa tabda ishlashdi
    }
  }

  setInterval(tick, 1000);
  // Kompyuter uxlab qolib, qaytib ochilganda darhol tekshirish
  document.addEventListener("visibilitychange", function () {
    if (document.visibilityState === "visible") tick();
  });
})();
