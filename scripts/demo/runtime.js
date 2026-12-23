// Bitta faylli demo: sahifalar fayl ichida (gzip + base64), marshrut manzil satridagi # dan keyin.
// Serverli qismlar shu yerda taqlid qilinadi: ariza, kalkulyator, sertifikat tekshirish, qidiruv, til almashtirish.
// Saytga yangi forma yoki HTMX endpoint qo'shilsa, shu faylga ham ishlov beruvchi qo'shing (handleSubmit).
(function () {
  "use strict";
  const DATA = window.DEMO_DATA;
  const root = document.getElementById("demo-root");
  const cache = new Map();
  let current = null; // joriy sahifa: {url, lang, page}

  const LANG_BY_HTML = { "uz-Latn": "uz", "uz-Cyrl": "oz", ru: "ru" };
  const TEXT = {
    uz: {
      badge: "Bu saytning demo nusxasi: ma'lumotlar namuna, formalar hech qayerga yuborilmaydi.",
      missing: "Demo nusxada bu sahifa yo'q (admin panel, PDF fayllar faqat haqiqiy saytda).",
      sent: "Demo: ariza yuborilmadi, faqat natija sahifasi ko'rsatildi.",
      certs: "Sinash uchun sertifikatlar:",
    },
    oz: {
      badge: "Бу сайтнинг демо нусхаси: маълумотлар намуна, формалар ҳеч қаерга юборилмайди.",
      missing: "Демо нусхада бу саҳифа йўқ (админ панел, PDF файллар фақат ҳақиқий сайтда).",
      sent: "Демо: ариза юборилмади, фақат натижа саҳифаси кўрсатилди.",
      certs: "Синаш учун сертификатлар:",
    },
    ru: {
      badge: "Это демо-копия сайта: данные примерные, формы никуда не отправляются.",
      missing: "В демо-копии этой страницы нет (админка и PDF-файлы только на настоящем сайте).",
      sent: "Демо: заявка не отправлена, показана только страница результата.",
      certs: "Сертификаты для проверки:",
    },
  };
  const t = (key) => (TEXT[(current && current.lang) || "uz"] || TEXT.uz)[key];

  // --- Ma'lumotni ochish ------------------------------------------------------------------
  async function unpack(b64) {
    const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
    const stream = new Blob([bytes]).stream().pipeThrough(new DecompressionStream("gzip"));
    return JSON.parse(await new Response(stream).text());
  }

  async function load(key, table) {
    const id = table + "|" + key;
    if (cache.has(id)) return cache.get(id);
    const raw = DATA[table][key];
    if (raw === undefined) return null;
    const value = typeof raw === "string" ? await unpack(raw) : raw;
    cache.set(id, value);
    return value;
  }

  function withAssets(html) {
    return html.replace(/\/(?:static|media)\/[\w\-./]+\.(?:svg|png|webp|jpg)/g, (url) => DATA.assets[url] || url);
  }

  // --- Marshrut -----------------------------------------------------------------------------
  function routeFromHash() {
    const raw = decodeURIComponent(location.hash.slice(1)) || "/uz/";
    const [path, anchor] = raw.split("#");
    return { url: path || "/uz/", anchor: anchor || "" };
  }

  function go(url, anchor) {
    const target = url + (anchor ? "#" + anchor : "");
    if (decodeURIComponent(location.hash.slice(1)) === target) render(url, anchor);
    else location.hash = target;
  }

  async function resolve(url) {
    for (let i = 0; i < 5; i++) {
      const page = await load(url, "pages");
      if (!page) return null;
      if (page.redirect) {
        url = page.redirect;
        continue;
      }
      return { url, page };
    }
    return null;
  }

  async function render(url, anchor, special) {
    let found = special ? { url, page: special } : await resolve(url);
    if (!found) {
      toast(t("missing"));
      if (!current) found = await resolve("/uz/");
      if (!found) return;
    }
    const { page } = found;
    root.className = page.bodyClass || "";
    root.innerHTML = withAssets(page.body);
    document.title = page.title;
    document.documentElement.lang = page.lang;
    current = { url: found.url, lang: LANG_BY_HTML[page.lang] || "uz", page };
    afterRender();
    if (anchor) {
      const el = document.getElementById(anchor);
      if (el) return el.scrollIntoView();
    }
    window.scrollTo(0, 0);
  }

  function afterRender() {
    document.documentElement.classList.remove("overflow-hidden"); // mobil menyu ochiq qolmasin
    root.querySelectorAll('a[target="_blank"]').forEach((a) => a.setAttribute("rel", "noopener"));
    enhanceCalculator(root.querySelector("#calculator"));
    showDemoCertificates();
    root.querySelectorAll("[data-cert-image]").forEach((el) => el.remove()); // demo'da haqiqiy PDF yo'q
  }

  // --- Havolalar ------------------------------------------------------------------------------
  document.addEventListener("click", (event) => {
    const link = event.target.closest("a[href]");
    if (!link || event.defaultPrevented || event.button !== 0 || event.metaKey || event.ctrlKey) return;
    const href = link.getAttribute("href");
    if (/^(tel:|mailto:|https?:|\/\/)/.test(href)) {
      if (/^https?:/.test(href)) link.target = "_blank";
      return;
    }
    event.preventDefault();
    if (href.startsWith("/media/") && DATA.assets[href]) return openAsset(href, link.hasAttribute("download"));
    if (href.startsWith("#")) {
      const el = document.getElementById(href.slice(1));
      if (el) el.scrollIntoView({ behavior: "smooth" });
      return;
    }
    const [path, anchor] = href.split("#");
    if (!/^\/(uz|oz|ru)\//.test(path)) return toast(t("missing"));
    go(path, anchor);
  });

  // Fayl ichidagi PDF: data URI'ni Blob'ga aylantirib ochadi yoki yuklaydi (brauzer data: sahifani ochmaydi).
  function openAsset(href, download) {
    const [meta, b64] = DATA.assets[href].split(",");
    const bytes = Uint8Array.from(atob(b64), (c) => c.charCodeAt(0));
    const url = URL.createObjectURL(new Blob([bytes], { type: meta.slice(5).split(";")[0] }));
    if (!download) return window.open(url, "_blank");
    const a = document.createElement("a");
    a.href = url;
    a.download = href.split("/").pop();
    a.click();
  }

  window.addEventListener("hashchange", () => {
    const { url, anchor } = routeFromHash();
    render(url, anchor);
  });

  // --- Formalar ---------------------------------------------------------------------------
  document.addEventListener(
    "submit",
    (event) => {
      const form = event.target;
      if (!root.contains(form)) return;
      event.preventDefault();
      handleSubmit(form, event.submitter);
    },
    true,
  );

  function handleSubmit(form, submitter) {
    const action = form.getAttribute("action") || "";
    if (action.includes("/i18n/setlang")) return switchLanguage(submitter && submitter.value);
    if (form.querySelector('[name="number"]') && form.querySelector('[name="secret"]')) return verify(form);
    if (form.closest("#calculator") && !form.closest(".lead-form")) return recalc(form);
    if (form.closest(".lead-form") || form.querySelector('[name="phone"]')) return submitLead(form);
    if (form.querySelector('[name="q"]')) return filterList(form);
    toast(t("missing"));
  }

  function switchLanguage(lang) {
    if (!lang || !current) return;
    const target = (current.page.alternates && current.page.alternates[lang]) || "/" + lang + "/";
    go(target);
  }

  function submitLead(form) {
    if (!form.checkValidity()) return form.reportValidity();
    go(DATA.thanks[current.lang]);
    setTimeout(() => toast(t("sent")), 300);
  }

  // Sertifikat: raqam + familiya (katta-kichik harf va lotin/kirill farqi hisobga olinmaydi)
  async function verify(form) {
    const number = form.number.value.replace(/[\W_]/g, "").toLowerCase();
    const secret = form.secret.value.trim().toLowerCase();
    const match = DATA.certs.find((c) => c.number === number && c.secrets.includes(secret));
    if (match) return go("/" + current.lang + "/verify/" + match.token + "/");
    const page = await load("verify404:" + current.lang, "special");
    const values = { number: form.number.value, secret: form.secret.value };
    await render(DATA.verify[current.lang], "", page);
    for (const [name, value] of Object.entries(values)) {
      const input = root.querySelector('[name="' + name + '"]');
      if (input) input.value = value;
    }
  }

  function showDemoCertificates() {
    const form = root.querySelector('form [name="secret"]');
    if (!form || !DATA.certs.length || root.querySelector(".demo-certs")) return;
    const box = document.createElement("div");
    box.className = "demo-certs rounded-lg border border-dashed border-line bg-paper p-4 text-sm";
    box.innerHTML =
      '<p class="font-semibold">' + t("certs") + "</p>" +
      '<ul class="mt-2 space-y-1 text-muted">' +
      DATA.certs.map((c) => '<li><a class="underline" href="/' + current.lang + "/verify/" + c.token + '/">' + escapeHtml(c.label[current.lang] || c.label.uz) + "</a></li>").join("") +
      "</ul>";
    form.closest("form").after(box);
  }

  // FAQ va qonunchilik: matn bo'yicha shu sahifaning o'zida saralash
  function filterList(form) {
    const q = (form.q.value || "").trim().toLowerCase();
    const selects = [...form.querySelectorAll("select")]
      .filter((s) => s.value)
      .map((s) => s.options[s.selectedIndex].text.trim().toLowerCase());
    const faq = root.querySelector("#faq-results");
    if (faq) {
      faq.querySelectorAll(":scope > div[id]").forEach((group) => {
        let visible = 0;
        group.querySelectorAll("details").forEach((item) => {
          const ok = !q || item.textContent.toLowerCase().includes(q);
          item.classList.toggle("demo-hide", !ok);
          if (ok) visible++;
        });
        group.classList.toggle("demo-hide", visible === 0);
      });
    }
    const legal = root.querySelector("#legal-results");
    if (legal) {
      legal.querySelectorAll("li").forEach((item) => {
        const text = item.textContent.toLowerCase();
        const ok = (!q || text.includes(q)) && selects.every((s) => text.includes(s));
        item.classList.toggle("demo-hide", !ok);
      });
    }
  }

  document.addEventListener("input", (event) => {
    const input = event.target;
    if (input.name === "q" && input.form && root.contains(input)) filterList(input.form);
  });
  document.addEventListener("change", (event) => {
    const el = event.target;
    if (!el.form || !root.contains(el)) return;
    if (el.form.querySelector('[name="q"]') && el.tagName === "SELECT") filterList(el.form);
    const calc = el.closest("#calculator");
    if (calc && !el.closest(".lead-form")) {
      if (el.name === "rule") return switchRule(el.value, el.form);
      recalc(el.form);
    }
  });

  // --- Kalkulyator (apps/leads/pricing.py bilan bir xil formula) ------------------------------
  function enhanceCalculator(calc) {
    if (!calc) return;
    const form = calc.querySelector("form");
    if (!form) return;
    form.addEventListener("input", (event) => {
      if (event.target.name === "quantity") recalc(form);
    });
    recalc(form);
  }

  async function switchRule(pk, form) {
    const quantity = form.quantity ? form.quantity.value : "1";
    const part = await load("calc:" + current.lang + ":" + pk, "special");
    if (!part) return;
    const calc = root.querySelector("#calculator");
    const wrap = document.createElement("div");
    wrap.innerHTML = withAssets(part.body);
    const fresh = wrap.querySelector("#calculator");
    calc.replaceWith(fresh);
    const newForm = fresh.querySelector("form");
    if (newForm && newForm.quantity) newForm.quantity.value = quantity;
    enhanceCalculator(fresh);
  }

  function round1000(value, mode) {
    const fn = mode === "floor" ? Math.floor : mode === "ceil" ? Math.ceil : Math.round;
    return fn(value / 1000) * 1000;
  }

  function money(value) {
    const sep = DATA.calc.labels[current.lang].sep;
    return String(Math.round(value)).replace(/\B(?=(\d{3})+(?!\d))/g, sep);
  }

  function plain(value) {
    return String(Number(value.toFixed(4)));
  }

  function recalc(form) {
    const rule = DATA.calc.rules[form.rule && form.rule.value];
    const panel = form.closest("#calculator").querySelector('[aria-live="polite"] .card');
    if (!rule || !panel) return;
    const L = DATA.calc.labels[current.lang];
    const quantity = parseInt(form.quantity.value, 10);
    const head = panel.querySelector(".bg-ink");
    panel.querySelectorAll("dl, .demo-apply").forEach((el) => el.remove());
    if (!(quantity >= 1) || quantity > rule.max) {
      head.innerHTML = '<p class="text-sm text-white/70">' + L.estimate + '</p><p class="readout mt-2 text-3xl text-white/50">—</p>';
      return;
    }
    const chosen = [];
    form.querySelectorAll('select[name^="mod_"]').forEach((s) => s.value && chosen.push(s.value));
    form.querySelectorAll('input[name^="mod_"]:checked').forEach((c) => chosen.push(c.value));
    const mods = chosen.map((pk) => rule.mods[pk]).filter(Boolean);

    const subtotal = rule.base * quantity;
    const tier = rule.tiers.find((tr) => tr[0] <= quantity);
    const discount = tier ? tier[1] : 0;
    let total = (subtotal * (100 - discount)) / 100;
    mods.forEach((m) => (total *= m.mult));
    const minApplied = total < rule.min;
    if (minApplied) total = rule.min;
    total = round1000(total);
    const spread = rule.spread / 100;
    const low = Math.max(round1000(total * (1 - spread), "floor"), rule.min);
    const high = round1000(total * (1 + spread), "ceil");

    head.innerHTML =
      '<p class="text-sm text-white/70">' + L.estimate + "</p>" +
      '<p class="readout mt-2 text-3xl sm:text-4xl">' + money(low) + " – " + money(high) +
      ' <span class="text-lg font-normal text-white/70">' + L.sum + "</span></p>";
    const row = (label, value, cls) =>
      '<div class="flex justify-between gap-4 px-6 py-3"><dt class="text-muted">' + escapeHtml(label) +
      '</dt><dd class="readout' + (cls || "") + '">' + value + "</dd></div>";
    let rows = row(L.unit, money(rule.base) + " " + L.sum) + row(L.qty, quantity);
    if (discount) rows += row(L.discount, "−" + plain(discount) + "%", " text-ok");
    mods.forEach((m) => (rows += row(m.name[current.lang], "× " + plain(m.mult))));
    if (minApplied) rows += '<div class="px-6 py-3 text-muted">' + L.min + "</div>";
    const dl = document.createElement("dl");
    dl.className = "divide-y divide-line text-sm";
    dl.innerHTML = rows;
    head.after(dl);
    // Natija ostidagi ariza formasi serverda imzolanadi: demo'da o'rniga ariza sahifasiga havola
    const leadCard = form.closest("#calculator").querySelector(".lead-form");
    if (!leadCard) {
      const apply = document.createElement("div");
      apply.className = "demo-apply border-t border-line px-6 py-4";
      apply.innerHTML = '<a class="btn btn-primary w-full" href="' + L.applyUrl + '">' + L.apply + "</a>";
      dl.after(apply);
    }
  }

  // --- Yordamchilar ----------------------------------------------------------------------------
  let toastTimer;
  function toast(message) {
    const el = document.getElementById("demo-toast");
    el.textContent = message;
    el.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => el.classList.remove("show"), 4000);
  }

  function escapeHtml(text) {
    return String(text).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]);
  }

  document.getElementById("demo-badge").addEventListener("click", () => toast(t("badge")));

  const { url, anchor } = routeFromHash();
  render(url, anchor).then(() => setTimeout(() => toast(t("badge")), 600));
})();
