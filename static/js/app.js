// Alpine komponentlari (CSP build: inline ifodalar o'rniga shu yerda ro'yxatdan o'tadi).
// Bu fayl alpine-csp.min.js dan OLDIN yuklanadi (ikkalasi ham defer).
document.addEventListener("alpine:init", () => {
  const Alpine = window.Alpine;

  // Dropdown / ochiladigan blok: header menyusi, til tanlash.
  Alpine.data("disclosure", () => ({
    open: false,
    toggle() {
      this.open = !this.open;
    },
    close() {
      this.open = false;
    },
    closeAndFocus() {
      if (!this.open) return;
      this.open = false;
      this.$refs.button && this.$refs.button.focus();
    },
  }));

  // Mobil menyu: ochilganda sahifa aylanmaydi, Esc bilan yopiladi.
  Alpine.data("mobileMenu", () => ({
    open: false,
    toggle() {
      this.open = !this.open;
      if (this.open) this.placePanel();
      document.documentElement.classList.toggle("overflow-hidden", this.open);
      if (this.open) this.$nextTick(() => this.$refs.panel && this.$refs.panel.focus());
    },
    // Panel header'ning pastki chetidan boshlanadi (yuqori panel ko'rinib turgan-turmaganidan qat'i nazar).
    placePanel() {
      const header = this.$refs.header;
      const panel = this.$refs.panel;
      if (header && panel) panel.style.top = Math.max(0, header.getBoundingClientRect().bottom) + "px";
    },
    close() {
      if (!this.open) return;
      this.open = false;
      document.documentElement.classList.remove("overflow-hidden");
      this.$refs.button && this.$refs.button.focus();
    },
  }));
});

// HTMX: CSRF tokeni har so'rovga qo'shiladi (meta tegidan).
document.addEventListener("htmx:configRequest", (event) => {
  const token = document.querySelector('meta[name="csrf-token"]');
  if (token) event.detail.headers["X-CSRFToken"] = token.content;
});

// HTMX: forma xatolari (422) va cheklov (429) javoblari ham forma o'rniga chiqadi.
document.addEventListener("htmx:beforeSwap", (event) => {
  const status = event.detail.xhr.status;
  if (status === 422 || status === 429) {
    event.detail.shouldSwap = true;
    event.detail.isError = false;
  }
});


// Mobil pastki panel: ko'k fon tanlangan tugma tomon sirpanib boradi.
// Oldingi sahifadagi joy sessionStorage'da: yangi sahifa ochilganda fon o'sha joydan joriy tugmaga suriladi.
(() => {
  const KEY = "mobile-bar";
  const remember = (i) => {
    try {
      sessionStorage.setItem(KEY, String(i));
    } catch (_e) {
      /* xususiy rejim: eslab qolinmaydi */
    }
  };
  const recall = () => {
    try {
      const v = sessionStorage.getItem(KEY);
      return v === null ? -1 : Number(v);
    } catch (_e) {
      return -1;
    }
  };

  function setup() {
    const bar = document.querySelector("[data-mobile-bar]");
    if (!bar) return;
    const items = [...bar.querySelectorAll("[data-i]")];
    const current = Number(bar.dataset.active);

    const move = (i, animate) => {
      if (!animate) bar.classList.add("no-anim");
      if (i >= 0) bar.style.setProperty("--i", String(i));
      bar.classList.toggle("has-pill", i >= 0);
      items.forEach((el, k) => el.classList.toggle("is-active", k === i));
      if (!animate) {
        void bar.offsetWidth; // uslubni qo'llatish, keyin animatsiya qaytadi
        bar.classList.remove("no-anim");
      }
    };

    bar.classList.add("js");
    const previous = recall();
    if (previous >= 0 && previous !== current) {
      move(previous, false);
      requestAnimationFrame(() => requestAnimationFrame(() => move(current, true)));
    } else {
      move(current, false);
    }
    remember(current);

    if (bar.dataset.ready) return;
    bar.dataset.ready = "1";
    const reduce = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    items.forEach((el, k) => {
      el.addEventListener("click", (e) => {
        if (el.dataset.go) {
          delete el.dataset.go; // kechiktirilgan bosish: odatdagidek ochilsin
          return;
        }
        const href = el.getAttribute("href");
        move(k, true);
        if (href.startsWith("tel:")) {
          // qo'ng'iroq sahifani almashtirmaydi: fon bir oz turib joyiga qaytadi
          setTimeout(() => move(Number(bar.dataset.active), true), 900);
          return;
        }
        remember(k);
        if (k === current || reduce || e.metaKey || e.ctrlKey || e.shiftKey || e.button !== 0) return;
        // fon yetib borsin, keyin sahifa ochiladi
        e.preventDefault();
        setTimeout(() => {
          el.dataset.go = "1";
          el.click();
        }, 320);
      });
    });
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", setup);
  else setup();
  // Orqaga tugmasi (bfcache): joriy sahifa holatiga qaytariladi
  window.addEventListener("pageshow", (e) => {
    if (e.persisted) setup();
  });
})();

// Illyustratsiyalar: sichqonchasiz qurilmada (telefon) rasm ekranga chiqqanda sahna bir marta o'ynaydi.
// Kompyuterda kursor kartochka ustiga borganda CSS o'zi o'ynatadi (frontend/illustrations.css).
(() => {
  if (!("IntersectionObserver" in window)) return;
  if (!window.matchMedia("(hover: none)").matches) return;
  if (window.matchMedia("(prefers-reduced-motion: reduce)").matches) return;

  const io = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        // ekrandan chiqsa qayta tayyorlanadi: keyingi safar yana o'ynaydi
        entry.target.classList.toggle("is-playing", entry.isIntersecting);
      });
    },
    { threshold: 0.55 },
  );
  const scan = (root) => {
    root.querySelectorAll(".ill:not([data-io])").forEach((el) => {
      el.dataset.io = "1";
      io.observe(el);
    });
  };
  const start = () => {
    scan(document);
    // sahifa qismlari almashganda (HTMX, demo) yangi rasmlar ham kuzatiladi
    new MutationObserver(() => scan(document)).observe(document.body, { childList: true, subtree: true });
  };
  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", start);
  else start();
})();
