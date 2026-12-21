# Loyiha rejasi (tasdiqlangan 2026-12-21)

> **Tasdiqlashda kiritilgan o'zgartirishlar (quyidagi bo'limlar ustidan amal qiladi):**
> 1. `Person.pinfl_hash`, `Person.passport_hash`: HMAC-SHA256 (`PII_HMAC_KEY` `.env`da), db_index. Unique faqat `pinfl_hash` bo'yicha (bo'sh bo'lmasa).
>    Importda Person avval `pinfl_hash` bo'yicha qidiriladi, JShShIR bo'lmasa familiya + ism + tug'ilgan sana + korxona bo'yicha. Topilsa preview'da "mavjud xodim" deb chiqadi.
>    README'da: FERNET va HMAC kalitlari yo'qolsa ma'lumotni tiklab bo'lmaydi.
> 2. `Certificate.replaces` (FK self). Admin'da "Tuzatib qayta berish" tugmasi bor: eski sertifikat revoked bo'ladi ("qayta berildi"), yangisi yangi raqam va token bilan yaratiladi.
>    Eski QR sahifasida "bekor qilingan, o'rniga № … berilgan" yozuvi va yangisiga havola chiqadi. `snapshot` admin'da faqat o'qish uchun.
> 3. Bitta Inspection yoki bitta TrainingParticipation uchun faqat bitta active sertifikat bo'ladi (shartli UniqueConstraint). Shu sababli `participation` OneToOne emas, FK.
>    `valid_until` default: o'quvda `issued_at + course.certificate_validity_months`, uskunada `inspection.next_inspection_date`. Qiymatni o'zgartirsa bo'ladi.
> 4. /verify/ sahifasida "Karimov Aziz B." ko'rinishi: familiya va ism to'liq, otasining ismi qisqartirilgan. Tug'ilgan sana va hujjat raqamlari hech qachon chiqmaydi. `abbreviate_person_name` default False.
> 5. PDF'ga shriftlar joylanadi (kirill tekshiriladi). QR: xatoni tuzatish darajasi Q, bosmada ≥ 25 mm. Dev'da asosiy yo'l Docker, venv muqobil.
>    README'da WeasyPrint uchun avval Docker/WSL2, keyin MSYS2 yo'li yoziladi.
> 6. `ADMIN_URL` `.env`dan olinadi (default `boshqaruv/`). "Kirish" havolasi footer'da. Admin login'ga ratelimit.
>    Prod: HTTPS redirect, HSTS, secure cookie, CSP (inline skriptsiz). `ip_hash` 12 oydan keyin tozalanadi (management command + cron namunasi).
> 7. Bosqichlar tartibi: **a → b → c → S → e → d → f → g**. `training.Course` va `TrainingGroup` S boshida yaratiladi, ommaviy kurs sahifalari d) da qoladi.
> 8. README'da: shaxsiy ma'lumotlar O'zbekiston hududidagi serverda saqlanadi. Baza va media'ning kunlik zaxira nusxasi uchun skript namunasi bo'ladi.
>
> Python: Docker/prod'da 3.12. Lokal venv'da 3.14 (bu kompyuterda 3.12 yo'q), kod 3.12 bilan mos (`ruff target-version = py312`).

Asos: birinchi prompt + "QO'SHIMCHA" prompt. Ular bir-biriga zid kelgan joyda qo'shimcha prompt amal qiladi.
Asosiy yo'nalishlar: **uskunalarni texnik tekshirish**, **xodimlarni o'qitish**, **sertifikat berish**.
Attestatsiya va boshqa xizmatlar ikkinchi darajali.

---

## 1. Paketlar

| Paket | Vazifasi |
|---|---|
| Django 5.2 LTS | asosiy freymvork |
| django-environ | `.env` sozlamalari, `DATABASE_URL` |
| psycopg[binary] | PostgreSQL (prod) |
| django-unfold | admin ko'rinishi |
| django-modeltranslation | kontent tarjimasi (uz/oz/ru) |
| django-htmx | HTMX so'rovlarini aniqlash (kalkulyator, filtrlar) |
| django-ratelimit | IP bo'yicha cheklov (arizalar, /verify/) |
| django-redis | prod'da umumiy kesh (ratelimit uchun shart: gunicorn workerlari o'rtasida) |
| whitenoise | statik fayllar |
| Pillow | rasmlar, WebP thumbnail (o'zimizning kichik util; tashqi thumbnail paketsiz) |
| openpyxl | Excel import/eksport |
| segno | QR kod (sof Python, SVG/PNG) |
| weasyprint | sertifikat PDF (HTML/CSS → PDF) |
| cryptography | pasport/JShShIR uchun shifrlangan model maydoni (Fernet, kalit `.env`da) |
| httpx | Telegram Bot API |
| gunicorn | prod server |
| **dev:** pytest, pytest-django, factory-boy, ruff, black, zxing-cpp | testlar; `zxing-cpp`: testda QR rasmini qayta o'qish uchun (Windows'da tizim kutubxonasisiz ishlaydi) |
| **frontend (npm):** tailwindcss v4 CLI, htmx.org, alpinejs | build qilinib `static/`ga yoziladi, CDN yo'q |

Shrift: **Inter** (variable woff2, `static/fonts/`). Manrope'da o'zbek kirill harflari қ ғ ҳ va ʻ belgisi yo'qligi aniqlandi, shuning uchun Inter tanlandi.
Ikonkalar: **Lucide** (ISC/MIT), kerakli SVG'lar `templates/icons/` ga ko'chiriladi va `{% icon "gauge" %}` tegi bilan inline chiqadi.

