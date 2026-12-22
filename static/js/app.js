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

