# Uskunalarni tekshirish, o'qitish va sertifikatlash: veb-sayt

Django 5.2 · Tailwind CSS · HTMX/Alpine.js · django-unfold admin · uz / oz / ru tillari.

Reja va qarorlar: [docs/PLAN.md](docs/PLAN.md). Holat: **b) bosqichi** (dizayn tizimi, komponentlar, header/footer).

---

## Ishga tushirish

### 1-yo'l (asosiy): Docker

Kerak: [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Windows'da WSL2 backend bilan).

```powershell
Copy-Item .env.example .env
# .env ichida SECRET_KEY, FIELD_ENCRYPTION_KEY, PII_HMAC_KEY, IP_HASH_KEY ni to'ldiring ("Kalitlar" bo'limiga qarang)
docker compose up --build
docker compose exec web python manage.py createsuperuser
docker compose exec web python manage.py seed_demo      # boshlang'ich kontent (qoralama)
```

- Sayt: http://localhost:8000/uz/
- Admin: http://localhost:8000/boshqaruv/ (manzil `.env`dagi `ADMIN_URL`dan olinadi)

Docker konteynerida PostgreSQL, Redis va gettext bor. S bosqichidan keyin WeasyPrint (PDF) ham konteyner ichida ishlaydi.

### 2-yo'l (muqobil): venv (PowerShell)

Kerak: Python 3.12 (3.14 ham ishlaydi), Node.js 20+ (b bosqichidan boshlab Tailwind uchun), gettext (tarjimalar uchun).

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements\dev.txt

Copy-Item .env.example .env          # kalitlarni to'ldiring
python manage.py migrate
python manage.py compilemessages --ignore=.venv
python manage.py createsuperuser
python manage.py seed_demo      # boshlang'ich kontent: kompaniya, 4 yo'nalish, ruxsatnomalar
python manage.py runserver
```

`Activate.ps1` bloklansa: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

Bazasiz `.env` bilan SQLite (`db.sqlite3`) va xotira keshi ishlatiladi.

---

## Kalitlar (MUHIM)

`.env` dagi uchta kalit shaxsiy ma'lumotlarni himoya qiladi:

| Kalit | Nima uchun |
|---|---|
| `FIELD_ENCRYPTION_KEY` | Pasport va JShShIR bazada shu kalit bilan shifrlanadi (Fernet) |
| `PII_HMAC_KEY` | `pinfl_hash` / `passport_hash`: shifrlangan ma'lumot bo'yicha qidirish va takrorlanmaslik |
| `IP_HASH_KEY` | Arizalar va sertifikat tekshirish jurnalida IP manzil o'rniga xesh saqlanadi |

> **Bu kalitlar yo'qolsa, shifrlangan ma'lumotlarni va ularning xeshlarini tiklab bo'lmaydi.**
> Ularni `.env` dan tashqari, alohida xavfsiz joyda saqlang: parol menejeri yoki seyfdagi qog'oz nusxa.
> Bazaning zaxira nusxasi bilan bir joyda saqlamang. Kalitni almashtirish uchun ma'lumotni qayta shifrlash kerak:
> kalitni shunchaki o'zgartirib qo'ymang.

Yaratish:

```powershell
python -c "import secrets; print(secrets.token_urlsafe(50))"                                # SECRET_KEY
python -c "import base64,os; print(base64.urlsafe_b64encode(os.urandom(32)).decode())"     # FIELD_ENCRYPTION_KEY
python -c "import secrets; print(secrets.token_urlsafe(48))"                                # PII_HMAC_KEY, IP_HASH_KEY
```

Prod sozlamalari (`config.settings.prod`) bu kalitlarsiz ishga tushmaydi.

---

## Admin, rollar va xavfsizlik

- Admin manzili `.env`dagi `ADMIN_URL` dan olinadi (default `boshqaruv/`), `/admin/` 404 qaytaradi.
  Saytda "Kirish" havolasi footer'da turadi.
- Admin login'ga IP bo'yicha cheklov qo'yilgan: `ADMIN_LOGIN_RATELIMIT` (default `5/m`), oshsa 429 qaytadi.
- Rollar `apps/accounts/roles.py` da belgilangan: Admin, Menejer, Kontent muharriri, Sertifikat beruvchi, Inspektor.
  Ular har `migrate`dan keyin avtomatik yaratiladi va huquqlar qo'shiladi.
  Qo'lda ishga tushirish: `python manage.py sync_roles`. Admin'dan qo'shilgan huquqlar o'chirilmaydi.
- Ommaviy sahifalarda CSP ishlaydi: inline skript yo'q, JS faqat `/static/` dan yuklanadi.
  Admin CSP'dan chiqarilgan, chunki unfold inline skript ishlatadi va u login ortida turadi.
- Prod: HTTPS redirect, HSTS, secure cookie'lar. Kesh Redis'da bo'lishi shart, aks holda ratelimit workerlar o'rtasida umumiy bo'lmaydi.
- `/panel/`: kelajakdagi ichki tizim uchun rezerv qilingan (faqat xodimlar uchun).

---

## Tarjimalar

Interfeys matnlari kodda o'zbek lotinida yoziladi (`{% translate "..." %}`, `gettext`).

```powershell
python manage.py makemessages -l uz -l oz -l ru --ignore=.venv --ignore=node_modules
python scripts\translit_oz.py          # oz: lotindan kirillga avtomatik (bo'sh qatorlarni to'ldiradi)
# QR, PDF, ISO kabi qisqartmalar o'zgarmaydi; -tsiya → -ция
# locale\ru\LC_MESSAGES\django.po: ruscha tarjimani qo'lda yozing
python manage.py compilemessages --ignore=.venv
```

Windows'da gettext: `scoop install gettext` yoki `winget install mlocati.GetText`. Docker konteynerida gettext bor.
`.mo` fayllar repoda saqlanadi, shuning uchun saytni ishga tushirish uchun gettext shart emas.

Kontent (xizmatlar, kurslar...) tarjimasi django-modeltranslation orqali admin'da kiritiladi.
`oz` maydoni bo'sh bo'lsa `uz` qiymati ko'rsatiladi.

---

## Frontend (Tailwind, ikonkalar, illyustratsiyalar)

Tayyor CSS (`static/css/main.css`), vendor JS va shriftlar repoda saqlanadi. Saytni ishga tushirish uchun Node shart emas.
Shablon yoki CSS o'zgartirilsa, CSS'ni qayta build qiling:

```powershell
npm install
npm run watch     # ishlab chiqish paytida: o'zgarishlarni kuzatadi
npm run build     # yakuniy minify build va vendor fayllarni ko'chirish
```

- **Dizayn tokenlari:** `static/src/main.css` (`@theme`). Ranglar: paper, ink, accent, signal, line. Holat ranglari: ok, warn, danger.
- **Shrift:** Inter. Manrope'da o'zbek kirill harflari (қ ғ ҳ) va ʻ belgisi yo'q, shuning uchun Inter tanlandi.
- **JS:** htmx va Alpine.js'ning **CSP build**i. Komponentlar `static/js/app.js` da ro'yxatdan o'tadi, shablonlarda inline JS yozilmaydi.
- **Ikonkalar:** Lucide. Kerakli nomlarni `templates/icons/_list.txt` ga yozing, `npm run build` ularni ko'chiradi.
  Shablonda: `{% load ui %}{% icon "phone" "size-5" %}`.
- **Illyustratsiyalar:** `static/illustrations/*.svg`. Ular `scripts/draw_illustrations.py` skripti bilan yaratiladi:
  `python scripts\draw_illustrations.py`.
  Shablonda: `{% illustration "classroom" image=obj.image %}`. Rasm yuklangan bo'lsa WebP thumbnail chiqadi, bo'lmasa SVG.
- **Komponentlar:** `templates/components/`. Ular: button, card, section_header, stat, form_field, breadcrumb, pagination,
  status_badge, accordion, page_hero, language_switcher.
- **Ko'rgazma sahifasi:** `/uz/ui/` (DEBUG rejimida yoki xodimlar uchun).

---

## Testlar va kod sifati

```powershell
pytest
ruff check .
black --check .
```

---

## Loyiha tuzilishi

```
config/settings/   base · dev · prod · test
apps/accounts/     custom User, rollar
apps/core/         sozlamalar, bosh sahifa, admin sayti (unfold + ratelimit)
apps/panel/        /panel/ rezervi
templates/         shablonlar, components/
locale/            uz · oz · ru
scripts/           translit_oz.py
docs/              PLAN.md (ROADMAP.md: S bosqichi)
```

Deploy (gunicorn, nginx, zaxira nusxa skriptlari, server joylashuvi talablari) g) bosqichida qo'shiladi.