---

## 2. Papka tuzilishi

```
Barkamol/
├─ config/
│  ├─ settings/ base.py · dev.py · prod.py · test.py
│  ├─ urls.py  wsgi.py  asgi.py
├─ apps/
│  ├─ accounts/      custom User, rollar (Group'lar data-migratsiya bilan yaratiladi)
│  ├─ core/          SiteSettings, HomeBlock'lar, StaticPage, komponent template teglari, 404/500
│  ├─ services/      xizmatlar, bosqichlar, hujjatlar, FAQ
│  ├─ industries/    sohalar
│  ├─ training/      kurslar, guruhlar jadvali
│  ├─ legislation/   qonunchilik
│  ├─ blog/          maqolalar
│  ├─ faq/           umumiy FAQ
│  ├─ regions/       14 hudud
│  ├─ clients/       logolar, sharhlar
│  ├─ leads/         arizalar, kalkulyator, Telegram/email
│  ├─ registry/      Organization, Person, Equipment, Inspection, TrainingParticipation  ← kelajakdagi ichki tizim asosi
│  ├─ certificates/  Certificate, PDF, QR, /verify/, import, hisobotlar
│  └─ panel/         /panel/ nomlar fazosi (hozir bo'sh, faqat rezerv)
│     (kelajakda: staff/, payroll/, projects/, attendance/)
├─ templates/
│  ├─ base.html
│  ├─ components/    button, card, section_header, stat, form_field, breadcrumb, pagination, status_badge, illustration
│  ├─ icons/         Lucide SVG'lar
│  └─ <app>/...      (har app o'z templates/ papkasida ham bo'lishi mumkin)
├─ static/
│  ├─ src/main.css   Tailwind manba
│  ├─ css/           build natijasi
│  ├─ js/            htmx, alpine (npm'dan ko'chiriladi)
│  ├─ fonts/
│  └─ illustrations/ o'zim chizgan SVG'lar (pastga qarang)
├─ locale/  uz/ oz/ ru/   (.po)
├─ fixtures/demo.json      python manage.py loaddata demo
├─ deploy/  nginx.conf.example · gunicorn.conf.py
├─ docs/    PLAN.md · ROADMAP.md
├─ tests/   (umumiy: smoke testlar har sahifa × 3 til)
├─ Dockerfile · docker-compose.yml (web + postgres + redis + nginx)
├─ package.json · pyproject.toml (ruff, black, pytest) · requirements/{base,dev,prod}.txt
├─ .env.example · README.md · manage.py
```

---

## 3. Modellar

`[T]` belgisi: maydon modeltranslation orqali uch tilda (uz/oz/ru) saqlanadi.
Hamma kontent modellarida `created_at`, `updated_at` bor, ular quyida takrorlanmaydi.

