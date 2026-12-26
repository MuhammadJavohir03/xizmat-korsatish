// Telefondagi test (templates/quiz/): qidiruv, javoblarni saqlash, taymer, avtomatik yakunlash.
(function () {
  "use strict";

  // Ism qidirish
  var filter = document.querySelector("[data-filter]");
  if (filter) {
    filter.addEventListener("input", function () {
      var q = filter.value.trim().toLowerCase();
      document.querySelectorAll(".people li[data-name]").forEach(function (li) {
        li.hidden = q && li.dataset.name.indexOf(q) === -1;
      });
    });
  }

  var form = document.getElementById("quiz");
  if (!form) return;
  var total = form.querySelectorAll("fieldset.q").length;
  var answeredEl = form.querySelector("[data-answered]");
  var submitting = false;

  function answered() {
    return form.querySelectorAll("fieldset.q input:checked").length;
  }
  function refresh() {
    var n = answered();
    if (answeredEl) answeredEl.textContent = n;
    var warn = form.querySelector("[data-unanswered]");
    if (warn) warn.hidden = n >= total;
  }

  // Har tanlovda serverga saqlanadi (telefon o'chsa ham javoblar qoladi).
  var timer = null;
  function save() {
    clearTimeout(timer);
    timer = setTimeout(function () {
      var data = new FormData(form);
      fetch(form.dataset.save, { method: "POST", body: data, credentials: "same-origin" }).catch(function () {});
    }, 300);
  }
  form.addEventListener("change", function () { refresh(); save(); });
  refresh();

  form.addEventListener("submit", function (e) {
    if (submitting) return;
    var button = form.querySelector("[data-confirm]");
    if (button && !window.confirm(button.dataset.confirm)) { e.preventDefault(); return; }
    submitting = true;
  });

  // Taymer: vaqt tugasa avtomatik yakunlanadi.
  var left0 = parseInt(form.dataset.left, 10);
  var deadline = Date.now() + left0 * 1000;
  var timerEl = form.querySelector("[data-timer]");
  if (!isNaN(left0) && timerEl) {
    var tick = function () {
      var left = Math.max(0, Math.round((deadline - Date.now()) / 1000));
      var m = Math.floor(left / 60), s = left % 60;
      timerEl.textContent = m + ":" + (s < 10 ? "0" : "") + s;
      timerEl.classList.toggle("low", left <= 60);
      if (left <= 0 && !submitting) { submitting = true; form.submit(); return; }
      setTimeout(tick, 1000);
    };
    tick();
  }
})();
