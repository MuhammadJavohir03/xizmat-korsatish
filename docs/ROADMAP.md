# Kelajak rejasi (ROADMAP)

Rejadagi a–g bosqichlari (docs/PLAN.md, 8-bo'lim) bajarilgan. Bu fayl uch qismdan iborat:
1. Saytni ishga tushirishdan oldin mijozdan kerak bo'lgan ma'lumotlar.
2. Kelajakdagi bo'limlar va ular mavjud modellarga qanday ulanadi.
3. Texnik qarz va kichik yaxshilanishlar.

---

## 1. Ishga tushirishdan oldin (mijozdan)

Seed'dagi qiymatlarning bir qismi o'rinbosar. Hammasi admin orqali almashtiriladi, kodga tegish shart emas.

| Nima | Qayerda (admin) | Hozir |
|---|---|---|
| Telefon, email, Telegram, ijtimoiy tarmoqlar | Sayt sozlamalari | `+998 00 000-00-00`, `info@example.uz` |
| Logotip, favicon, OpenGraph rasmi | Sayt sozlamalari | Standart belgi |
| Statistika (yillar, uskunalar, xodimlar) | Sayt sozlamalari | 0 (bosh sahifada yashirin) |
| Kalkulyator narxlari | Kalkulyator: narx qoidalari | Yo'q (`--prices` faqat namuna) |
| Kurslar: soatlar, dastur, narx, guruh sanalari | O'quv kurslari, guruhlar | Yo'q (`--demo-courses` faqat namuna) |
| Qonunchilik hujjatlari va jarimalar | Qonunchilik | Yo'q: lex.uz dan kiritiladi |
| Maxfiylik siyosati, foydalanish shartlari, oferta | Sahifalar | Qoralama matn: yurist ko'rib chiqishi kerak |
| Sertifikat blankasi: imzolovchilar, litsenziya, gerb, muhr | Sertifikat sozlamalari | Faqat tashkilot nomi |
| Ruxsatnomalar skanlari | Ruxsat hujjatlari | Raqam va sanalar bor, fayllar yo'q |
| Mijozlar logotiplari va sharhlar | Mijozlar | Bo'sh: sahifada faqat sarlavha qoladi |
| Xizmat rasmlari | Xizmatlar | SVG illyustratsiyalar |

Server: O'zbekiston hududida (README: "Serverga o'rnatish"). `SITE_DOMAIN` aniq bo'lgach QR kodlar shu domen bilan chiqadi:
**domen keyin o'zgarsa, berilgan sertifikatlardagi QR eski domenga olib boradi** (eski domendan redirect saqlash kerak bo'ladi).

---

## 2. Rejalashtirilgan bo'limlar

### Mavjud asos

| Model | Kelajakda nima bilan bog'lanadi |
|---|---|
| `registry.Organization` | Mijoz kabineti (korxona o'z xodimlari va uskunalarini ko'radi), `leads.Lead.organization`, shartnomalar |
| `registry.Person` | Mijoz kabinetida xodimlar ro'yxati; o'qishga qayta yozish eslatmalari |
| `registry.Equipment`, `Inspection` | Tekshiruv rejasi va inspektorlar yuklamasi (KPI), keyingi tekshiruv eslatmalari |
| `training.TrainingGroup` | Davomat (`attendance`), o'qituvchi yuklamasi, ish haqi hisobi (`payroll`) |
| `certificates.Certificate` | Mijoz kabinetida PDF yuklab olish; muddati tugashidan 30 kun oldin xabar |
| `leads.Lead` | `converted`, `organization` maydonlari bor: CRM va loyihalar (`projects.Project`) shu yerdan boshlanadi |
| `accounts.User` (`is_inspector`) | Xodimlar bo'limi (`staff`), KPI |

### Navbat (taklif qilingan tartibda)

1. **Eslatmalar** (eng kam ish, foydasi katta):
   `Certificate.objects.expiring(30)` va `Inspection.next_inspection_date` bo'yicha korxonaga email/Telegram xabari.
   Kunlik cron buyrug'i (`purge_ip_hashes` kabi). Korxona kontakti `Organization` ga qo'shiladi.
2. **Mijoz kabineti** (`/kabinet/`): korxona foydalanuvchisi faqat o'z `Organization`iga tegishli sertifikatlar,
   uskunalar va hisobotni ko'radi. Hisobot `registry.reports` da tayyor. Kirish: telefon + SMS kod yoki parol.
3. **Ichki panel** (`/panel/` rezerv qilingan): xodimlar, davomat, loyihalar (`projects.Project` → `leads.Lead`), KPI, ish haqi.
4. **Davlat reestri bilan integratsiya:** API bo'lsa, berilgan sertifikatlarni avtomatik yuborish.
5. **Sayt uchun qo'shimchalar** (PLAN.md, "Keyinroq"): uskunalar davriylik jadvali, ikki xizmatni solishtirish,
   PDF taqdimot yuklab olish.

---

## 3. Texnik qarz va yaxshilanishlar

- **Docker prod build** bu kompyuterda sinalmagan (Docker o'rnatilmagan). Birinchi serverga o'rnatishda
  `docker compose -f docker-compose.prod.yml build` va README'dagi 5-qadamdagi tekshiruvlar o'tkazilsin.
- **CI** yo'q: GitHub Actions'da `pytest`, `ruff`, `black --check` va Docker build qo'shish tavsiya qilinadi.
- **Monitoring:** xatolar hozir `ADMINS` emailiga boradi. Sentry (yoki o'xshash) ulash, `/healthz/` ni tashqi uptime xizmatiga qo'yish.
- **Media rasmlar:** yuklangan rasmlardan WebP thumbnail yaratiladi; CDN kerak bo'lsa nginx keshi yetarli.
- **SEO:** Google Search Console va Yandex Webmaster'ga `sitemap.xml` ni topshirish; uzun xizmat nomlari uchun admin'da
  "SEO sarlavha" ni to'ldirish (60 belgigacha).
- **Python:** lokal venv 3.14, Docker 3.12. Kod `ruff target-version = py312` bilan tekshiriladi.
