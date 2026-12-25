# Saytdan foydalanish qo'llanmasi

Bu qo'llanma **MAGRUR TEX NAZORAT** sayti bilan ishlaydigan xodimlar uchun: saytga kiruvchi mijoz nimani
ko'radi, boshqaruv panelida (admin) qanday ishlanadi, sertifikat qanday beriladi va tekshiriladi.

> Skrinshotlar namunaviy (demo) ma'lumotlar bilan olingan. Sizning saytingizda nomlar, raqamlar va
> sanalar boshqacha bo'ladi, tugmalar va bo'limlar esa xuddi shunday.

## Mundarija

1. [Sayt: mijoz nimani ko'radi](#1-sayt-mijoz-nimani-koradi)
2. [Boshqaruv paneliga kirish](#2-boshqaruv-paneliga-kirish)
3. [Sayt sozlamalari va matnlar (3 tilda)](#3-sayt-sozlamalari-va-matnlar-3-tilda)
4. [O'qitish: kurslar, guruhlar, Excel import](#4-oqitish-kurslar-guruhlar-excel-import)
5. [O'quv sertifikatini berish](#5-oquv-sertifikatini-berish)
6. [Uskuna sertifikatini berish (texnik ko'rik)](#6-uskuna-sertifikatini-berish-texnik-korik)
7. [Sertifikatlar ro'yxati, holat, qayta berish](#7-sertifikatlar-royxati-holat-qayta-berish)
8. [Sertifikat sozlamalari (raqam, blanka matnlari)](#8-sertifikat-sozlamalari-raqam-blanka-matnlari)
9. [Arizalar va kalkulyator narxlari](#9-arizalar-va-kalkulyator-narxlari)
10. [Korxonalar va hisobot](#10-korxonalar-va-hisobot)
11. [Tekshirish jurnali](#11-tekshirish-jurnali)
12. [Blog, qonunchilik, savol-javob va boshqa kontent](#12-blog-qonunchilik-savol-javob-va-boshqa-kontent)
13. [Foydalanuvchilar va rollar](#13-foydalanuvchilar-va-rollar)
14. [Ko'p so'raladigan savollar](#14-kop-soraladigan-savollar)

---

## 1. Sayt: mijoz nimani ko'radi

### Bosh sahifa

![Bosh sahifa](qollanma/01-bosh-sahifa.webp)

Yuqorida menyu bor: **Xizmatlar, O'quv kurslari, Qonunchilik, Blog, Kompaniya, Kontaktlar**. O'ng tomonda
til tugmasi (**UZ**): o'zbekcha lotin, Ўзбекча (kirill) va Русский. Yonidagi QR tugmasi sertifikatni
tekshirish sahifasini ochadi, **Ariza qoldirish** esa ariza formasiga olib boradi. Tilni almashtirsangiz, sayt o'sha sahifaning
boshqa tildagi nusxasini ochadi.

Bosh sahifada xizmatlar, sohalar, mijozlar fikrlari, ish tartibi va ariza formasi bor. Bu yerdagi matnlarning
hammasi boshqaruv panelidan o'zgartiriladi ([3-bo'lim](#3-sayt-sozlamalari-va-matnlar-3-tilda)).

### Xizmat sahifasi

![Xizmat sahifasi](qollanma/02-xizmat-sahifasi.webp)

Har bir xizmatning alohida sahifasi bor: tavsif, ish bosqichlari, kerakli hujjatlar, qonunchilik asosi va
savol-javoblar. Sahifa oxirida shu xizmat uchun ariza formasi turadi.

### Narx kalkulyatori

![Kalkulyator](qollanma/03-kalkulyator.webp)

Mijoz xizmatni, sonini (uskuna, xodim yoki ish joyi) va qo'shimcha shartlarni tanlaydi. Kalkulyator taxminiy
narxni "dan–gacha" oraliqda ko'rsatadi. Narxlar boshqaruv panelida sozlanadi
([9-bo'lim](#9-arizalar-va-kalkulyator-narxlari)). Narx qoidasi yo'q xizmat kalkulyatorda chiqmaydi.

### Ariza qoldirish

![Ariza formasi](qollanma/04-ariza.webp)

Mijoz ismi, telefoni va qiziqqan xizmatni yozib **Ariza yuborish**ni bosadi. Ariza darhol boshqaruv panelidagi
**Arizalar** bo'limiga tushadi. Telegram yoki email sozlangan bo'lsa, xabar u yerga ham keladi.

Formani spam'dan himoyalash bor: bir manzildan juda ko'p ariza kelsa, sayt vaqtincha "keyinroq urinib
ko'ring" deydi.

### Sertifikatni tekshirish

![Sertifikat tekshirish](qollanma/05-sertifikat-tekshirish.webp)

Har bir sertifikatda QR-kod bor. Uni telefon kamerasi bilan skanerlasangiz, saytdagi tekshirish sahifasi
ochiladi. Yoki bosh sahifadagi **Sertifikatni tekshirish** tugmasi (yoki menyudagi QR tugma) orqali raqamni qo'lda
kiritish mumkin.

![Sertifikat holati](qollanma/06-sertifikat-holati.webp)

Tekshiruvchi ko'radigan narsalar:

- sertifikat **amal qiladimi**, to'xtatilganmi, bekor qilinganmi yoki muddati o'tganmi;
- **sertifikatning o'zi** (rasm ko'rinishida) va **Yuklab olish (PDF)**, **PDF'ni ochish** tugmalari.
  Bekor qilingan yoki to'xtatilgan sertifikatda rasm va PDF chiqmaydi;
- egasi, kurs yoki uskuna, berilgan sana va amal qilish muddati.

Shaxsiy ma'lumotlar (pasport, JShShIR) bu sahifada **hech qachon** ko'rsatilmaydi. Sertifikat qayta berilgan
bo'lsa, eskisining sahifasida **Yangi sertifikatni ko'rish** havolasi chiqadi.

### Telefonda

<p>
<img src="qollanma/07-telefon.webp" alt="Telefonda bosh sahifa" width="300">
<img src="qollanma/08-telefon-menyu.webp" alt="Telefonda menyu" width="300">
</p>

Telefonda menyu ☰ tugmasi orqali ochiladi. Hamma sahifalar telefon ekraniga moslashgan.

---

## 2. Boshqaruv paneliga kirish

Manzil: **`https://<sayt-manzili>/boshqaruv/`** (kompyuterda ishga tushirilganda `http://127.0.0.1:8000/boshqaruv/`).

![Kirish](qollanma/10-admin-kirish.webp)

Login va parolni kiriting. Parolni bilmasangiz yoki unutsangiz, administrator uni
**Foydalanuvchilar va rollar → Foydalanuvchilar** bo'limida yangilaydi.

![Boshqaruv paneli](qollanma/11-admin-bosh-sahifa.webp)

Bosh sahifada yuqorida raqamlar turadi: yangi arizalar, faol sertifikatlar, shu oy berilganlar va oxirgi 30 kundagi
tekshirishlar. Raqamni bossangiz, o'sha ro'yxat ochiladi. Pastda har bir bo'lim kartochka ko'rinishida, qisqa
izohi bilan berilgan. Eng pastda oxirgi arizalar va oxirgi berilgan sertifikatlar chiqadi (sertifikat yonidagi
**PDF** uni darhol yuklab beradi).

Chap menyu ish bo'yicha guruhlangan:

| Menyu guruhi | Ichida |
|---|---|
| **Arizalar va mijozlar** | arizalar, korxonalar, xodimlar (tinglovchilar), kalkulyator narxlari |
| **O'qitish va sertifikatlar** | o'quv guruhlari, sertifikatlar, kurslar, o'qish natijalari, tekshirishlar jurnali, sertifikat blankasi |
| **Tekshiruvlar va uskunalar** | texnik tekshiruvlar, uskunalar, uskuna turlari |
| **Sayt sahifalari** | xizmatlar, sohalar, bosh sahifa bloklari, sahifalar, ruxsat hujjatlari, mijozlar |
| **Blog, qonunchilik, savollar** | maqolalar, me'yoriy hujjatlar, jarimalar, savol-javob |
| **Sozlamalar** | sayt sozlamalari, foydalanuvchilar, rollar |

Har kim faqat o'z huquqi yetadigan bo'limlarni ko'radi.
| **Xizmatlar, Sohalar, Blog, Qonunchilik, Savol-javob, Hududlar, Mijozlar** | saytdagi kontent |
| **Foydalanuvchilar va rollar** | xodimlarning login-parollari va huquqlari |

Yuqoridagi qidiruv maydoni (**Search apps and models**, `Ctrl+K`) bo'lim nomi bo'yicha tez topadi.
Sidebar'ni ▯ tugmasi bilan yig'ish va ochish mumkin.

> **Nega ba'zi tugmalar inglizcha?** "Save and continue editing", "Save and add another", "History",
> "Groups", "Filters", "Type to search" yozuvlari Django tizimining o'zidan keladi va uning o'zbekcha
> tarjimasi to'liq emas. Ma'nosi:
> **Save and continue editing** = saqlash va shu sahifada qolish,
> **Save and add another** = saqlash va yana yangisini qo'shish,
> **History** = o'zgarishlar tarixi,
> **Filters** = saralash,
> **Type to search** = qidirish.

---

## 3. Sayt sozlamalari va matnlar (3 tilda)

**Sayt → Sayt sozlamalari**

![Sayt sozlamalari](qollanma/12-sayt-sozlamalari.webp)

Kompaniya nomi, telefonlar, manzil, email, ish vaqti, ijtimoiy tarmoqlar va xarita shu yerda.
Bu ma'lumot saytning hamma sahifasida (sarlavha, pastki qism, aloqa sahifasi) va sertifikat blankasida
ishlatiladi.

### Uch tilda yozish

Matn maydonlari tepasida **UZ / OZ / RU** tugmalari bor:

- **UZ**: o'zbekcha lotin;
- **OZ**: o'zbekcha kirill (Ўзбекча);
- **RU**: ruscha.

Har tilni alohida to'ldiring. Kirill yoki rus maydoni bo'sh qolsa, sayt o'sha tilda lotin matnini ko'rsatadi.

### Xizmatni tahrirlash

**Xizmatlar → Xizmatlar → (xizmat nomi)**

![Xizmatni tahrirlash](qollanma/13-xizmatni-tahrirlash.webp)

Yuqoridagi yorliqlar (tab):

- **General**: nomi, qisqa tavsifi, matni, rasmi va SEO maydonlari;
- **Ish bosqichlari**, **Kerakli hujjatlar**, **Qonunchilik asosi**, **Savol-javoblar**: sahifadagi
  tegishli bloklar. Qator qo'shish uchun pastdagi "qo'shish" tugmasidan foydalaning.

O'zgartirishdan keyin **Saqlash**ni bosing. **Saytda ko'rish** tugmasi sahifani saytda ochib beradi.

**Faol** belgisi olib tashlangan xizmat saytda ko'rinmaydi, lekin o'chib ketmaydi. Biror narsani vaqtincha
yashirish uchun o'chirish o'rniga shundan foydalaning.

---

## 4. O'qitish: kurslar, guruhlar, Excel import

### Kurslar

**O'qitish → Kurslar**

![Kurslar](qollanma/14-kurslar.webp)

Kurs: nomi, soati, narxi, toifasi va sertifikat amal qilish muddati. Kurs saytdagi **O'quv kurslari** sahifasida
chiqadi.

### O'quv guruhi

**O'qitish → O'quv guruhlari → + (yangi)**

![O'quv guruhi](qollanma/15-oquv-guruhi.webp)

1. **Kurs**ni tanlang va **Guruh kodi**ni yozing (masalan `MM-2026-07`).
2. **Boshlanishi**, **Tugashi**, **Holati** va **Format**ni kiriting.
3. **O'rinlar soni**ni kiriting. Saytdagi jadvalda bo'sh o'rinlar ko'rinadi.
4. **Saqlash**.

Guruh sahifasining yuqorisidagi tugmalar:

| Tugma | Nima qiladi |
|---|---|
| **Tinglovchi qo'shish** | bitta tinglovchini qo'lda qo'shadi: xodim kartasi va korxona shu yerda o'zi yaratiladi |
| **Excel shablon** | tinglovchilar ro'yxati uchun bo'sh Excel faylni yuklab beradi |
| **Excel import** | to'ldirilgan Excel faylni guruhga yuklaydi |
| **O'tganlarga sertifikat berish** | imtihondan o'tganlarga birdaniga sertifikat beradi ([5-bo'lim](#5-oquv-sertifikatini-berish)) |
| **Hammasi bitta PDF** | guruhning hamma sertifikatlarini raqam tartibida bitta PDF faylda yuklab beradi (chop etishga qulay) |
| **PDF'lar (ZIP)** | o'sha sertifikatlarni alohida PDF fayllar qilib, bitta ZIP arxivda yuklab beradi |

**O'qish natijalari** yorlig'ida har bir tinglovchining bali va "o'tdi / o'tmadi" belgisi bor. Ularni shu
yerda qo'lda ham o'zgartirish mumkin.

**Korxona va lavozim bir marta kiritiladi.** Ular xodim kartasida saqlanadi va sertifikatga o'zi tushadi.
"Sertifikatga tushadi" ustunida aynan nima yozilishi ko'rinib turadi. "Korxona (boshqa bo'lsa)" va
"Lavozimi (boshqa bo'lsa)" ustunlari bo'sh qoladi; faqat shu o'qishda xodim boshqa korxonadan yoki boshqa
lavozimda bo'lsa to'ldiriladi. Bo'sh maydonda kartadagi qiymat och rangda ko'rinadi.

Xuddi shunday, guruhning **Sertifikatdagi imzolar** maydonlari bo'sh qolsa blanka sozlamasidagi imzolar
olinadi (ular maydonda och rangda ko'rinadi). Faqat shu guruhda imzo boshqacha bo'lsa yozing.

### Bitta tinglovchini qo'shish

Guruh sahifasida **Tinglovchi qo'shish**ni bosing. F.I.Sh., korxona (ro'yxatdan tanlang yoki yangi nom
yozing), lavozim va natijani kiriting. **Qo'shish va yana qo'shish** bosilsa, korxona, lavozim va natija
keyingi tinglovchi uchun eslab qolinadi: bir korxonadan bir nechta odamni tez kiritish mumkin.
Xodimlar bo'limiga alohida kirish shart emas.

### Excel orqali tinglovchilarni yuklash

![Excel import](qollanma/16-excel-import.webp)

1. **Excel shablon**ni bosib, faylni yuklab oling.
2. Har bir tinglovchini bitta qatorga yozing. Ustunlar:
   - **Familiya\***, **Ism\***, **Korxona nomi\*** (majburiy);
   - Otasining ismi, Tug'ilgan sana (`kk.oo.yyyy`), Lavozimi, Korxona STIR;
   - JShShIR (14 raqam), Pasport, Imtihon bali, Imtihondan o'tdi (`ha` / `yo'q`).
3. **Excel import**ni bosing, faylni tanlang va yuklang.
4. Xatolik bo'lsa (masalan JShShIR 14 raqam emas), dastur qaysi qatorda nima xato ekanini ko'rsatadi.
   To'g'rilab, qayta yuklang. Bir odamni ikki marta yuklasangiz, u qayta qo'shilmaydi.

Pasport va JShShIR bazada **shifrlangan** holda saqlanadi. Ularni faqat huquqi bor xodim ko'radi.

---

## 5. O'quv sertifikatini berish

Guruh sahifasida **O'tganlarga sertifikat berish** tugmasini bosing.

![O'tganlarga sertifikat berish](qollanma/17-otganlarga-sertifikat.webp)

Ro'yxatda imtihondan **o'tgan** va hali sertifikat olmagan tinglovchilar ko'rinadi. **Sertifikatlarni berish**
tugmasini bosing. Har biriga avtomatik ravishda raqam, QR-kod va PDF yaratiladi.

Imtihondan o'tmaganlarga sertifikat berilmaydi. Natijani o'zgartirish kerak bo'lsa, avval
**O'qish natijalari** yorlig'ida "o'tdi" belgisini qo'ying.

Berilgan sertifikatlar **Sertifikatlar → Sertifikatlar** ro'yxatida chiqadi. Hammasini birdaniga yuklab olish
uchun guruh sahifasidagi **Hammasi bitta PDF** tugmasini bosing.

---

## 6. Uskuna sertifikatini berish (texnik ko'rik)

Uskuna sertifikati texnik tekshiruv natijasida beriladi. Tartib:

1. **Reyestr → Korxonalar (mijozlar)**: korxona yo'q bo'lsa qo'shing.
2. **Reyestr → Uskunalar**: uskunani qo'shing (nomi, turi, zavod raqami, o'rnatilgan joyi).
3. **Reyestr → Tekshiruvlar → +**: tekshiruvni kiriting.

![Tekshiruv](qollanma/23-tekshiruv.webp)

Tekshiruvda **Uskuna**, **Tekshiruv sanasi**, **Inspektor**, **Turi** (navbatdagi, navbatdan tashqari...) va
**Natija**ni tanlang. Natija "Shartli yaroqli" bo'lsa, **Shartlar** maydoni majburiy. Dalolatnoma va rasmlarni
ilova qilish mumkin. Keyin **Saqlash**ni bosing.

4. Tekshiruv sahifasining yuqorisida **Sertifikat berish** tugmasini bosing. Sertifikat muharriri ochiladi.

### Sertifikat muharriri

![Sertifikat muharriri](qollanma/19-sertifikat-muharriri.webp)

Chap tomonda maydonlar, o'ng tomonda sertifikatning **haqiqiy ko'rinishi**. Maydonni o'zgartirsangiz,
o'ngdagi ko'rinish darhol yangilanadi. Ustida "QORALAMA" yozuvi turadi: bu hali berilmagan degani.

- Maydonlar tekshiruv va uskuna ma'lumotlaridan avtomatik to'ldiriladi. Kerak bo'lsa tuzating.
- Hammasi to'g'ri bo'lsa, **Saqlash va berish**ni bosing. Shu paytda raqam, QR-kod va PDF yaratiladi.
- Berilgandan keyin matnni o'zgartirib bo'lmaydi. Xato topilsa, **Tuzatib qayta berish**dan foydalaning
  ([7-bo'lim](#7-sertifikatlar-royxati-holat-qayta-berish)).

Qoralamani saqlab, keyinroq davom ettirish mumkin. U ro'yxatda "qoralama" deb turadi va saytda
tekshirib bo'lmaydi.

---

## 7. Sertifikatlar ro'yxati, holat, qayta berish

**Sertifikatlar → Sertifikatlar**

![Sertifikatlar ro'yxati](qollanma/18-sertifikatlar-royxati.webp)

- **Qidirish** (Type to search): raqam, egasining ismi, zavod raqami yoki korxona bo'yicha.
- **Filters**: holat, turi (o'quv yoki uskuna) va amal qilish holati bo'yicha saralash.
- Yuqoridagi yillar (2026, 2027) berilgan sana bo'yicha saralaydi.
- Har bir qatordagi **Yuklab olish** o'sha sertifikat PDF'ini yuklaydi.
- Bir nechtasini katakcha bilan belgilang (eng yuqoridagi katakcha hammasini belgilaydi). Pastda chiqqan
  amallar menyusidan **Bitta PDF qilib yuklash**ni tanlab, **Run** tugmasini bosing: belgilanganlar raqam
  tartibida bitta PDF faylga yig'ilib yuklanadi. Alohida fayllar kerak bo'lsa, **Alohida PDF fayllar (ZIP)**ni
  tanlang.

Holatlar:

| Holat | Ma'nosi | Saytda tekshirganda |
|---|---|---|
| **Qoralama** | hali berilmagan | topilmaydi |
| **Amal qiladi** | yaroqli | ✅ amal qiladi |
| **To'xtatilgan** | vaqtincha to'xtatilgan | ⚠️ to'xtatilgan, sababi bilan |
| **Bekor qilingan** | butunlay bekor | ❌ bekor qilingan |
| (muddati o'tgan) | amal qilish muddati tugagan | ⌛ muddati o'tgan |

### Berilgan sertifikat sahifasi

![Berilgan sertifikat](qollanma/20-berilgan-sertifikat.webp)

Chap tomonda reestr raqami, egasi, sanalar, saytda necha marta tekshirilgani, tekshirish havolasi va
SHA-256 (PDF soxta emasligini tasdiqlovchi barmoq izi). O'ng tomonda sertifikatning o'zi.

- **PDF yuklab olish**: chop etish uchun.
- **Tuzatib qayta berish**: xato topilsa, muharrir ochiladi. Yangi sertifikat beriladi, eskisi avtomatik
  "Bekor qilingan" bo'ladi va saytda yangisiga ishora qiladi.
- **Blankadan yangilash** (**Sertifikat blankasi** sahifasining o'ng yuqorisida): blanka matnini (masalan,
  tasdiqnoma qatorini) o'zgartirgandan keyin bosing. Qaysi sertifikatlar yangilanishi ro'yxatda chiqadi,
  **Hammasini yangilash** bosilganda ulardagi blanka matnlari yangilanadi va PDF qayta yaratiladi.
  **Raqam va QR kod o'zgarmaydi**, egasining ismi, sanalar va imzolovchilar ham o'zgarmaydi. Bekor
  qilingan sertifikatlarga tegilmaydi. Har bir yangilash holat tarixiga yoziladi.
- **Holatni o'zgartirish**: **Yangi holat**ni tanlang, **Sabab**ni yozing (to'xtatish va bekor qilishda
  majburiy) va **Qo'llash**ni bosing. To'xtatilganni qayta "Amal qiladi"ga qaytarish mumkin, bekor qilinganni
  esa yo'q.
- **Holat tarixi**: kim, qachon va qaysi holatdan qaysiga o'tkazgani.

Berilgan sertifikatni o'chirib bo'lmaydi. Bu ataylab qilingan: QR-kodi tarqalgan hujjat izsiz yo'qolmasligi
kerak. Uning o'rniga "Bekor qilingan" holatiga o'tkazing.

---

## 8. Sertifikat sozlamalari (raqam, blanka matnlari)

**Sertifikatlar → Sertifikat sozlamalari**

![Sertifikat sozlamalari](qollanma/22-sertifikat-sozlamalari.webp)

**Raqamlash**:

- **Raqam formati**: `{seq:05d}` yozilsa raqam `00412` ko'rinishida chiqadi; `{prefix}-{year}-{seq:06d}` yozilsa
  `OQ-2026-000412` ko'rinishida.
- **Prefiks**: o'quv sertifikati uchun (masalan `OQ`) va uskuna sertifikati uchun (masalan `TX`) alohida.

**Blanka matnlari**: ta'lim muassasasi nomi, litsenziya matni, yuqori qator ("O'ZBEKISTON RESPUBLIKASI"),
sarlavha, o'quv rejasi jumlasi (`{hours}` o'rniga kurs soati qo'yiladi), huquqiy asos, pastki qator (manzil,
telefon); komissiya raisi, muassasa rahbari va davlat inspektorining lavozimi va F.I.Sh.

**Rasmlar va ko'rinish**: gerb, blanka foni (bo'sh bo'lsa standart naqshli ramka chiziladi), imzo va muhr
rasmlari, sahifa (A4 tik yoki yotiq).

**Tekshirish sahifasi**: ismni qisqartirib ko'rsatish; sertifikatning o'zini (rasm) va PDF yuklab olishni
ko'rsatish (standart holatda yoqilgan, o'chirsangiz faqat holat va ma'lumotlar qoladi).

O'zgartirish faqat **bundan keyin beriladigan** sertifikatlarga ta'sir qiladi. Avval berilganlari o'zgarmaydi.

---

## 9. Arizalar va kalkulyator narxlari

### Arizalar

**Arizalar → Arizalar**

![Arizalar](qollanma/24-arizalar.webp)

Saytdan kelgan har bir ariza shu yerda. **Xabarnoma** ustuni Telegram yoki emailga xabar ketgan-ketmaganini
ko'rsatadi (❌ bo'lsa, xabar yuborish sozlanmagan yoki xato bo'lgan).

![Ariza tafsiloti](qollanma/25-ariza-tafsiloti.webp)

Arizani ochib, uning **Holat**ini o'zgartirib boring:

**Yangi → Ko'rildi → Bog'lanildi → Taklif yuborildi → Shartnoma** (yoki **Rad etildi**).

**Mas'ul xodim** maydonida kim shug'ullanayotganini belgilang, pastdagi **Izohlar**ga suhbat natijasini yozing.
Holat o'zgarishlari tarixi avtomatik saqlanadi. Ariza qaysi sahifadan kelgani va reklama belgilari
(`utm_source`, `utm_campaign`...) ham yoziladi. Kalkulyatordan kelgan arizada hisob-kitob ham ko'rinadi.

### Kalkulyator narxlari

**Arizalar → Kalkulyator: narx qoidalari**

![Narx qoidasi](qollanma/26-kalkulyator-narxi.webp)

Har xizmat uchun bitta qoida yoziladi:

- **Hisob birligi**: uskuna, xodim yoki ish joyi;
- **Bir birlik narxi** va **Eng kam summa** (hisob undan kam chiqsa, shu summa olinadi);
- **Oraliq (±%)**: natija "dan–gacha" ko'rinishida chiqadi;
- **Eng ko'p soni**: undan ko'p kiritilsa, kalkulyator "alohida kelishiladi" deydi.

Qo'shimcha yorliqlar:

- **Chegirma pog'onalari**: soni ko'p bo'lsa chegirma (masalan 10 tadan ko'p bo'lsa −5%);
- **Ko'paytuvchilar**: narxni oshiruvchi yoki kamaytiruvchi omillar (bir nechtasini tanlash mumkin), uskuna
  turi (bittasi) va format (bittasi).

**Faol** belgisi olib tashlansa, xizmat kalkulyatordan yo'qoladi.

### Telegram bot

Bot: **@magrurtexnazoratbot**. Saytdan kelgan arizalar va muddat eslatmalari xodimlar guruhiga tushadi.
Guruhda `/holat` deb yozsangiz, qisqa hisobot keladi: bugungi arizalar, 30 kun ichida tugaydigan sertifikatlar
va tekshiruvlar, bot obunachilari.

Mijoz botda nima qila oladi:

- sertifikat raqami va familiyani (uskuna uchun zavod raqamini) yozib, sertifikatni tekshiradi;
- **Telefon raqamni yuborish** tugmasini bosadi. Raqam korxona kartasidagi telefonga mos kelsa, bot uni o'sha
  korxonaga o'zi bog'laydi. Shundan keyin korxonaning sertifikat va tekshiruv muddatlari tugashidan 30, 7 va 1 kun
  oldin mijozga eslatma boradi.

**Telegram bot → Telegram obunachilar.** Raqami topilmagan mijoz haqida guruhga xabar keladi. Uni ochib,
**Korxonalar** maydonida korxonani tanlang va saqlang: mijozga "korxonaga bog'landingiz" degan xabar boradi.
O'z xodimingizga **Xodim** belgisini qo'ysangiz, `/holat` uning shaxsiy chatida ham ishlaydi va eslatmalar
unga ham keladi.

**Telegram bot → Eslatmalar (xodimlar uchun).** O'zingizga eslatma: SMS balansini to'ldirish, domen yoki hosting
to'lovi, ruxsatnoma muddati. **Muddat** va **har necha oyda takrorlanadi** (12 = har yili, 0 = bir marta) ni yozing.
Muddatga 30, 7 va 1 kun qolganda xodimlar guruhiga xabar keladi.

Eslatmalarda botga obuna bo'lmagan korxonalar "botda obunachi yo'q, qo'ng'iroq qiling" deb belgilanadi.

---

## 10. Korxonalar va hisobot

**Reyestr → Korxonalar (mijozlar) → (korxona)**

![Korxona](qollanma/27-korxona.webp)

Yuqoridagi **Hisobot (Excel)** va **Hisobot (CSV)** tugmalari korxona bo'yicha hisobot beradi: uning
uskunalari, oxirgi tekshiruv, berilgan sertifikatlar va **keyingi tekshiruv sanasi**. Mijozga yuborish yoki
rejalashtirish uchun qulay.

---

## 11. Tekshirish jurnali

**Sertifikatlar → Tekshirishlar jurnali**

![Tekshirish jurnali](qollanma/28-tekshirish-jurnali.webp)

Saytda har bir sertifikat tekshirilganda bu yerga yoziladi: qachon, qaysi sertifikat, qanday usulda
(QR, qo'lda yoki PDF) va qaysi qurilmadan (telefon, kompyuter, bot). Soxta sertifikatni tekshirishga
urinishlar ham ko'rinadi. Jurnalni faqat o'qish mumkin, tahrirlab bo'lmaydi.

---

## 12. Blog, qonunchilik, savol-javob va boshqa kontent

### Maqola

**Blog → Maqolalar → +**

![Maqola](qollanma/29-maqola.webp)

Sarlavha, qisqa tavsif, matn (3 tilda), muqova rasmi, bo'lim va teglar kiriting.
**Holat**i "Chop etilgan" bo'lmagunicha va chop etish sanasi kelmagunicha maqola saytda ko'rinmaydi.
Shu tarzda maqolani oldindan tayyorlab, kelajakdagi sanaga qo'yish mumkin.

### Qonunchilik hujjati

**Qonunchilik → Me'yoriy hujjatlar → +**

![Qonunchilik hujjati](qollanma/30-qonunchilik-hujjati.webp)

Hujjat nomi, turi (qonun, qaror, standart...), raqami, sanasi, rasmiy manbaga havola (lex.uz) va PDF fayl.
Saytdagi **Qonunchilik** sahifasida tur va kalit so'z bo'yicha qidirish mumkin.

### Boshqa bo'limlar

| Bo'lim | Saytda qayerda chiqadi |
|---|---|
| **Savol-javob** | "Savol-javob" sahifasi va xizmat sahifalari |
| **Sohalar** | bosh sahifadagi "sohalar" bloki |
| **Hududlar** | "Hududlar" sahifasi (viloyatlar bo'yicha xizmat) |
| **Mijozlar → Mijozlar logotiplari / Mijozlar fikrlari** | "Mijozlar" sahifasi va bosh sahifadagi fikrlar |
| **Sayt → Bosh sahifa bloklari, Kartochkalar, Ruxsat hujjatlari, Sahifalar** | bosh sahifa bo'limlari, litsenziyalar, "Kompaniya haqida" kabi sahifalar |

Hammasida bir xil qoida amal qiladi: uch tilda yozing, **Faol** belgisi saytda ko'rinishini boshqaradi,
**Tartib** raqami ro'yxatdagi o'rnini belgilaydi (kichik raqam oldinda).

---

## 13. Foydalanuvchilar va rollar

**Foydalanuvchilar va rollar → Foydalanuvchilar → +**

Har bir xodimga alohida login bering va unga **rol** (Groups) biriktiring. Bitta umumiy parol ishlatmang.

| Rol | Nima qila oladi |
|---|---|
| **Admin** | hamma narsa |
| **Menejer** | arizalar bilan ishlaydi; reestr, sertifikat, kurs va xizmatlarni faqat ko'radi |
| **Kontent muharriri** | sayt matnlari, xizmatlar, kurslar, blog, qonunchilik, FAQ, hududlar, mijozlar |
| **Sertifikat beruvchi** | reestr va sertifikatlar: berish, to'xtatish, bekor qilish |
| **Inspektor** | uskuna va tekshiruv kiritadi, sertifikat bera olmaydi |

Xodim boshqaruv paneliga kira olishi uchun foydalanuvchida **staff** (xodim maqomi) belgisi yoqilgan bo'lishi
kerak.
Ishdan ketgan xodimni o'chirmang: **Faol** belgisini olib tashlang, shunda u kira olmaydi, lekin uning
amallar tarixi saqlanib qoladi.

Parol kamida 10 belgidan iborat bo'lishi va juda oddiy bo'lmasligi kerak.

---

## 14. Ko'p so'raladigan savollar

**Saytdagi telefon raqamini qanday o'zgartiraman?**
**Sayt → Sayt sozlamalari → Aloqa** bo'limida o'zgartirib, **Saqlash**ni bosing.

**Sertifikatda xato chiqdi, nima qilaman?**
Sertifikatni oching va **Tuzatib qayta berish**ni bosing. Eski sertifikat bekor bo'ladi, yangisi beriladi.

**Sertifikat egasi ishdan ketdi / uskuna ishdan chiqdi.**
**Holatni o'zgartirish → Bekor qilingan**ni tanlang va sababini yozing. Saytda tekshirganda "bekor qilingan"
deb chiqadi.

**Bir guruhning hamma sertifikatini chop etmoqchiman.**
Guruh sahifasida **Hammasi bitta PDF** tugmasini bosing: hamma sertifikat bitta faylda, raqam tartibida
yuklanadi.

**Mijoz "sertifikat topilmadi" deyapti.**
Raqamni **Sertifikatlar** ro'yxatida qidiring. Holati "Qoralama" bo'lsa, u hali berilmagan: muharrirda
**Saqlash va berish**ni bosing.

**Ariza keldi, lekin Telegram'ga xabar kelmadi.**
Arizalar ro'yxatidagi **Xabarnoma** ustuniga qarang. Telegram bot sozlamalari dasturchi tomonidan server
sozlamalarida (`TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`) kiritiladi. Ular o'zgartirilgandan keyin sayt qayta ishga
tushirilishi kerak, keyin arizani belgilab **Xabarnomani qayta yuborish** ni bosing.

**Biror narsani tasodifan o'zgartirib yubordim.**
O'sha yozuvni oching va **History** tugmasini bosing: kim, qachon va nimani o'zgartirgani ko'rinadi.
Eski qiymatni qo'lda qaytarib yozing.

**Saytni rasmiy ishga tushirishdan oldin.**
Demo ma'lumotlarni o'chiring, haqiqiy kompaniya ma'lumotlarini **Sayt sozlamalari**ga kiriting, sertifikat
sozlamalarida imzo va muhr rasmlarini yuklang, kalkulyator narxlarini kiriting va har bir xodimga alohida login
bering.
