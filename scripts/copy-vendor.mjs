// npm run build: vendor fayllarni node_modules'dan loyiha ichiga ko'chiradi (CDN ishlatilmaydi).
import { copyFileSync, mkdirSync, readFileSync, writeFileSync, existsSync } from "node:fs";
import { dirname, join } from "node:path";

const root = join(dirname(new URL(import.meta.url).pathname.replace(/^\/([A-Za-z]:)/, "$1")), "..");
const nm = (p) => join(root, "node_modules", p);
const out = (p) => join(root, p);
const copy = (from, to) => {
  mkdirSync(dirname(to), { recursive: true });
  copyFileSync(from, to);
};

// JS
copy(nm("htmx.org/dist/htmx.min.js"), out("static/js/vendor/htmx.min.js"));
copy(nm("@alpinejs/csp/dist/cdn.min.js"), out("static/js/vendor/alpine-csp.min.js"));
// Admin: modeltranslation tablari uchun jQuery UI (CDN o'rniga)
copy(nm("jquery-ui-dist/jquery-ui.min.js"), out("static/js/vendor/jquery-ui.min.js"));

// Shrift: Inter (o'zbek lotin ʻ va kirill қ ғ ҳ ў bor). OFL litsenziyasi bilan.
for (const subset of ["latin", "latin-ext", "cyrillic", "cyrillic-ext"]) {
  copy(
    nm(`@fontsource-variable/inter/files/inter-${subset}-wght-normal.woff2`),
    out(`static/fonts/inter-${subset}.woff2`),
  );
}
copy(nm("@fontsource-variable/inter/LICENSE"), out("static/fonts/LICENSE-Inter.txt"));

// Sertifikat PDF shriftlari (WOFF: WeasyPrint va Chrome ikkalasi o'qiydi):
// Tinos = Times New Roman bilan bir xil o'lchamli (Apache 2.0), Carlito = Calibri bilan bir xil o'lchamli (OFL).
for (const family of ["tinos", "carlito"]) {
  for (const subset of ["latin", "latin-ext", "cyrillic", "cyrillic-ext"]) {
    for (const weight of ["400", "700"]) {
      copy(
        nm(`@fontsource/${family}/files/${family}-${subset}-${weight}-normal.woff`),
        out(`static/fonts/pdf/${family}-${subset}-${weight}.woff`),
      );
    }
  }
  copy(nm(`@fontsource/${family}/LICENSE`), out(`static/fonts/pdf/LICENSE-${family}.txt`));
}

// Ikonkalar: Lucide (ISC). Faqat ishlatiladiganlari, templates/icons/ ga ({% icon %} tegi o'qiydi).
const icons = readFileSync(out("templates/icons/_list.txt"), "utf8")
  .split(/\s+/)
  .filter(Boolean);
const missing = [];
for (const name of icons) {
  const src = nm(`lucide-static/icons/${name}.svg`);
  if (!existsSync(src)) {
    missing.push(name);
    continue;
  }
  copy(src, out(`templates/icons/${name}.svg`));
}
copy(nm("lucide-static/LICENSE"), out("templates/icons/LICENSE-lucide.txt"));
if (missing.length) {
  console.error("Topilmagan ikonkalar:", missing.join(", "));
  process.exit(1);
}
// Ikki rangli ikonkalar: Phosphor Duotone (MIT) — Storyset rasmlari uslubida ({% duo %} tegi o'qiydi).
const duo = readFileSync(out("templates/icons/duo/_list.txt"), "utf8")
  .split(/\s+/)
  .filter(Boolean);
for (const name of duo) {
  const src = nm(`@phosphor-icons/core/assets/duotone/${name}-duotone.svg`);
  if (!existsSync(src)) {
    missing.push(`duo:${name}`);
    continue;
  }
  copy(src, out(`templates/icons/duo/${name}.svg`));
}
copy(nm("@phosphor-icons/core/LICENSE"), out("templates/icons/duo/LICENSE-phosphor.txt"));
if (missing.length) {
  console.error("Topilmagan ikonkalar:", missing.join(", "));
  process.exit(1);
}
writeFileSync(out("static/js/vendor/.built"), new Date().toISOString());
console.log(`vendor: ${icons.length} ikonka, htmx, alpine-csp, Inter`);