### accounts
- **User** (AbstractUser): `middle_name`, `phone`, `position`, `is_inspector` (bool, tekshiruvlar uchun inspektorlar ro'yxati).
  Keyinchalik `staff.Employee` OneToOne bilan bog'lanadi.
- **Group'lar** (data-migratsiya bilan): Admin, Menejer, Kontent muharriri, **Sertifikat beruvchi**, Inspektor.

### core
- **SiteSettings** (singleton): `company_name[T]`, `phone`, `phone_secondary`, `telegram`, `email`, `address[T]`,
  `work_hours[T]`, `map_embed_url`, `accreditation_number`, `accreditation_text[T]`, ijtimoiy tarmoqlar (`instagram`, `facebook`, `youtube`, `linkedin`),
  statistika: `stat_years`, `stat_specialists`, `stat_equipment_inspected`, `stat_people_trained`, `stat_certificates`, `stat_regions`;
  SEO default: `seo_title[T]`, `seo_description[T]`, `og_image`; `logo`, `favicon`.
- **HomeSection**: `key` (hero, directions, how_it_works, legal, ...), `title[T]`, `subtitle[T]`, `body[T]`, `image` (ImageField, bo'sh bo'lsa SVG),
  `illustration` (SVG tanlovi), `is_active`, `order`.
- **HomeStep** (bosqichlar bloki): `section` FK, `title[T]`, `text[T]`, `icon`, `order`.
- **StaticPage**: `kind` (about, privacy, terms, offer), `title[T]`, `slug[T]`, `body[T]` (HTML, admin'da oddiy matn muharriri), `image`, SEO maydonlari.
- **SeoMixin** (abstract): `meta_title[T]`, `meta_description[T]`, `og_image`.

### services
- **ServiceCategory**: `name[T]`, `slug[T]`, `order`.
- **Service**: `category` FK, `title[T]`, `slug[T]`, `short_description[T]`, `description[T]`, `icon` (Lucide nomi, tanlov),
  `image`, `illustration`, `price_from` (Decimal, ixtiyoriy), `price_unit[T]` ("uskuna uchun", "kishi uchun"...),
  `is_primary` (bosh sahifada katta kartochka: tekshirish / o'qitish / sertifikat), `is_active`, `order`, SEO.
- **ServiceStep**: `service` FK, `title[T]`, `text[T]`, `order`.
- **ServiceDocument** (kerakli hujjatlar): `service` FK, `title[T]`, `order`.
- **ServiceFAQ**: `service` FK, `question[T]`, `answer[T]`, `order`.
- **MeasuredFactor** (attestatsiya omillari: shovqin, tebranish, yoritilganlik, mikroiqlim, chang, gaz, EMM): `name[T]`, `icon`, `description[T]`, `order`.
  Attestatsiya xizmati sahifasida va kalkulyatorda ishlatiladi.

### industries
- **Industry**: `name[T]`, `slug[T]`, `icon`, `description[T]`, `order`, `is_active`.

### training
- **CourseCategory**: `name[T]`, `slug[T]`, `order`.
- **Course**: `category` FK, `title[T]`, `slug[T]`, `short_description[T]`, `description[T]`, `program[T]` (modullar),
  `hours`, `certificate_validity_months`, `price`, `format` (offline/online/mixed), `image`, `is_active`, `order`, SEO.
- **TrainingGroup**: `course` FK, `code` (masalan MM-2026-07), `start_date`, `end_date`, `location[T]`, `format`, `seats_total`, `seats_taken`,
  `is_public` (saytdagi "yaqin guruhlar"da ko'rinadimi), `status` (rejalashtirilgan / o'qish ketmoqda / tugagan).
  Bo'sh o'rin: `seats_total - seats_taken` (property).
- Kursga yozilish: alohida model emas, `leads.Lead` (`course`, `training_group` FK bilan).

### legislation
- **DocumentType** (Qonun, Qaror, Nizom, GOST, SanQvaM...): `name[T]`, `order`.
- **LegalCategory**: `name[T]`, `slug[T]`.
- **LegalDocument**: `doc_type` FK, `category` FK, `number`, `date`, `title[T]`, `summary[T]`, `file` (PDF, ixtiyoriy), `official_url` (ixtiyoriy),
  `is_active`. Qidiruv: sarlavha/raqam/izoh bo'yicha; filtr: tur, kategoriya, yil (HTMX bilan).

### blog
- **BlogCategory**: `name[T]`, `slug[T]`.
- **Tag**: `name[T]`, `slug`.
- **Post**: `category` FK, `tags` M2M, `title[T]`, `slug[T]`, `excerpt[T]`, `body[T]`, `cover`, `author` (User FK), `status` (qoralama/chop etilgan),
  `published_at`, SEO.

### faq
- **FAQCategory**: `name[T]`, `order`. **FAQItem**: `category` FK, `question[T]`, `answer[T]`, `order`, `show_on_home`.

### regions
- **Region** (14 ta: Qoraqalpog'iston Resp., 12 viloyat, Toshkent sh.): `name[T]`, `slug[T]`, `intro[T]`, `body[T]`,
  `representative_name`, `phone`, `address[T]`, `order`, SEO.

### clients
- **ClientLogo**: `name`, `logo`, `url`, `order`, `is_active` (demo: bo'sh, yoki neytral "Korxona A" placeholder'lar).
- **Testimonial**: `author_name`, `author_position[T]`, `company[T]`, `text[T]`, `rating`, `is_active`, `order`.

### leads
- **Lead**: `name`, `phone` (+998XXXXXXXXX validatsiya va normallashtirish), `organization_name`, `service` FK?, `course` FK?, `training_group` FK?,
  `workplaces_count`?, `equipment_count`?, `people_count`?, `message`, `source_url`, `language`, `utm_source/medium/campaign/term/content`,
  `calculator_data` (JSON), `consent` (majburiy True), `ip_hash`, `user_agent`, `status` (Yangi → Ko'rildi → Bog'lanildi → Taklif yuborildi → Shartnoma → Rad etildi),
  `assigned_to` (User FK?), `notified_telegram`, `notified_email` (bool, xato bo'lsa False qoladi va admin'da ko'rinadi),
  **kelajak uchun:** `converted` (bool), `converted_at`, `organization` (FK → `registry.Organization`, ixtiyoriy). Kelajakdagi `projects.Project` ham shu lead'ga FK bilan bog'lanadi.
- **LeadNote**: `lead` FK, `author` FK, `text`, `created_at`. **LeadStatusChange**: `lead`, `from`, `to`, `by`, `at` (avtomatik).
- **Kalkulyator sozlamalari** (umumlashtirilgan, quyidagi 1-savolga qarang):
  - **PriceRule**: `service` FK (OneToOne), `unit` (uskuna / xodim / ish joyi), `base_price_per_unit`, `min_total`, `is_active`.
  - **PriceTier**: `rule` FK, `min_quantity`, `discount_percent`.
  - **PriceModifier**: `rule` FK, `name[T]`, `multiplier`, `kind` (omil / uskuna turi / format), `order`.
  - Natija: `[min; max]` oralig'i (hisoblangan narx ± sozlanadigan foiz), arizaga JSON bo'lib qo'shiladi.

### registry  (yangi; ichki tizim asosi)
- **Organization** (mijoz korxona): `name`, `inn` (STIR, 9 raqam, unique), `address`, `contact_person`, `phone`, `email`, `notes`, `is_active`.
- **Person** (o'qitilgan xodim): `last_name`, `first_name`, `middle_name`, `birth_date`, `position`, `organization` FK,
  `passport` (shifrlangan, ixtiyoriy), `pinfl` (JShShIR, shifrlangan, ixtiyoriy). Ommaviy sahifalarda hech qachon ko'rsatilmaydi;
  admin'da faqat ruxsati borlar ko'radi (`registry.view_sensitive_person` huquqi).
- **EquipmentType** (admin'da sozlanadigan ro'yxat: kolonna, bosim idishi, bug' qozoni, kompressor, quvur o'tkazgich, yuk ko'targich...): `name[T]`, `order`.
- **Equipment**: `organization` FK, `name`, `equipment_type` FK, `serial_number` (zavod raqami), `inventory_number`, `manufacturer`,
  `manufacture_year`, `location` (o'rnatilgan joyi), `parameters` (JSON: bosim, harorat, hajm... admin'da kalit-qiymat), `is_active`.
  Unique: (`organization`, `serial_number`).
- **Inspection**: `equipment` FK, `date`, `inspector` (User FK, `is_inspector=True`), `inspection_type` (birlamchi / navbatdagi / navbatdan tashqari / gidravlik sinov ...),
  `result` (yaroqli / shartli yaroqli / yaroqsiz), `conditions` (shartli yaroqli bo'lsa shartlar), `notes`, `act_number` (dalolatnoma raqami),
  `next_inspection_date`, `created_by`.
- **InspectionAttachment**: `inspection` FK, `file`, `title`.
- **TrainingParticipation**: `group` FK (`training.TrainingGroup`), `person` FK, `exam_score`, `passed` (bool), `exam_date`. Unique: (`group`, `person`).
- **ImportBatch**: `group` FK, `file`, `uploaded_by`, `status` (preview / imported / failed), `rows` (JSON: tahlil natijasi va xatolar), `created_at`.

### certificates
- **CertificateSettings** (singleton): `prefix_training` (masalan "OQ"), `prefix_equipment` ("TX"), `default_signer_name`, `default_signer_position`,
  `signature_image`, `stamp_image`, `page_orientation` (albom / kitob), `abbreviate_person_name` (bool → "Karimov A. B."),
  `show_pdf_download` (bool), `verify_domain` (`.env`dagi `SITE_DOMAIN` ustidan yozilmaydi, faqat ko'rsatish uchun).
- **CertificateNumberSequence**: `prefix`, `year`, `last_value`. Raqam `select_for_update` bilan beriladi: `OQ-2026-000123`.
- **Certificate**:
  - `kind`: training / equipment;
  - `participation` (OneToOne → TrainingParticipation, ixtiyoriy) **yoki** `inspection` (FK → Inspection, ixtiyoriy): CheckConstraint, aynan bittasi turiga mos bo'lishi shart;
  - `number` (unique), `verify_token` (`secrets.token_urlsafe(16)`, unique, db_index, tahrirlanmaydi);
  - `issued_at`, `valid_until`, `signer_name`, `signer_position`;
  - `snapshot` (JSON): berilgan paytdagi ma'lumotlar (F.I.Sh., kurs, soat, uskuna, zavod raqami...).
    /verify/ sahifasi va PDF shundan chiziladi. Keyin Person yoki Equipment tahrirlansa ham sertifikat o'zgarmaydi;
  - `status`: active / suspended / revoked (saqlanadi), `status_reason`;
    **ko'rinadigan holat** (property): revoked → suspended → `valid_until < bugun` bo'lsa "muddati o'tgan" → "amal qiladi";
  - `pdf_file`, `pdf_sha256`, `issued_by` (User FK), `verification_count` (keshlangan son).
  - Huquqlar (Meta.permissions): `issue_certificate`, `revoke_certificate`. Ikkalasi ham faqat "Sertifikat beruvchi" guruhida.
- **CertificateStatusLog**: `certificate` FK, `from_status`, `to_status`, `reason` (bekor qilish yoki to'xtatishda majburiy), `changed_by`, `changed_at`.
- **VerificationLog**: `certificate` FK (topilmagan bo'lsa null), `method` (qr / manual), `success` (bool), `ip_hash` (HMAC-SHA256, SECRET_KEY'dan alohida tuz bilan),
  `device_type` (mobile / tablet / desktop / bot, User-Agent'dan oddiy aniqlash), `created_at`.

---

## 4. URL xaritasi

Hamma ommaviy sahifalar til prefiksi bilan: `/uz/`, `/oz/`, `/ru/` (`i18n_patterns`, `prefix_default_language=True`).

| URL | Sahifa |
|---|---|
| `/` | → `/uz/` ga redirect (brauzer tili bo'yicha) |
| `/{lang}/` | Bosh sahifa |
| `/{lang}/xizmatlar/` · `/{lang}/xizmatlar/<slug>/` | Xizmatlar ro'yxati va xizmat sahifasi |
| `/{lang}/kurslar/` · `/{lang}/kurslar/<slug>/` | Kurslar, kurs sahifasi (yaqin guruhlar, "Kursga yozilish") |
| `/{lang}/kurslar/jadval/` | Yaqin guruhlar jadvali |
| `/{lang}/qonunchilik/` · `/{lang}/qonunchilik/<id>/` | Qonunchilik (qidiruv va filtr HTMX bilan) |
| `/{lang}/blog/` · `/{lang}/blog/kategoriya/<slug>/` · `/{lang}/blog/teg/<slug>/` · `/{lang}/blog/<slug>/` | Blog |
| `/{lang}/savol-javob/` | FAQ |
| `/{lang}/hududlar/` · `/{lang}/hududlar/<slug>/` | Hududlar |
| `/{lang}/sohalar/` | Sohalar |
| `/{lang}/biz-haqimizda/` · `/{lang}/kontaktlar/` | Biz haqimizda, Kontaktlar |
| `/{lang}/sahifa/<slug>/` | Maxfiylik siyosati, Foydalanish shartlari, Ommaviy oferta |
| `/{lang}/narx-kalkulyatori/` | Kalkulyator (HTMX: `POST .../hisoblash/` → partial) |
| `/{lang}/ariza/` (POST) · `/{lang}/ariza/rahmat/` | Ariza yuborish (HTMX yoki oddiy POST), rahmat sahifasi |
| **`/{lang}/verify/`** | Qo'lda tekshirish formasi (raqam + familiya yoki zavod raqami) |
| **`/{lang}/verify/<token>/`** | Sertifikat holati (noindex, sitemap'da yo'q) |
| **`/{lang}/verify/<token>/pdf/`** | Asl PDF (sozlamada yoqilgan bo'lsa) |
| `/verify/<token>/` | Tilsiz manzil (QR ichidagi URL): brauzer tilini aniqlab, `/uz|oz|ru/verify/<token>/` ga redirect |
| `/admin/` | Django admin (unfold). "Kirish" tugmasi shu yerga olib boradi |
| `/admin/certificates/...` | Qo'shimcha admin view'lari: import, preview, bir bosishda berish, ZIP, korxona hisoboti |
| `/panel/` | Rezerv nomlar fazosi (hozir login talab qiladi va bo'sh sahifa ko'rsatadi) |
| `/sitemap.xml` · `/robots.txt` | SEO |

Slug'lar har tilda alohida (`slug_uz`, `slug_oz`, `slug_ru`). Til almashtirganda shu sahifaning boshqa tildagi slug'iga o'tadi.
`oz` Django'da standart kod emas: `LANG_INFO` ga qo'shiladi, hreflang `uz-Cyrl` bo'ladi (`uz` → `uz-Latn`, `ru` → `ru`).

---

## 5. Bosh sahifa (uch yo'nalish atrofida)

1. **Hero:** "Uskunalarni texnik tekshirish, xodimlarni o'qitish va sertifikatlash". CTA: **Ariza qoldirish** (sariq), **Narxni hisoblash**,
   alohida ko'zga tashlanadigan **Sertifikatni tekshirish** (QR ikonkasi bilan). Illyustratsiya: inspektor kolonna yonida.
2. Statistika: "o'lchov ko'rsatkichi" uslubida (shkala va tabular raqamlar).
3. **Uch yo'nalish:** uchta katta kartochka (Tekshirish / O'qitish / Sertifikat), har birida illyustratsiya va havola.
4. "Tekshiruv qanday o'tadi" bosqichlari: ariza → ko'rik va o'lchovlar → dalolatnoma → sertifikat va QR.
5. Yaqin o'quv guruhlari (3–4 ta, bo'sh o'rinlar bilan).
6. Sertifikat va QR tekshirish bloki: telefonda skanerlash illyustratsiyasi, "Qanday tekshiriladi" va `/verify/` formasi.
7. Boshqa xizmatlar (attestatsiya va h.k.): kichik kartochkalar. Attestatsiya omillari attestatsiya xizmati sahifasiga ko'chadi.
8. Sohalar · Mijozlar/sharhlar (bo'lsa) · Qonuniy talab va jarimalar · FAQ · Ariza formasi.

Header'da: menyu, til tanlash, telefon, **"Sertifikatni tekshirish"** tugmasi, "Kirish".
Mobil'da: pastda doimiy "Ariza" va "Tekshirish" tugmalari.

---

## 6. Illyustratsiyalar (`static/illustrations/`, o'zim chizaman)

Yagona uslub: yassi, 1.5px ingichka chiziq (#1F2A30), to'ldirish #2F6F6A / #D9D6CE / #F6F5F1, sariq #E8A317 faqat kichik urg'u uchun.
- `inspector-column.svg`: inspektor o'lchov asbobi bilan rektifikatsiya kolonnasi yonida (hero)
- `pressure-vessel.svg`: bosim idishi, quvurlar, manometr
- `classroom.svg`: o'quv xonasida dars
- `certificate-qr.svg`: QR kodli sertifikat va uni skanerlayotgan telefon
- `factory.svg`: zavod tashqi ko'rinishi
- `team.svg`: jamoa
- `grid-scale.svg`: fon uchun setka va shkala motivi

Har bo'limda `image` (ImageField) bor: yuklangan bo'lsa WebP thumbnail chiqadi, bo'lmasa SVG.
Dekorativ rasmlarda `aria-hidden="true"`, ma'noli rasmlarda alt matni.

---

## 7. Sertifikatlar moduli: asosiy qarorlar

- **QR:** `https://{SITE_DOMAIN}/verify/<token>/` (`SITE_DOMAIN` `.env`dan). segno bilan SVG (PDF uchun) va PNG (admin'da ko'rish uchun).
- **/verify/<token>/:** login talab qilinmaydi. Yuqorida katta holat belgisi (yashil / sariq / qizil, matn va ikonka bilan, faqat rangga tayanmaydi).
  `X-Robots-Tag: noindex, nofollow`, `<meta name="robots">`, `Cache-Control: no-store`, sitemap'ga kirmaydi.
  Pastda: "Haqiqiy tekshirish faqat {DOMEN} saytida. Manzil satrini tekshiring."
- **Topilmagan token:** "Sertifikat topilmadi — soxta bo'lishi mumkin", **404** status. Har urinish VerificationLog'ga yoziladi.
- **Qo'lda tekshirish:** raqam + (familiya **yoki** zavod raqami). Taqqoslash katta-kichik harf va lotin/kirill farqiga sezgir emas.
  Biror maydon mos kelmasa har doim bir xil "topilmadi" javobi qaytadi (qaysi maydon xato ekani aytilmaydi). Ratelimit: 10/daqiqa/IP, oshsa 429.
- **PDF:** HTML/CSS shablon (A4, albom yoki kitob). WeasyPrint. PDF faqat berish paytida bir marta yaratiladi, SHA-256 saqlanadi.
  Holat o'zgarsa PDF qayta yaratilmaydi.
  Windows dev: WeasyPrint Pango/GTK talab qiladi. README'da MSYS2 orqali o'rnatish yo'li yoziladi
  (`pacman -S mingw-w64-x86_64-pango` + `WEASYPRINT_DLL_DIRECTORIES`). PDF generatsiyasi alohida funksiya ortida bo'ladi.
  Kutubxona topilmasa admin'da aniq xabar chiqadi, PDF talab qilmaydigan testlar ishlayveradi.
- **Admin ish jarayoni:**
  - Guruh sahifasida: "Excel import" (shablonni yuklab olish) → preview (xato qatorlar qizil, sababi bilan) → "Import" (`transaction.atomic`, bitta xato bo'lsa hech narsa saqlanmaydi);
  - "O'tganlarga sertifikat berish" (bir bosish) → "Hamma PDF'larni ZIP qilib yuklab olish";
  - Inspection: natija yaroqli yoki shartli yaroqli bo'lsa "Sertifikat berish" tugmasi chiqadi;
  - Bekor qilish yoki to'xtatish: alohida forma, sabab majburiy, tarixga yoziladi;
  - Ro'yxat filtrlari: holat, tur, korxona, "30 kun ichida muddati tugaydi", bekor qilinganlar. Qidiruv: raqam, F.I.Sh., zavod raqami;
  - Korxona hisoboti: uskunalar, tekshiruvlar, sertifikatlar, keyingi tekshiruv sanalari (CSV va XLSX);
  - Sertifikat sahifasida "necha marta tekshirilgan" va oxirgi tekshirishlar ro'yxati.

---

## 7a. O'quv sertifikati shabloni va muharriri (namuna asosida, 2026-12-21)

Namuna: "Mehnatni muhofaza qilish sohasida o'qitilgani va bilimlari tekshirilgani to'g'risidagi sertifikat" (A4, kitob formati).
**Dizayn va joylashuv namunadagidek qoladi.** Joylashuv yuqoridan pastga:
gerb, qizil sarlavha, "SERTIFIKAT", ta'lim muassasasi, litsenziya, egasi, tashkilot, lavozim, o'quv dasturi, o'quv rejasi (soat),
uchta imzolovchi qatori, berilgan sana va amal qilish muddati, reestr raqami, **QR chap pastda**, huquqiy asos matni o'ngda,
eng pastda manzil. Atrofida naqshli ramka.

- **Gerb rasmi** admin'dan yuklanadi (chizilmaydi). **Ramka**: o'zim chizgan, namunadagi uslubdagi naqshli SVG.
  Uning o'rniga admin'dan blankaning fon rasmini yuklash ham mumkin.
- **Hamma matnlar tahrirlanadi.** Hech biri kodda qattiq yozilmaydi. Default qiymatlar quyidagi manbalardan olinadi:

  | Maydon | Default manbasi |
  |---|---|
  | Ta'lim muassasasi nomi, litsenziya matni, huquqiy asos matni, manzil va kontakt qatori | CertificateSettings |
  | Imtihon komissiyasi raisi, ta'lim muassasasi rahbari, davlat texnik inspektori (lavozim + F.I.Sh.) | TrainingGroup (guruh bo'yicha), bo'lmasa CertificateSettings |
  | Sertifikat egasi, faoliyat joyi (tashkilot), kasbi (lavozimi) | Person, Organization |
  | O'quv dasturi nomi, o'quv rejasi (soat) | Course |
  | Berilgan sana | guruh tugagan sana yoki bugun |
  | Amal qilish muddati matni ("Uch yil davomida") va `valid_until` | `course.certificate_validity_months` |
  | Reestr raqami | ketma-ket hisoblagich |

- **Raqam formati** CertificateSettings'da sozlanadi. Default `{seq:05d}` (namunadagidek `00412`). `{prefix}-{year}-{seq:06d}` ham mumkin.
- **Muharrir (admin):** chapda forma (yuqoridagi hamma maydonlar), o'ngda jonli ko'rinish. Ko'rinish HTMX bilan PDF bilan bir xil HTML shablondan chiziladi.
  Tugmalar: "Qoralama saqlash" va "Berish": raqam va token beriladi, PDF yaratiladi, bazaga snapshot va SHA-256 bilan yoziladi.
  Guruh uchun: komissiya va sanani bir marta kiritib, hammaga birdaniga berish mumkin.
- **Berilgandan keyin** maydonlar o'zgartirilsa, "Tuzatib qayta berish" yo'li ishlaydi (1-o'zgartirish, 2-band). Muharrir eski ma'lumotlar bilan ochiladi.
  Yangi raqam va token beriladi, eskisi "qayta berildi" sababi bilan bekor qilinadi. Shunday qilib QR doim haqiqiy yozuvga olib boradi.
- **PDF faqat bazadagi sertifikatdan yaratiladi:** reestrda yozuvi va QR'i bo'lmagan PDF chiqarib bo'lmaydi.
- Demo ma'lumotlarida namunadagi tashkilot nomi, litsenziya raqamlari va shaxslar ismlari ishlatilmaydi. Ularning o'rniga neytral qiymatlar qo'yiladi.

---

## 7b. Namuna sayt tuzilishidan olinganlar (2026-12-21, foydalanuvchi so'rovi bilan)

Namuna saytdan faqat **tuzilish va funksiyalar** olinadi. Matn, logo, mijozlar va fotosuratlar ko'chirilmaydi.
Dizayn o'zimizniki ("muhandislik laboratoriyasi", zamonaviy).

- **Header:** logo, menyu, til tanlash, "Sertifikatni tekshirish", CTA "Ariza qoldirish".
  - "Xizmatlar ▾" dropdown: xizmat nomi va bir qatorli izoh, oxirida "Barcha xizmatlar".
  - "Kompaniya ▾" dropdown: Biz haqimizda, Litsenziyalar, Mijozlar, Hududlar, Savol-javob.
- **Footer (4 ustun):**
  - brend va akkreditatsiya, ijtimoiy tarmoqlar;
  - Xizmatlar va kurslar;
  - Ma'lumot: biz haqimizda, litsenziyalar, mijozlar, sertifikatni tekshirish, qonunchilik, blog, FAQ;
  - Kontaktlar va ish vaqti.
  - Ostida 14 hudud havolalari, eng pastda huquqiy sahifalar, © va "Kirish".
- **Biz haqimizda:** hero, tarix, statistika, ish jarayoni (qadamlar va har birining davomiyligi), raqamli afzalliklar, jamoa guruhlari,
  sharhlar, litsenziya va guvohnomalar, kafolatlar, CTA. Hammasi admin'dan boshqariladi.
- **Xizmatlar ro'yxati:** kartochkada "Kim uchun" va "Davriylik" maydonlari bor (Service'ga `audience[T]`, `frequency[T]` qo'shiladi).
  Pastda qo'shimcha xizmatlar, jarayon, sohalar va CTA.
- **Qonunchilik:** hujjat kartochkasida raqam, sana, izoh, hajm ("N modda") va ichki sahifa bor.
  Qo'shimcha bloklar: jarimalar jadvali (`FineRule`: buzilish, BHM, so'm), "so'nggi o'zgarishlar" xronologiyasi, rasmiy manbalar.
  **Bizda qo'shimcha:** qidiruv, tur, kategoriya va yil bo'yicha filtr, sahifalash.
- **Blog:** kategoriya filtri, sahifalash, muqova va o'qish vaqti.
- **FAQ:** guruhlar bo'yicha akkordeon. **Bizda qo'shimcha:** qidiruv va guruhlar bo'yicha tez havolalar.
- **Kontaktlar:**
  - kontakt kartochkalari (telefon, email, Telegram, WhatsApp, manzil), ish vaqti jadvali, xarita (embed), qisqa FAQ;
  - ariza formasi: ism, telefon, "Sizni nima qiziqtiradi?", tashkilot, xabar, rozilik;
  - hamkorlik bloki.
- **Qo'shimcha sahifalar:** `/litsenziyalar/`, `/mijozlar/`, sohalar ro'yxati va soha sahifalari.

---

## 7c. Kompaniya hujjatlari va yo'nalishlar aniqlashtirildi (2026-12-21)

Kompaniya: **"MAGRUR TEX NAZORAT" MChJ** (STIR 312083018, Farg'ona viloyati). Ma'lumotlar admin'dan (SiteSettings) kiritiladi.

**To'rtta faoliyat yo'nalishi.** Xizmatlar menyusi, bosh sahifa va kalkulyator shu yo'nalishlar atrofida quriladi:
1. Bosim ostida ishlovchi qurilmalarni ko'rik va sinovdan o'tkazish.
2. Qozonlarni ko'rik va sinovdan o'tkazish.
3. Yuk ko'tarish inshootlarini ko'rik va sinovdan o'tkazish.
4. Kadrlar malakasini oshirish va qayta tayyorlash (o'qitish).

Sertifikat va QR orqali tekshirish yo'nalish emas, umumiy funksiya. Attestatsiya va boshqa xizmatlar ikkinchi darajali.
Illyustratsiyalarga **qozon** (`boiler.svg`) va **yuk ko'tarish krani** (`crane.svg`) qo'shiladi.

**Ruxsat hujjatlari (o'zgarmaydi, saytda ko'rsatiladi).** Bu hujjatlar `/litsenziyalar/` sahifasida, bosh sahifada ishonch bloki sifatida va footer'da chiqadi.
Ular `Permit` (yoki `License`) modelida saqlanadi:

| Maydon | Izoh |
|---|---|
| turi | tasdiqnoma / ruxsatnoma |
| nomi[T] | |
| raqami | №956664, №1924330... |
| reyestr raqami | X-1772534, R-8111442413240... |
| beruvchi organ[T] | |
| faoliyat turi[T] | |
| amal qilish muddati | bo'sh bo'lsa muddatsiz |
| PDF fayl | |
| rasmiy reyestrdagi havola | hujjatdagi QR olib boradigan manzil |
| tartib | |

- Holat ("Faol" / "Muddati tugagan") sanadan hisoblanadi.
- **Tasdiqnoma** (Oliy ta'lim, fan va innovatsiyalar vazirligi): kadrlar malakasini oshirish va qayta tayyorlash.
  U o'quv yo'nalishlari ro'yxati bilan keladi. Ro'yxatni `PermitItem` qatorlari sifatida saqlash yoki kurslarga bog'lash mumkin.
  Demo kurslar shu ro'yxat asosida yaratiladi.
- **Ruxsatnomalar** (Sanoat, radiatsiya va yadro xavfsizligi qo'mitasi): uchtasi bir xil shaklda.
  Ular bosim ostida ishlovchi qurilmalar, qozonlar va yuk ko'tarish inshootlari uchun. Har birining amal qilish muddati bor (1 yil), shuning uchun
  admin'da "30 kun ichida muddati tugaydi" ogohlantirishi bo'ladi.
- PDF fayllar repoga qo'shilmaydi, admin'dan yuklanadi.

**O'zgaradigan hujjat: o'quv sertifikati** (7a bo'lim). Muharrirda asosan quyidagilar o'zgaradi:
F.I.Sh., korxona, soat, komissiya a'zolarining familiyalari va sanalar.
Ta'lim muassasasi nomi va litsenziya matni: kompaniyaning o'z tasdiqnomasi ma'lumotlari, CertificateSettings'da.

---

## 7d. Reference saytning xizmat sahifalaridan xulosalar (2026-12-21)

Faqat tuzilma olinadi; matn, raqam va dizayn ko'chirilmaydi. Jarima va muddatlar faqat rasmiy manbadan (lex.uz) tekshirilib kiritiladi.

**c) bosqichida qo'shildi (xizmat sahifasi):**
- "Siz nima olasiz" ro'yxati (`deliverables_text`);
- "Qonunchilik asosi" kartochkalari, lex.uz havolasi bilan (`ServiceLegalBasis` inline);
- "Talab bajarilmasa" bloki (`risks_text`): bo'sh bo'lsa chiqmaydi.

**d) bosqichida (o'qitish):**
- Kurs darajalari kartochkalari: soat, davomiylik, kimlar uchun, beriladigan hujjat.
- Yo'nalish kartochkalari: ishchilar va rahbarlar uchun soat alohida, sertifikat amal qilish muddati (oy).
- O'qish formati: o'quv markazida, onlayn, korxonaga chiqib.
- Ikki yo'l: tashkilotlar (ariza va shartnoma) va jismoniy shaxslar.
- "Qanday hujjat olasiz" bloki: sertifikat, bayonnoma, bayonnomadan ko'chirma.

**e) bosqichida (ariza formasi):**
- Maydonlar: ism, telefon (+998 oldindan yozilgan), qiziqish (yo'nalishlar ro'yxati), tashkilot, xabar.
- Shaxsiy ma'lumotlarga rozilik belgisi majburiy.
- Xizmat sahifasidan ochilsa, qiziqish maydoni avtomatik tanlanadi.

**Keyinroq (ixtiyoriy):** davriylik jadvali, ikki xizmatni solishtirish jadvali, PDF taqdimot yuklab olish.

---

## 8. Bosqichlar (har biri alohida commit, har biridan keyin to'xtayman)

| # | Bosqich |
|---|---|
| a | Skelet, settings (base/dev/prod/test), `.env.example`, custom User, rollar, i18n (uz/oz/ru), unfold admin, `/panel/` rezervi, ruff/black/pytest |
| b | Dizayn tizimi: Tailwind build, shriftlar, ikonkalar, komponentlar, base/header/footer, mobil menyu, illyustratsiyalar |
| c | core + services + industries + bosh sahifa |
| d | training, legislation, blog, faq, regions, clients |
| **S** | **Sertifikatlar reyestri: registry + certificates, PDF, QR, /verify/, import, ZIP, hisobotlar, testlar** |
| e | leads, kalkulyator, Telegram/email |
| f | SEO, sitemap, schema.org, hreflang |
| g | Testlar (3 til × hamma sahifa), demo fixtures, README, Dockerfile, docker-compose, nginx/gunicorn, `docs/ROADMAP.md` |

Izoh: qo'shimcha promptda "a–g dan keyin, e) dan oldin" deyilgan. Buni **d) dan keyin, e) dan oldin** deb tushundim.
Bosh sahifadagi "Sertifikatni tekshirish" tugmasi c) bosqichida qo'yiladi, S bosqichida ishlay boshlaydi.

---

## 9. Testlar (asosiylari)

- Har ommaviy sahifa uchala tilda 200 qaytaradi; 404 sahifasi 404 qaytaradi.
- Ariza: telefon formati, rozilik majburiy, honeypot, ratelimit; Telegram xato bersa ham ariza saqlanadi (mock bilan).
- Kalkulyator: pog'onali chegirma va ko'paytuvchilar hisobi.
- Sitemap: hamma til, /verify/ yo'q.
- Sertifikatlar: token unique va uzunligi ≥ 22 belgi; ketma-ket raqam yoki token bilan ma'lumot olinmaydi;
  holatlar (amal qiladi, muddati o'tgan, to'xtatilgan, bekor qilingan); noma'lum token 404;
  QR rasmi zxing-cpp bilan qayta o'qiladi va URL mos keladi; qo'lda tekshirishda noto'g'ri familiya → ma'lumot yo'q; ratelimit 429;
  Excel import: xato qatorlar ko'rsatiladi, qisman import bo'lmaydi; huquqsiz foydalanuvchi sertifikat bera olmaydi yoki bekor qila olmaydi;
  bekor qilishda sabab majburiy.
