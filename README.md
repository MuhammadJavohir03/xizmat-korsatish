# Uskunalarni tekshirish, o'qitish va sertifikatlash: veb-sayt

Django 5.2 · Tailwind CSS · HTMX/Alpine.js · django-unfold admin · uz / oz / ru tillari.

Reja va qarorlar: [docs/PLAN.md](docs/PLAN.md). Kelajak rejasi: [docs/ROADMAP.md](docs/ROADMAP.md).
Holat: rejadagi hamma bosqichlar (a–g) bajarilgan.

**Saytdan foydalanish qo'llanmasi (skrinshotlar bilan):** [docs/QOLLANMA.md](docs/QOLLANMA.md): mijoz uchun sahifalar,
boshqaruv paneli, kurs va guruhlar, sertifikat berish va tekshirish, arizalar, narxlar, rollar.

---

## Ishga tushirish

### 1-yo'l (asosiy): Docker

Kerak: [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Windows'da WSL2 backend bilan).

```powershell
Copy-Item .env.example .env
# .env ichida SECRET_KEY, FIELD_ENCRYPTION_KEY, PII_HMAC_KEY, IP_HASH_KEY ni to'ldiring ("Kalitlar" bo'limiga qarang)
docker compose up --build
docker compose exec web python manage.py createsuperuser
docker compose exec web python manage.py seed_demo         # boshlang'ich kontent
docker compose exec web python manage.py seed_demo --demo  # + namuna kurslar, narxlar, maqola, DEMO sertifikat
```

- Sayt: http://localhost:8000/uz/
- Admin: http://localhost:8000/boshqaruv/ (manzil `.env`dagi `ADMIN_URL`dan olinadi)

Docker konteynerida PostgreSQL, Redis, gettext va WeasyPrint (Pango) bor: sertifikat PDF konteyner ichida yaratiladi.
Dev konteyner kodni volume bilan ulaydi, CSS esa lokalda `npm run build` (yoki `npm run watch`) bilan yig'iladi.

### 2-yo'l (muqobil): venv (PowerShell)

Kerak: Python 3.12 (3.14 ham ishlaydi), Node.js 20+ (Tailwind uchun), gettext (tarjimalar uchun).

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements\dev.txt

Copy-Item .env.example .env          # kalitlarni to'ldiring
python manage.py migrate
python manage.py compilemessages --ignore=.venv
python manage.py createsuperuser
python manage.py seed_demo      # boshlang'ich kontent: kompaniya, 4 yo'nalish, ruxsatnomalar, 14 hudud, FAQ
# python manage.py seed_demo --demo   # + hamma namuna ma'lumotlar (pastdagi jadval)
npm ci; npm run build           # CSS va vendor fayllar
python manage.py runserver
```

**Demo ma'lumotlar.** `seed_demo` qayta ishga tushirilsa mavjud yozuvlarga tegmaydi (`--force` bilan qayta yozadi).

| Buyruq | Nima qo'shiladi | Prod'da |
|---|---|---|
| `seed_demo` | Kompaniya, 4 yo'nalish, ruxsatnomalar, sohalar, 14 hudud, FAQ, statik sahifalar (qoralama matn) | Ha, bir marta |
| `--prices` | Kalkulyator uchun NAMUNA narxlar (narx qoidasi yo'q xizmatlarga) | Yo'q: haqiqiy narxlar admin'da |
| `--demo-courses` | NAMUNA kurslar va `DEMO-` kodli guruhlar | Yo'q |
| `--demo` | Yuqoridagi ikkalasi + namuna maqola + `/verify/` ni ko'rish uchun bitta DEMO sertifikat ("Namunaviy Tinglovchi") | **Ishlamaydi** (faqat `DEBUG=True`) |

Qonunchilik hujjatlari va jarimalar seed qilinmaydi: ular lex.uz dan admin orqali kiritiladi.
Reja (PLAN.md) dagi `fixtures/demo.json` o'rniga `seed_demo` ishlatiladi: u modeltranslation maydonlari va kirill (oz)
matnlarini to'g'ri yaratadi, JSON fixture esa model o'zgarganda buziladi.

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

## Sertifikatlar

### Ish tartibi (admin)

1. **O'qitish:** "Kurslar" → "O'quv guruhlari" → guruhni oching.
   - "Excel shablon"ni yuklab oling, to'ldiring, "Excel import" orqali yuklang.
   - Ko'rib chiqish jadvalida xatolar qizil bilan ko'rinadi; bitta xato bo'lsa ham hech narsa yozilmaydi.
   - JShShIR yoki F.I.Sh. + tug'ilgan sana + korxona bo'yicha topilgan odam "mavjud xodim" deb belgilanadi.
   - "Sertifikat berish" imtihondan o'tganlarning hammasiga raqam, QR va PDF yaratadi. "ZIP" esa hammasini bitta arxivda beradi.
2. **Uskuna:** "Tekshiruvlar" → natijasi "yaroqli" yoki "shartli yaroqli" bo'lgan tekshiruvda "Sertifikat berish" tugmasi qoralama ochadi.
3. **Muharrir:** qoralamada hamma matn (F.I.Sh., komissiya a'zolari, soat, sanalar, sarlavhalar) chapdagi formada o'zgaradi.
   - O'ngdagi ko'rinish darhol yangilanadi.
   - "Saqlash va berish" bosilgach matn muzlatiladi, PDF va uning SHA-256 xeshi saqlanadi.
4. **Xato topilsa:** "Tuzatib qayta berish" yangi qoralama ochadi.
   - Yangisi berilganda eskisi "qayta berildi" sababi bilan bekor bo'ladi.
   - Eski QR sahifasi yangi raqamga havola beradi.
5. **Holat:** to'xtatish, qayta faollashtirish va bekor qilish. Sabab majburiy; PDF qayta yaratilmaydi.
   - Berish va bekor qilish faqat "Sertifikat beruvchi" rolida.
6. **Blanka sozlamalari:** "Sertifikat sozlamalari" sahifasi.
   - Raqam formati, standart imzolovchilar va matnlar shu yerda.
   - Gerb, fon, imzo va muhr rasmlari ham shu yerdan yuklanadi.
7. **Hisobot:** "Korxonalar" → korxona → "Hisobot (Excel/CSV)".

Ro'yxatdagi "muddat" filtri 30 kun ichida tugaydigan va muddati o'tgan sertifikatlarni ko'rsatadi.

### Ommaviy tekshirish

- QR ichida `https://{SITE_DOMAIN}/verify/<token>/` turadi.
- Qo'lda tekshirish `/uz/verify/` sahifasida: raqam va familiya (uskunada zavod raqami) birga mos kelishi kerak.
- IP bo'yicha cheklov 10/daqiqa, sahifalar `noindex`.
- Sahifada tug'ilgan sana va hujjat raqamlari hech qachon ko'rsatilmaydi.

### PDF

PDF bitta HTML shablondan (`templates/certificates/pdf/`) chiziladi. Shriftlar (Tinos, Carlito) PDF ichiga joylanadi. Dvigatel `.env`dagi `PDF_ENGINE` bilan tanlanadi:

| Muhit | Sozlama |
|---|---|
| Docker / Linux server (asosiy) | `PDF_ENGINE=weasyprint` (Pango konteynerda bor) |
| Windows, WSL2 | WSL2 ichida loyiha Linux'dagidek ishlaydi: `weasyprint` |
| Windows, venv | `PDF_ENGINE=chrome`, `CHROME_PATH=C:\Program Files\Google\Chrome\Application\chrome.exe` (Edge ham bo'ladi) |
| Windows, MSYS2 | `pacman -S mingw-w64-x86_64-pango`, so'ng `WEASYPRINT_DLL_DIRECTORIES=C:\msys64\mingw64\bin` |

### Yopiq fayllar

PDF'lar va blanka rasmlari `PRIVATE_MEDIA_ROOT` (default `private/`) papkasida turadi.

- Ular URL orqali ochilmaydi.
- Admin ularni login ortida beradi. Tekshirish sahifasida sertifikat rasmi va PDF (faqat amaldagilar uchun) standart holatda ko'rsatiladi; "Sertifikat sozlamalari"da o'chiriladi.
- Bu papka zaxira nusxaga albatta kirishi kerak.

---

## Arizalar va narx kalkulyatori

**Ariza formasi** alohida `/uz/ariza/` sahifasida: saytdagi hamma "Ariza qoldirish" tugmalari shu yerga olib keladi.
Qisqa forma kalkulyator natijasi ostida ham bor. Sahifalar pastida formasiz chaqiriq bloki turadi.
Maydonlar: ism, telefon (`+998` oldindan yozilgan, `+998XXXXXXXXX` ko'rinishida saqlanadi), qiziqish (xizmatlar),
tashkilot, xabar, shaxsiy ma'lumotlarga rozilik (majburiy). Xizmat sahifasidan kelinsa (`/uz/ariza/?xizmat=<slug>`)
qiziqish oldindan tanlanadi; qaysi sahifadan kelgani arizada "Sahifa" maydonida saqlanadi.
Himoya: bot tuzog'i (yashirin maydon), bitta IP'dan cheklov (`LEAD_RATELIMIT`, standart 10 daqiqada 5 ta).
UTM belgilari (`utm_source`...) sessiyada eslab qolinadi va arizaga yoziladi.

**Admin → Arizalar.** Yangi arizani birinchi ochgan xodim uni avtomatik "Ko'rildi" qiladi. Holat o'zgarishlari
va izohlar (muallifi bilan) arizaning o'zida saqlanadi. "Menejer" roli arizalarni to'liq boshqaradi.

**Xabarnoma.** Ariza bazaga saqlangandan keyin Telegram guruhiga va `LEAD_NOTIFY_EMAILS` manzillariga yuboriladi.
Xato bo'lsa ariza baribir saqlanadi: ro'yxatdagi "Xabarnoma" ustuni qizil bo'ladi, sababi arizaning "Xabarnoma"
tabida. Sozlamani tuzatgach: ro'yxatda belgilab → "Xabarnomani qayta yuborish".

Telegram'ni ulash:
1. @BotFather'da bot yarating, tokenni `.env` ga `TELEGRAM_BOT_TOKEN` qilib yozing.
2. Botni xodimlar guruhiga qo'shing va guruhga `/start@<bot_username>` deb yozing.
3. `https://api.telegram.org/bot<TOKEN>/getUpdates` ni oching, `"chat":{"id":-...}` qiymatini `TELEGRAM_CHAT_ID` ga yozing
   (webhook ulangandan keyin `getUpdates` ishlamaydi: guruhda `/id` buyrug'ini yozing).
4. Saytni qayta ishga tushiring (`.env` faqat ishga tushganda o'qiladi).

### Telegram bot (`apps/bot`)

Bitta bot ham xodimlar, ham mijozlar uchun. Kim ekanini chat ID aniqlaydi: `TELEGRAM_CHAT_ID` guruhi va admin'da
"xodim" belgilangan chatlar xodim, qolganlar mijoz. Javoblar chat tilida (uz, oz, ru; `/til`).

- **Mijoz:** sertifikat raqami va familiyani (uskuna uchun zavod raqamini) yozsa, holatini javob qiladi (saytdagi
  qo'lda tekshirish bilan bir xil qoida, daqiqasiga 10 urinish, jurnalda "Telegram bot"). "Telefon raqamni yuborish"
  tugmasi bilan raqam yuborsa, korxona kartasidagi telefon yoki shu raqamdan kelgan ariza bo'yicha korxonaga
  bog'lanadi; topilmasa xodimlar guruhiga xabar keladi va admin → "Telegram obunachilar"da qo'lda bog'lanadi
  (foydalanuvchiga xabar boradi). Telefon bo'yicha korxonaga faqat bitta obunachi avtomatik bog'lanadi
  (korxona band bo'lsa bog'lanmaydi); admin xohlagancha bog'lay oladi (ogohlantirish bilan). Admin paneldagi har
  bog'lash, uzish, o'chirish va "xodim" belgisi xodimlar guruhiga yoziladi (kim o'zgartirdi). Telefoni bo'sh korxonaga bog'lansa, obunachi raqami
  kartaga yoziladi; bog'lash bekor qilinsa yoki obunachi o'chirilsa, faqat bot yozgan raqam o'chadi. `/muddatlar`: korxona sertifikatlari va navbatdagi tekshiruvlar.
- **Xodimlar:** `/holat` (arizalar, 30 kunlik muddatlar, obunachilar), `/id` (chat raqami).
- **Eslatmalar** (kuniga bir marta, 09:00 dan keyin): sertifikat va navbatdagi tekshiruv muddatiga 30, 7 va 1 kun
  qolganda korxona obunachilariga va xodimlar guruhiga (obunachisi yo'q korxonalar "qo'ng'iroq qiling" deb
  belgilanadi). Admin → "Eslatmalar (xodimlar uchun)": SMS balansi, domen, hosting, ruxsatnoma muddati va hokazo,
  takrorlanishi bilan (12 = har yili). Har eslatma bir marta yuboriladi ("Yuborilgan eslatmalar").

Serverda hech narsa qilish shart emas (`apps/bot/autopilot.py`): sayt saytga kelgan so'rovlar paytida, alohida
oqimda, webhook'ni o'zi ulaydi (6 soatda bir tekshiradi; token yoki domen almashsa ham tuzaladi) va har kuni
09:00 dan keyingi birinchi so'rovda eslatmalarni yuboradi. Shart: sayt HTTPS'da, `.env` da `SITE_DOMAIN` haqiqiy
domen, `DEBUG=False`. O'chirish: `BOT_AUTOPILOT=False` (sozlamalarda). Qo'lda tekshirish uchun:

```bash
python manage.py bot_webhook --set     # hoziroq ulash va buyruqlar menyusi
python manage.py bot_webhook           # holat: bot nomi, webhook manzili, oxirgi xato
python manage.py bot_reminders --dry-run   # eslatmalarni yubormasdan ko'rish
```

Webhook manzili `/telegram/webhook/`. Telegram har so'rovda maxfiy kalitni sarlavhada yuboradi
(`TELEGRAM_WEBHOOK_SECRET`, bo'sh bo'lsa `SECRET_KEY`dan hosil qilinadi: `SECRET_KEY` o'zgarsa `--set` ni qayta bajaring).

**Kalkulyator** (`/uz/narx-kalkulyatori/`): Admin → "Kalkulyator: narx qoidalari". Har xizmat uchun bitta qoida:
hisob birligi (uskuna / xodim / ish joyi), bir birlik narxi, eng kam summa, natija oralig'i (±%),
chegirma pog'onalari (masalan 10 tadan −10%) va ko'paytuvchilar (shoshilinch ×1.3, onlayn ×0.8...).
Qoidasi bor xizmat sahifasida "Narxni hisoblash" tugmasi chiqadi. Natija arizaga biriktiriladi (imzolangan, o'zgartirib bo'lmaydi).

---

## Shaxsiy ma'lumotlar, zaxira va muntazam vazifalar

- **Joylashuv:** shaxsiy ma'lumotlar (F.I.Sh., pasport, JShShIR) O'zbekiston hududidagi serverda saqlanishi shart. Bu "Shaxsga doir ma'lumotlar to'g'risida"gi qonun talabi. Bazani va `private/` papkasini xorijiy hostingga qo'ymang.
- **IP xeshlar:** 12 oydan eski jurnallardagi IP xeshlar o'chiriladi:

```bash
# crontab -e (har kuni 03:30)
30 3 * * * cd /srv/barkamol && .venv/bin/python manage.py purge_ip_hashes --settings=config.settings.prod
```

Windows Task Scheduler'da: `python manage.py purge_ip_hashes` har kuni.

- **Kunlik zaxira nusxa** (namuna, Linux):

```bash
#!/bin/sh
# /etc/cron.daily/barkamol-backup
set -e
DAY=$(date +%F)
DEST=/var/backups/barkamol
mkdir -p "$DEST"
pg_dump "$DATABASE_URL" | gzip > "$DEST/db-$DAY.sql.gz"
tar -czf "$DEST/files-$DAY.tar.gz" -C /srv/barkamol media private
find "$DEST" -type f -mtime +30 -delete   # 30 kundan eskisini o'chirish
```

Docker bilan (`docker-compose.prod.yml`) xuddi shu skriptda `pg_dump` va `tar` qatorlari:

```bash
cd /srv/barkamol
docker compose -f docker-compose.prod.yml exec -T db pg_dump -U barkamol barkamol | gzip > "$DEST/db-$DAY.sql.gz"
docker compose -f docker-compose.prod.yml exec -T web tar -czf - -C /app media private > "$DEST/files-$DAY.tar.gz"
```

IP xeshlarni tozalash: `docker compose -f docker-compose.prod.yml exec -T web python manage.py purge_ip_hashes`.

Zaxira nusxani boshqa serverga ham ko'chiring (u ham O'zbekistonda bo'lsin). Kalitlarni (`FIELD_ENCRYPTION_KEY`, `PII_HMAC_KEY`) zaxira bilan bir joyda saqlamang.

---

## SEO

- `/sitemap.xml`: hamma ommaviy sahifalar uchala tilda, `hreflang` bilan (`uz-Latn`, `uz-Cyrl`, `ru`, `x-default` = uz). Sertifikat sahifalari (`/verify/<token>/`) kirmaydi. 1 soat keshlanadi.
- `/robots.txt`: admin, `/panel/` va `/verify/` yopiq. Staging serverda `.env`ga `SEO_ALLOW_INDEXING=False` qo'ying: sayt butunlay yopiladi.
- Har sahifada: `canonical` (faqat `?page=` parametri qoladi), `hreflang` muqobillari, OpenGraph va schema.org JSON-LD
  (Organization, BreadcrumbList; xizmatda Service, kursda Course, maqolada BlogPosting, savol-javobda FAQPage).
- Mutlaq manzillar `SITE_SCHEME://SITE_DOMAIN` dan quriladi: prod'da `SITE_DOMAIN` to'g'ri domen bo'lishi shart.
- Sarlavha va tavsif har obyektning admin'dagi "SEO" bo'limidan, bo'sh bo'lsa nomi va qisqa tavsifidan olinadi.
  OpenGraph rasmi: obyektning "OpenGraph rasmi", keyin uning rasmi/muqovasi, keyin "Sayt sozlamalari"dagi standart rasm.
- Detail sahifa yangi qo'shilsa view kontekstiga `seo_object` bering: shunda hreflang har tildagi slug'ni oladi.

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

- **Dizayn tokenlari:** `frontend/main.css` (`@theme`). Ranglar: paper, ink, accent, signal, line. Holat ranglari: ok, warn, danger.
- **Shrift:** Inter. Manrope'da o'zbek kirill harflari (қ ғ ҳ) va ʻ belgisi yo'q, shuning uchun Inter tanlandi.
- **JS:** htmx va Alpine.js'ning **CSP build**i. Komponentlar `static/js/app.js` da ro'yxatdan o'tadi, shablonlarda inline JS yozilmaydi.
- **Ikonkalar:** Lucide. Kerakli nomlarni `templates/icons/_list.txt` ga yozing, `npm run build` ularni ko'chiradi.
  Shablonda: `{% load ui %}{% icon "phone" "size-5" %}`.
- **Illyustratsiyalar:** `static/illustrations/*.svg`. Manba: [Storyset](https://storyset.com) (izometrik "amico"
  uslubi). Bepul litsenziya sharti: footer'da "Illustrations by Storyset" havolasi turadi, uni olib tashlamang.
  Rasmni almashtirish: `scripts/fetch_illustrations.py` dagi ro'yxatni o'zgartirib, `python scripts\fetch_illustrations.py`
  ni ishga tushiring (binafsha rang logo ko'kiga almashtiriladi, `style=""` atributlari CSP uchun olib tashlanadi).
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

- `tests/test_pages.py`: hamma ommaviy sahifa uchala tilda 200 qaytaradi (`seed_demo --demo` kontenti bilan), noma'lum sahifa 404.
- `tests/test_deploy.py`: Dockerfile, compose, nginx va gunicorn fayllari bir-biriga mosligi.
- Testlarda ratelimit oynasi qotiriladi (`conftest.py`), aks holda daqiqa chegarasida tasodifan yiqilardi.

---

## Bitta faylli demo (ko'rib chiqish uchun)

```powershell
python scripts/build_demo_html.py        # → dist/barkamol-demo.html (~3 MB)
```

Serversiz, internetsiz ochiladigan bitta HTML: hamma sahifalar uchala tilda, CSS, shriftlar va rasmlar ichida.
Skript vaqtinchalik bazada `seed_demo --demo` ni ishga tushiradi (ishchi `db.sqlite3` ga tegmaydi) va saytni test client bilan aylanib chiqadi.
Serverli qismlar brauzerda taqlid qilinadi (`scripts/demo/runtime.js`): ariza (rahmat sahifasi, hech qayerga yuborilmaydi),
kalkulyator (formula `apps/leads/pricing.py` bilan bir xil), sertifikat tekshirish (3 ta namuna: amal qiladi, to'xtatilgan, bekor qilingan),
FAQ va qonunchilik qidiruvi, til almashtirish. Admin va PDF demo'da yo'q.

Saytga yangi sahifa qo'shilsa skriptni qayta ishga tushirish kifoya. Yangi forma yoki HTMX endpoint qo'shilsa,
`runtime.js` dagi `handleSubmit` ga ishlov beruvchi qo'shing.

---

## Loyiha tuzilishi

```
config/settings/   base · dev · prod · test
apps/accounts/     custom User, rollar
apps/core/         sozlamalar, bosh sahifa, admin sayti (unfold + ratelimit)
apps/panel/        /panel/ rezervi
apps/training/     kurslar, o'quv guruhlari, Excel import
apps/registry/     korxonalar, xodimlar (shifrlangan hujjatlar), uskunalar, tekshiruvlar
apps/certificates/ sertifikat, muharrir, PDF, QR, /verify/
apps/services/     xizmatlar      apps/industries/  sohalar        apps/regions/   hududlar
apps/legislation/  qonunchilik    apps/blog/        blog           apps/faq/       savol-javob
apps/clients/      mijozlar       apps/leads/       arizalar, kalkulyator, Telegram/email
templates/         shablonlar, components/, seo/
locale/            uz · oz · ru
scripts/           translit_oz.py, copy-vendor.mjs, draw_illustrations.py
deploy/            entrypoint.sh · gunicorn.conf.py · nginx.conf.example · healthcheck.py
docs/              PLAN.md, ROADMAP.md
```

---

## Serverga o'rnatish (Docker)

Talablar: Linux VPS (2 CPU, 2–4 GB RAM yetadi), Docker va Docker Compose, domen va uning A yozuvi serverga qaratilgan.
Shaxsiy ma'lumotlar (xodimlar, pasport/JShShIR) bor: server **O'zbekiston hududida** joylashgan bo'lishi kerak
(shaxsga doir ma'lumotlar to'g'risidagi qonun, ma'lumotlarni mahalliylashtirish talabi).

1. Kodni serverga oling va `.env` yarating:
   ```bash
   cp .env.example .env
   ```
   To'ldiring: `DEBUG=False`, `SECRET_KEY`, uchta kalit ("Kalitlar"), `ALLOWED_HOSTS=example.uz,www.example.uz`,
   `CSRF_TRUSTED_ORIGINS=https://example.uz`, `SITE_DOMAIN=example.uz`, `SITE_SCHEME=https`, `POSTGRES_PASSWORD`,
   `ADMIN_URL` (taxmin qilinmaydigan), `EMAIL_URL`, Telegram. `DATABASE_URL` va `CACHE_URL` compose faylida beriladi.
2. nginx: `cp deploy/nginx.conf.example deploy/nginx.conf`, ichida `example.uz` ni domeningizga almashtiring.
3. HTTPS sertifikati (certbot, birinchi marta):
   ```bash
   mkdir -p deploy/certs deploy/certbot
   docker run --rm -p 80:80 -v "$PWD/deploy/certs-le:/etc/letsencrypt" certbot/certbot certonly --standalone -d example.uz -d www.example.uz
   cp deploy/certs-le/live/example.uz/fullchain.pem deploy/certs-le/live/example.uz/privkey.pem deploy/certs/
   ```
   Yangilash (cron, oyiga bir marta): `certbot renew --webroot -w deploy/certbot`, keyin fayllarni nusxalab `nginx -s reload`.
4. Ishga tushirish:
   ```bash
   docker compose -f docker-compose.prod.yml up -d --build
   docker compose -f docker-compose.prod.yml exec web python manage.py createsuperuser
   docker compose -f docker-compose.prod.yml exec web python manage.py seed_demo   # faqat birinchi marta
   ```
5. Tekshirish: `https://example.uz/healthz/` → `ok`, `https://example.uz/robots.txt`, `/sitemap.xml`,
   admin'da bitta sinov sertifikati berib PDF va QR'ni ko'ring.

Yangilash: `git pull && docker compose -f docker-compose.prod.yml up -d --build` (migratsiyalar konteyner ishga tushganda
o'zi bajariladi; `RUN_MIGRATIONS=0` bilan o'chiriladi).

Prod konteyner: gunicorn (`deploy/gunicorn.conf.py`, `GUNICORN_WORKERS` bilan sozlanadi), `app` foydalanuvchisi (root emas),
statik fayllar whitenoise orqali (yig'ish paytida `collectstatic`), CSS Docker ichida Node bilan qayta yig'iladi.
nginx ochiq `media/` ni o'zi beradi. `private/` (sertifikat PDF'lari, import fayllari) nginx'ga ulanmagan: ular faqat
Django orqali, huquq tekshirilib beriladi. Zaxira nusxa: "Shaxsiy ma'lumotlar, zaxira va muntazam vazifalar" bo'limi.

Staging (sinov) serverda `.env`ga `SEO_ALLOW_INDEXING=False` qo'ying: sayt qidiruv tizimlaridan yopiladi.

## Oddiy hostingga o'rnatish (Docker'siz, SQLite)

Docker, Redis va PostgreSQL 14+ bo'lmagan hosting uchun (cPanel "Python App", Passenger).
Talablar: Python 3.12+, WeasyPrint uchun Pango (hostingda bor-yo'qligini tekshiring), O'zbekiston hududi.
Node.js va gettext kerak emas: `static/css/main.css`, `static/js/vendor/` va `.mo` fayllar git'da bor.

1. `.env` ([.env.example](.env.example) dan), Docker'dagidan farqlari:
   ```
   DATABASE_URL=sqlite:////home/<user>/data/db.sqlite3   # public_html dan TASHQARIDA
   CACHE_URL=                                            # bo'sh: bazadagi kesh (Redis'siz)
   RATELIMIT_IP_META_KEY=REMOTE_ADDR                     # nginx yo'q
   SERVE_MEDIA=True                                      # /media/ ni Django beradi
   ```
   SQLite avtomatik WAL rejimida ishlaydi: kimdir yozayotganda boshqalar o'qishda davom etadi.
2. Python ilovasi: kirish fayli `config/wsgi.py` (`application`), sozlama `config.settings.prod`.
3. Birinchi marta (virtual muhitda, loyiha papkasida):
   ```bash
   pip install -r requirements/prod.txt
   python manage.py migrate
   python manage.py createcachetable
   python manage.py collectstatic --noinput
   python manage.py createsuperuser
   python manage.py seed_demo
   ```
4. Yangilash: `git pull`, keyin `migrate` va `collectstatic`, so'ng ilovani qayta ishga tushirish
   (cPanel'da "Restart" yoki `touch tmp/restart.txt`).
5. Cron (cPanel → Cron Jobs), har kuni:
   ```bash
   cd /home/<user>/<loyiha> && <venv>/bin/python manage.py backup_db --dest /home/<user>/backups --with-files
   cd /home/<user>/<loyiha> && <venv>/bin/python manage.py purge_ip_hashes
   ```
   `backup_db` ishlab turgan bazadan ham butun nusxa oladi (faylni oddiy nusxalash yozish paytida buzilgan nusxa
   beradi), 30 kundan eskisini o'chiradi (`--keep`). Tiklash: `gunzip` qilib, `db.sqlite3` o'rniga qo'yish.
6. Tekshirish: `/healthz/`, bitta sinov sertifikati (PDF va QR), admin'da yuklangan logotip ko'rinishi.

Xodimlar ko'payib sayt sekinlashsa, VPS va yuqoridagi Docker yo'liga o'tiladi (`dumpdata`/`loaddata` bilan).
