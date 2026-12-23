"""Saytning boshlang'ich (qoralama) kontenti: kompaniya rekvizitlari, 4 yo'nalish, ruxsat hujjatlari.

    python manage.py seed_demo
    python manage.py seed_demo --prices   # + kalkulyator uchun NAMUNA narxlar (haqiqiy narx emas)
    python manage.py seed_demo --demo-courses   # + kurslar sahifasi uchun NAMUNA kurslar va guruhlar

Qayta ishga tushirsa ham takrorlanmaydi (update_or_create). Admin'da o'zgartirilgan matnlar
ustidan yozmaslik uchun mavjud yozuvlar faqat --force bilan yangilanadi.
Kirill ("oz") matnlar saqlashda lotinchadan avtomatik o'giriladi.
"""

import datetime as dt

from django.conf import settings as django_settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from apps.certificates.models import CertificateSettings
from apps.core.models import Feature, Permit, SiteSettings, StaticPage
from apps.core.permit_documents import attach_permit_file
from apps.faq.models import FAQCategory, FAQItem
from apps.industries.models import Industry
from apps.leads.models import PriceModifier, PriceRule, PriceTier
from apps.legislation.models import DocumentType, LegalCategory, OfficialSource
from apps.regions.models import Region
from apps.services.models import Service, ServiceDocument, ServiceStep
from apps.training.models import Course, CourseCategory, TrainingGroup

COMMITTEE = "O'zbekiston Respublikasi Vazirlar Mahkamasi huzuridagi Sanoat, radiatsiya va yadro xavfsizligi qo'mitasi"
COMMITTEE_RU = "Комитет промышленной, радиационной и ядерной безопасности при Кабинете Министров Республики Узбекистан"


def tr(field: str, uz: str, ru: str = "") -> dict:
    """Maydonning uz va ru qiymatlari. oz bo'sh qoladi: signal uni lotinchadan o'giradi."""
    data = {f"{field}_uz": uz}
    if ru:
        data[f"{field}_ru"] = ru
    return data


def merge(*parts: dict, **extra) -> dict:
    result: dict = {}
    for part in parts:
        result.update(part)
    result.update(extra)
    return result


SERVICES = [
    {
        "key": "bosim-ostidagi-qurilmalar",
        "icon": "gauge",
        "illustration": "pressure-vessel",
        "fields": merge(
            tr(
                "title",
                "Xavfli ishlab chiqarish obyektida qo'llaniladigan kislorod ballonlarini, hamda bosim ostida "
                "ishlovchi (avtoulovlarga o'rnatilgan gaz ballonlaridan tashqari) sig'imlarni sinovdan o'tkazish",
                "Испытание кислородных баллонов и сосудов, работающих под давлением (кроме газовых баллонов, "
                "установленных на автомобилях), применяемых на опасных производственных объектах",
            ),
            tr("short_title", "Ballon va bosim idishlari", "Баллоны и сосуды под давлением"),
            tr(
                "menu_hint",
                "Kislorod ballonlari, bosim ostidagi sig'imlar",
                "Кислородные баллоны, сосуды под давлением",
            ),
            tr(
                "short_description",
                "Xavfli ishlab chiqarish obyektlaridagi kislorod ballonlari va bosim ostida ishlovchi sig'imlarni "
                "ko'rik va sinovdan o'tkazamiz, dalolatnoma rasmiylashtiramiz. Avtoulovlarga o'rnatilgan gaz "
                "ballonlari bu xizmatga kirmaydi.",
                "Осматриваем и испытываем кислородные баллоны и сосуды под давлением на опасных производственных "
                "объектах, оформляем акт. Газовые баллоны автомобилей в услугу не входят.",
            ),
            tr(
                "objects_text",
                "Kislorod ballonlari\nBosim ostida ishlovchi sig'imlar (idishlar, resiverlar)\n"
                "Avtoulovlarga o'rnatilgan gaz ballonlari bundan mustasno",
                "Кислородные баллоны\nСосуды, работающие под давлением (ёмкости, ресиверы)\n"
                "Кроме газовых баллонов, установленных на автомобилях",
            ),
            tr(
                "audience",
                "Kislorod ballonlari va bosim idishlaridan foydalanadigan korxonalar",
                "Предприятия, использующие кислородные баллоны и сосуды под давлением",
            ),
            tr("frequency", "Texnik reglament muddatlarida", "В сроки по техническому регламенту"),
            tr("duration", "1–3 ish kuni", "1–3 рабочих дня"),
            tr("result", "Ko'rik dalolatnomasi va xulosa", "Акт осмотра и заключение"),
            tr("price_unit", "uskuna uchun", "за единицу"),
            tr(
                "deliverables_text",
                "Ko'rik va sinov dalolatnomasi\nTexnik holat bo'yicha xulosa\nPasportga yozuv va keyingi tekshiruv muddati",
                "Акт осмотра и испытаний\nЗаключение о техническом состоянии\nЗапись в паспорте и срок следующей проверки",
            ),
        ),
        "steps": [
            (
                "Ariza va hujjatlar",
                "Ballon yoki idish pasporti va oldingi dalolatnomalar bilan tanishamiz, muddatni kelishamiz.",
            ),
            (
                "Tashqi va ichki ko'rik",
                "Korpus, payvand choklari, ventil va armatura, nazorat-o'lchov asboblari tekshiriladi.",
            ),
            ("Gidravlik sinov", "Sinov bosimi ostida mustahkamlik va zichlik tekshiriladi."),
            (
                "Dalolatnoma",
                "Natijalar dalolatnoma va xulosada rasmiylashtiriladi, keyingi muddat belgilanadi.",
            ),
        ],
        "documents": [
            "Ballon yoki idish pasporti",
            "Oldingi tekshiruv dalolatnomalari",
            "Ta'mirlash va o'zgartirish hujjatlari (bo'lsa)",
            "Mas'ul shaxs tayinlangani haqida buyruq",
        ],
        "industries": ["neft-gaz-va-kimyo", "energetika", "oziq-ovqat-sanoati", "tekstil-sanoati"],
    },
    {
        "key": "qozonlar",
        "icon": "flame",
        "illustration": "boiler",
        "fields": merge(
            tr(
                "title",
                "Xavfli ishlab chiqarish obyektida qo'llaniladigan qozonlarni ko'rik va sinovdan o'tkazish",
                "Осмотр и испытание котлов, применяемых на опасных производственных объектах",
            ),
            tr("short_title", "Qozonlar", "Котлы"),
            tr(
                "menu_hint",
                "Bug', suv isitish qozonlari, ekonomayzerlar",
                "Паровые, водогрейные котлы, экономайзеры",
            ),
            tr(
                "short_description",
                "Qozon-boylerlar, qozon-utilizatorlar, avtonom bug' qizdirgichlar va ekonomayzerlar, suv isitish "
                "qozonlari hamda yuqori haroratli issiqlik tashuvchilar bilan ishlovchi qozonlarni ko'rik va "
                "sinovdan o'tkazamiz.",
                "Осмотр и испытание котлов-бойлеров, котлов-утилизаторов, автономных пароперегревателей и "
                "экономайзеров, водогрейных котлов и котлов с высокотемпературными теплоносителями.",
            ),
            tr(
                "objects_text",
                "Qozon-boylerlar\nQozon-utilizatorlar\nAvtonom bug' qizdirgichlar va ekonomayzerlar\n"
                "Suv isitish qozonlari\nAvtonom ekonomayzerlar\n"
                "Yuqori haroratli organik va noorganik issiqlik tashuvchilar bilan ishlovchi bug' va suyuqlik qozonlari",
                "Котлы-бойлеры\nКотлы-утилизаторы\nАвтономные пароперегреватели и экономайзеры\n"
                "Водогрейные котлы\nАвтономные экономайзеры\n"
                "Паровые и жидкостные котлы с высокотемпературными органическими и неорганическими теплоносителями",
            ),
            tr(
                "audience",
                "Qozonxonasi bor korxona va tashkilotlar",
                "Предприятия и организации с котельными",
            ),
            tr("frequency", "Texnik reglament muddatlarida", "В сроки по техническому регламенту"),
            tr("duration", "1–2 ish kuni", "1–2 рабочих дня"),
            tr("result", "Ko'rik dalolatnomasi va xulosa", "Акт осмотра и заключение"),
            tr("price_unit", "qozon uchun", "за котёл"),
            tr(
                "deliverables_text",
                "Ko'rik va sinov dalolatnomasi\nTexnik holat bo'yicha xulosa\nPasportga yozuv va keyingi tekshiruv muddati",
                "Акт осмотра и испытаний\nЗаключение о техническом состоянии\nЗапись в паспорте и срок следующей проверки",
            ),
        ),
        "steps": [
            (
                "Ariza va hujjatlar",
                "Qozon pasporti, smena jurnali va oldingi dalolatnomalar ko'rib chiqiladi.",
            ),
            (
                "Ichki va tashqi ko'rik",
                "Qozon to'xtatilgan holatda ichki yuzalar, choklar va quvurlar tekshiriladi.",
            ),
            ("Sinov", "Gidravlik sinov, saqlash klapanlari va avtomatika ishlashi tekshiriladi."),
            (
                "Dalolatnoma",
                "Natijalar rasmiylashtiriladi va keyingi tekshiruv muddati belgilanadi.",
            ),
        ],
        "documents": [
            "Qozon pasporti",
            "Oldingi tekshiruv dalolatnomalari",
            "Qozon operatorlari guvohnomalari",
        ],
        "industries": ["energetika", "kommunal-xojalik", "oziq-ovqat-sanoati", "tekstil-sanoati"],
    },
    {
        "key": "yuk-kotarish-inshootlari",
        "icon": "construction",
        "illustration": "crane",
        "fields": merge(
            tr(
                "title",
                "Xavfli ishlab chiqarish obyektida qo'llaniladigan yuk ko'tarish inshootlarini ko'rik va "
                "sinovdan o'tkazish",
                "Осмотр и испытание грузоподъёмных сооружений, применяемых на опасных производственных объектах",
            ),
            tr("short_title", "Yuk ko'tarish inshootlari", "Грузоподъёмные сооружения"),
            tr(
                "menu_hint",
                "Minorali, ko'prikli kranlar, avtokranlar",
                "Башенные, мостовые краны, автокраны",
            ),
            tr(
                "short_description",
                "Xavfli ishlab chiqarish obyektlaridagi yuk ko'tarish inshootlarini texnik ko'rikdan, statik va "
                "dinamik sinovlardan o'tkazamiz.",
                "Техническое освидетельствование, статические и динамические испытания грузоподъёмных сооружений "
                "на опасных производственных объектах.",
            ),
            tr(
                "objects_text",
                "Minorali kranlar\nKo'prikli va kozlovoy kranlar\nAvtokranlar\nKran-manipulyatorlar",
                "Башенные краны\nМостовые и козловые краны\nАвтокраны\nКраны-манипуляторы",
            ),
            tr(
                "audience",
                "Yuk ko'tarish inshootlaridan foydalanadigan korxonalar",
                "Предприятия, эксплуатирующие грузоподъёмные сооружения",
            ),
            tr("frequency", "Texnik reglament muddatlarida", "В сроки по техническому регламенту"),
            tr("duration", "1–2 ish kuni", "1–2 рабочих дня"),
            tr("result", "Texnik ko'rik dalolatnomasi", "Акт технического освидетельствования"),
            tr("price_unit", "inshoot uchun", "за единицу"),
            tr(
                "deliverables_text",
                "Texnik ko'rik dalolatnomasi\nStatik va dinamik sinov natijalari\nPasportga yozuv va keyingi ko'rik muddati",
                "Акт технического освидетельствования\nРезультаты статических и динамических испытаний\nЗапись в паспорте и срок следующего освидетельствования",
            ),
        ),
        "steps": [
            ("Ariza va hujjatlar", "Inshoot pasporti va vaxta jurnali ko'rib chiqiladi."),
            (
                "Ko'rik",
                "Metall konstruksiya, mexanizmlar, po'lat arqonlar va xavfsizlik asboblari tekshiriladi.",
            ),
            (
                "Statik va dinamik sinov",
                "Sinov yuki bilan mustahkamlik va mexanizmlar ishlashi tekshiriladi.",
            ),
            ("Dalolatnoma", "Natijalar pasportga yoziladi va dalolatnoma rasmiylashtiriladi."),
        ],
        "documents": [
            "Inshoot pasporti",
            "Vaxta jurnali",
            "Oldingi texnik ko'rik dalolatnomasi",
        ],
        "industries": ["qurilish", "logistika-va-omborlar", "neft-gaz-va-kimyo"],
    },
    {
        "key": "kadrlar-malakasini-oshirish",
        "icon": "graduation-cap",
        "illustration": "classroom",
        "fields": merge(
            tr(
                "title",
                "Mehnatni muhofaza qilish sohasi mutaxassislarining malakasini oshirish va qayta tayyorlash",
                "Повышение квалификации и переподготовка специалистов в области охраны труда",
            ),
            tr("short_title", "Mehnat muhofazasi bo'yicha o'qitish", "Обучение по охране труда"),
            tr("menu_hint", "Malaka oshirish va sertifikat", "Повышение квалификации и сертификат"),
            tr(
                "short_description",
                "Mehnat muhofazasi bo'yicha rahbar va mutaxassislarni o'qitamiz, bilimini sinaymiz va QR kod "
                "bilan tekshiriladigan sertifikat beramiz.",
                "Обучаем руководителей и специалистов по охране труда, проверяем знания и выдаём сертификат "
                "с QR-кодом.",
            ),
            tr("objects_title", "Kimlar o'qitiladi", "Кого обучаем"),
            tr(
                "objects_text",
                "Korxona va tashkilot rahbarlari\nMehnat muhofazasi xizmati mutaxassislari\n"
                "Bo'linma rahbarlari va mas'ul shaxslar\nMehnat muhofazasi bo'yicha vakillar",
                "Руководители предприятий и организаций\nСпециалисты службы охраны труда\n"
                "Руководители подразделений и ответственные лица\nУполномоченные по охране труда",
            ),
            tr(
                "audience",
                "Rahbarlar, mutaxassislar va ishchilar",
                "Руководители, специалисты и рабочие",
            ),
            tr("frequency", "Kurs dasturiga ko'ra", "По программе курса"),
            tr("duration", "Kurs dasturiga ko'ra", "По программе курса"),
            tr("result", "Imtihon va QR kodli sertifikat", "Экзамен и сертификат с QR-кодом"),
            tr("price_unit", "tinglovchi uchun", "за слушателя"),
            tr(
                "deliverables_text",
                "QR kodli sertifikat (reyestrda tekshiriladi)\nImtihon bayonnomasi\nTinglovchilar ro'yxati",
                "Сертификат с QR-кодом (проверяется в реестре)\nПротокол экзамена\nСписок слушателей",
            ),
        ),
        "steps": [
            ("Ariza", "Xodimlar ro'yxati va kerakli kurslar aniqlanadi."),
            ("O'qish", "O'quv rejasi bo'yicha nazariy va amaliy mashg'ulotlar."),
            ("Imtihon", "Imtihon komissiyasi bilimni tekshiradi."),
            ("Sertifikat", "Har bir xodimga reyestr raqami va QR kodli sertifikat beriladi."),
        ],
        "documents": ["Xodimlar ro'yxati (F.I.Sh., lavozimi)", "Korxona rekvizitlari", "Shartnoma"],
        "industries": [],
    },
    {
        # Oliy ta'lim, fan va innovatsiyalar vazirligi tasdiqnomasi №956664 asosida.
        # services 0005 migratsiyasida ham shu matnlar (seed qilingan bazaga qo'shish uchun).
        "key": "malaka-oshirish-va-qayta-tayyorlash",
        "icon": "book-open",
        "illustration": "qualification",
        "fields": merge(
            tr(
                "title",
                "Kadrlar malakasini oshirish va qayta tayyorlash",
                "Повышение квалификации и переподготовка кадров",
            ),
            tr("short_title", "Kadrlar malakasini oshirish", "Повышение квалификации кадров"),
            tr(
                "menu_hint",
                "Malaka oshirish va qayta tayyorlash kurslari",
                "Курсы повышения квалификации и переподготовки",
            ),
            tr(
                "short_description",
                "Korxona xodimlarining malakasini oshiramiz va ularni qayta tayyorlaymiz. Kurslar Oliy ta'lim, "
                "fan va innovatsiyalar vazirligi tasdiqnomasi asosida o'tkaziladi.",
                "Повышаем квалификацию и проводим переподготовку работников предприятий. Курсы проводятся "
                "на основании уведомления Министерства высшего образования, науки и инноваций.",
            ),
            tr("objects_title", "Kimlar o'qitiladi", "Кого обучаем"),
            tr(
                "objects_text",
                "Muhandis-texnik xodimlar\nXavfli ishlab chiqarish obyektlari xodimlari\n"
                "Bo'linma rahbarlari va mutaxassislar\nYangi lavozimga o'tayotgan xodimlar",
                "Инженерно-технические работники\nРаботники опасных производственных объектов\n"
                "Руководители подразделений и специалисты\nРаботники, переходящие на новую должность",
            ),
            tr(
                "audience",
                "Korxona va tashkilotlar xodimlari",
                "Работники предприятий и организаций",
            ),
            tr("frequency", "Kurs dasturiga ko'ra", "По программе курса"),
            tr("duration", "Kurs dasturiga ko'ra", "По программе курса"),
            tr("result", "Imtihon va QR kodli sertifikat", "Экзамен и сертификат с QR-кодом"),
            tr("price_unit", "tinglovchi uchun", "за слушателя"),
            tr(
                "deliverables_text",
                "QR kodli sertifikat (reyestrda tekshiriladi)\nImtihon bayonnomasi\nTinglovchilar ro'yxati",
                "Сертификат с QR-кодом (проверяется в реестре)\nПротокол экзамена\nСписок слушателей",
            ),
        ),
        "steps": [
            ("Ariza", "Xodimlar ro'yxati va o'qitish yo'nalishi aniqlanadi."),
            ("O'qish", "Tasdiqlangan o'quv dasturi bo'yicha nazariy va amaliy mashg'ulotlar."),
            ("Imtihon", "Attestatsiya komissiyasi bilimni tekshiradi."),
            ("Sertifikat", "Har bir tinglovchiga reyestr raqami va QR kodli sertifikat beriladi."),
        ],
        "documents": [
            "Xodimlar ro'yxati (F.I.Sh., lavozimi)",
            "Ma'lumoti to'g'risidagi hujjat nusxasi",
            "Korxona rekvizitlari",
            "Shartnoma",
        ],
        "industries": [],
    },
    {
        "key": "mehnat-muhofazasi-xizmati",
        "icon": "hard-hat",
        "illustration": "inspector-column",
        "fields": merge(
            tr(
                "title",
                "Tashkilotlarda mehnatni muhofaza qilish sohasidagi xizmat vazifasini amalga oshirish",
                "Выполнение функций службы охраны труда в организациях",
            ),
            tr("short_title", "Mehnat muhofazasi xizmati", "Служба охраны труда"),
            tr("menu_hint", "Shartnoma asosida (autsorsing)", "По договору (аутсорсинг)"),
            tr(
                "short_description",
                "O'z mehnat muhofazasi xizmati yo'q tashkilotlarda bu vazifani shartnoma asosida bajaramiz: "
                "hujjatlar, yo'riqnomalar, nazorat va hisobotlar.",
                "Выполняем функции службы охраны труда по договору в организациях без собственной службы: "
                "документы, инструктажи, контроль и отчётность.",
            ),
            tr("objects_title", "Nimalarni bajaramiz", "Что мы выполняем"),
            tr(
                "objects_text",
                "Mehnat muhofazasi bo'yicha buyruq va yo'riqnomalar\nYo'riqnomalar o'tkazish va jurnallarni yuritish\n"
                "Ish joylarida xavfsizlik talablari nazorati\nBaxtsiz hodisalarni tekshirishda ishtirok\n"
                "Hisobotlar tayyorlash",
                "Приказы и инструкции по охране труда\nПроведение инструктажей и ведение журналов\n"
                "Контроль требований безопасности на рабочих местах\nУчастие в расследовании несчастных случаев\n"
                "Подготовка отчётности",
            ),
            tr(
                "audience",
                "O'z mehnat muhofazasi xizmati bo'lmagan korxona va tashkilotlar",
                "Предприятия и организации без собственной службы охраны труда",
            ),
            tr("frequency", "Shartnoma muddati davomida", "В течение срока договора"),
            tr("duration", "Shartnomaga ko'ra", "По договору"),
            tr(
                "result",
                "Tartibga keltirilgan hujjatlar va doimiy nazorat",
                "Упорядоченные документы и постоянный контроль",
            ),
            tr("price_unit", "oyiga", "в месяц"),
            tr(
                "deliverables_text",
                "Mehnat muhofazasi hujjatlari to'plami\nYo'riqnoma jurnallari\nDavriy hisobotlar",
                "Комплект документов по охране труда\nЖурналы инструктажей\nПериодические отчёты",
            ),
        ),
        "steps": [
            ("Tanishuv", "Korxonadagi mavjud hujjatlar va ish joylari ko'rib chiqiladi."),
            ("Shartnoma", "Vazifalar ro'yxati, muddat va narx kelishiladi."),
            ("Hujjatlar", "Yetishmayotgan buyruq, yo'riqnoma va jurnallar tayyorlanadi."),
            ("Doimiy ish", "Yo'riqnomalar, nazorat va hisobotlar shartnoma bo'yicha bajariladi."),
        ],
        "documents": [
            "Korxona rekvizitlari",
            "Xodimlar va ish joylari ro'yxati",
            "Mavjud mehnat muhofazasi hujjatlari",
        ],
        "industries": [],
    },
    {
        "key": "mehnat-muhofazasi-auditi",
        "icon": "clipboard-check",
        "illustration": "document-audit",
        "fields": merge(
            tr(
                "title",
                "Tashkilotlarda mehnatni muhofaza qilish sohasida audit o'tkazish",
                "Аудит в области охраны труда в организациях",
            ),
            tr("short_title", "Mehnat muhofazasi auditi", "Аудит охраны труда"),
            tr(
                "menu_hint",
                "Talablarga muvofiqlikni tekshirish",
                "Проверка соответствия требованиям",
            ),
            tr(
                "short_description",
                "Korxonada mehnat muhofazasi talablari qanchalik bajarilayotganini tekshiramiz va kamchiliklarni "
                "bartaraf etish rejasini beramiz.",
                "Проверяем, насколько на предприятии выполняются требования охраны труда, и даём план "
                "устранения недостатков.",
            ),
            tr(
                "objects_text",
                "Mehnat muhofazasi hujjatlari\nYo'riqnoma va o'qitish tizimi\nIsh joylari va jihozlar holati\n"
                "Shaxsiy himoya vositalari bilan ta'minlanganlik\nXavflarni baholash",
                "Документы по охране труда\nСистема инструктажей и обучения\nСостояние рабочих мест и оборудования\n"
                "Обеспеченность СИЗ\nОценка рисков",
            ),
            tr("audience", "Korxona va tashkilotlar", "Предприятия и организации"),
            tr(
                "frequency",
                "Ehtiyojga ko'ra, odatda yiliga bir marta",
                "По необходимости, обычно раз в год",
            ),
            tr("duration", "Korxona hajmiga ko'ra", "Зависит от размера предприятия"),
            tr("result", "Audit hisoboti va tavsiyalar", "Отчёт об аудите и рекомендации"),
            tr("price_unit", "korxona uchun", "за предприятие"),
            tr(
                "deliverables_text",
                "Audit hisoboti\nAniqlangan kamchiliklar ro'yxati\nBartaraf etish rejasi va muddatlari",
                "Отчёт об аудите\nПеречень выявленных недостатков\nПлан и сроки устранения",
            ),
        ),
        "steps": [
            ("Ariza", "Korxona hajmi va audit doirasi aniqlanadi."),
            (
                "Hujjatlar tahlili",
                "Buyruqlar, yo'riqnomalar, jurnallar va o'qitish hujjatlari tekshiriladi.",
            ),
            ("Obyektda ko'rik", "Ish joylari, jihozlar va himoya vositalari ko'zdan kechiriladi."),
            ("Hisobot", "Kamchiliklar va ularni bartaraf etish rejasi topshiriladi."),
        ],
        "documents": ["Korxona rekvizitlari", "Mehnat muhofazasi bo'yicha mavjud hujjatlar"],
        "industries": [],
    },
]

INDUSTRIES = [
    ("neft-gaz-va-kimyo", "Neft-gaz va kimyo", "Нефтегаз и химия", "flame"),
    ("energetika", "Energetika va issiqlik ta'minoti", "Энергетика и теплоснабжение", "zap"),
    ("qurilish", "Qurilish", "Строительство", "construction"),
    ("oziq-ovqat-sanoati", "Oziq-ovqat sanoati", "Пищевая промышленность", "factory"),
    (
        "tekstil-sanoati",
        "Tekstil va yengil sanoat",
        "Текстильная и лёгкая промышленность",
        "layers",
    ),
    ("logistika-va-omborlar", "Logistika va omborlar", "Логистика и склады", "warehouse"),
    ("kommunal-xojalik", "Kommunal xo'jalik", "Коммунальное хозяйство", "building-2"),
    (
        "qishloq-xojaligi",
        "Qishloq xo'jaligi mahsulotlarini qayta ishlash",
        "Переработка сельхозпродукции",
        "tractor",
    ),
]

PERMITS = [
    {
        "number": "№956664",
        "kind": Permit.Kind.NOTICE,
        "registry_number": "X-1772534",
        "services": ["malaka-oshirish-va-qayta-tayyorlash"],
        "valid_from": None,
        "valid_until": None,
        "fields": merge(
            tr(
                "title",
                "Kadrlar malakasini oshirish va qayta tayyorlash faoliyati bo'yicha tasdiqnoma",
                "Уведомление о деятельности по повышению квалификации и переподготовке кадров",
            ),
            tr(
                "issuer",
                "O'zbekiston Respublikasi Oliy ta'lim, fan va innovatsiyalar vazirligi",
                "Министерство высшего образования, науки и инноваций Республики Узбекистан",
            ),
            tr(
                "activity",
                "Kadrlar malakasini oshirish va qayta tayyorlash",
                "Повышение квалификации и переподготовка кадров",
            ),
        ),
    },
    {
        "number": "№1853532",
        "kind": Permit.Kind.PERMISSION,
        "registry_number": "R-8111121166457",
        "services": ["bosim-ostidagi-qurilmalar"],
        "valid_from": dt.date(2026, 9, 15),
        "valid_until": dt.date(2027, 9, 15),
        "fields": merge(
            tr(
                "title",
                "Bosim ostida ishlovchi qurilmalarni ko'rik va sinovdan o'tkazish uchun ruxsatnoma",
                "Разрешение на осмотр и испытание оборудования, работающего под давлением",
            ),
            tr("issuer", COMMITTEE, COMMITTEE_RU),
        ),
    },
    {
        "number": "№1924330",
        "kind": Permit.Kind.PERMISSION,
        "registry_number": "R-8111442413240",
        "services": ["qozonlar"],
        "valid_from": dt.date(2026, 10, 21),
        "valid_until": dt.date(2027, 10, 21),
        "fields": merge(
            tr(
                "title",
                "Qozonlarni ko'rik va sinovdan o'tkazish uchun ruxsatnoma",
                "Разрешение на осмотр и испытание котлов",
            ),
            tr("issuer", COMMITTEE, COMMITTEE_RU),
        ),
    },
    {
        "number": "№1924327",
        "kind": Permit.Kind.PERMISSION,
        "registry_number": "R-8111249885845",
        "services": ["yuk-kotarish-inshootlari"],
        "valid_from": dt.date(2026, 10, 21),
        "valid_until": dt.date(2027, 10, 21),
        "fields": merge(
            tr(
                "title",
                "Yuk ko'tarish inshootlarini ko'rik va sinovdan o'tkazish uchun ruxsatnoma",
                "Разрешение на осмотр и испытание грузоподъёмных сооружений",
            ),
            tr("issuer", COMMITTEE, COMMITTEE_RU),
        ),
    },
    {
        "number": "№2092438",
        "kind": Permit.Kind.NOTICE,
        "registry_number": "X-132840879252",
        "services": [
            "kadrlar-malakasini-oshirish",
            "mehnat-muhofazasi-xizmati",
            "mehnat-muhofazasi-auditi",
        ],
        "valid_from": None,
        "valid_until": None,
        "fields": merge(
            tr(
                "title",
                "Mehnatni muhofaza qilish sohasidagi xizmatlar bozorining professional "
                "ishtirokchisi sifatida faoliyat boshlanganligi to'g'risida tasdiqnoma",
                "Уведомление о начале деятельности профессионального участника рынка услуг "
                "в области охраны труда",
            ),
            tr(
                "issuer",
                "O'zbekiston Respublikasi Kambag'allikni qisqartirish va bandlik vazirligi",
                "Министерство по сокращению бедности и занятости Республики Узбекистан",
            ),
            tr(
                "activity",
                "Tashkilotlarda mehnatni muhofaza qilish sohasidagi xizmat vazifasini amalga "
                "oshirish.\nMehnatni muhofaza qilish sohasi mutaxassislarining malakasini oshirish "
                "va qayta tayyorlash.\nTashkilotlarda mehnatni muhofaza qilish sohasida audit "
                "o'tkazish.",
                "Выполнение функций службы охраны труда в организациях.\nПовышение квалификации "
                "и переподготовка специалистов в области охраны труда.\nПроведение аудита в "
                "области охраны труда в организациях.",
            ),
        ),
    },
]

PROCESS = [
    (
        "Ariza",
        "Заявка",
        "Telefon yoki sayt orqali ariza qoldirasiz.",
        "Оставляете заявку по телефону или на сайте.",
        "15 daqiqa",
        "15 минут",
    ),
    (
        "Kelishuv",
        "Договор",
        "Uskunalar ro'yxati, muddat va narx kelishiladi.",
        "Согласуем список оборудования, сроки и цену.",
        "1 kun",
        "1 день",
    ),
    (
        "Ko'rik yoki o'qitish",
        "Осмотр или обучение",
        "Mutaxassislar obyektga chiqadi yoki guruh o'qiydi.",
        "Специалисты выезжают на объект или группа проходит обучение.",
        "1–3 kun",
        "1–3 дня",
    ),
    (
        "Hujjatlar",
        "Документы",
        "Dalolatnoma va QR kodli sertifikat beriladi.",
        "Выдаём акт и сертификат с QR-кодом.",
        "",
        "",
    ),
]

ADVANTAGES = [
    (
        "shield-check",
        "Davlat ruxsatnomalari",
        "Государственные разрешения",
        "Har bir yo'nalish bo'yicha amaldagi ruxsatnoma yoki tasdiqnoma bor.",
        "По каждому направлению есть действующее разрешение или уведомление.",
    ),
    (
        "layers",
        "Bitta tashkilotda",
        "Всё в одной организации",
        "Uskunani tekshirish va xodimlarni o'qitish bitta shartnoma bilan.",
        "Проверка оборудования и обучение персонала по одному договору.",
    ),
    (
        "qr-code",
        "QR kodli sertifikat",
        "Сертификат с QR-кодом",
        "Haqiqiyligini istalgan kishi shu saytda tekshira oladi.",
        "Подлинность может проверить любой на этом сайте.",
    ),
    (
        "map-pin",
        "Obyektga chiqib ishlaymiz",
        "Выезд на объект",
        "Mutaxassislar korxonangizga o'zi keladi.",
        "Специалисты сами приезжают на ваше предприятие.",
    ),
    (
        "calendar",
        "Muddatlarni eslatamiz",
        "Напоминаем о сроках",
        "Keyingi tekshiruv muddati yaqinlashganda xabar beramiz.",
        "Сообщим, когда приблизится срок следующей проверки.",
    ),
    (
        "file-check",
        "Tayyor hujjatlar",
        "Готовые документы",
        "Dalolatnoma va xulosalar talablarga mos rasmiylashtiriladi.",
        "Акты и заключения оформляются по требованиям.",
    ),
]

ABOUT_BODY = (
    "<p>MAGRUR TEX NAZORAT — xavfli ishlab chiqarish obyektlaridagi kislorod ballonlari va bosim idishlari, "
    "qozonlar hamda yuk ko'tarish inshootlarini ko'rik va sinovdan o'tkazadigan, shuningdek mehnat muhofazasi "
    "bo'yicha o'qitish, xizmat va audit bilan shug'ullanadigan tashkilot.</p>"
    "<p>Har bir yo'nalish bo'yicha davlat ruxsatnomasi yoki tasdiqnomasi bor. Tekshiruv natijalari dalolatnomada, "
    "o'qitish natijalari esa QR kod bilan tekshiriladigan sertifikatda rasmiylashtiriladi.</p>"
    "<p><em>Bu qoralama matn: kompaniya tarixi, jamoa va tajriba haqidagi ma'lumot keyin qo'shiladi.</em></p>"
)
LEGAL_DRAFT = (
    "<p>Matn tayyorlanmoqda. Yakuniy tahrir yurist bilan kelishilgandan keyin joylanadi.</p>"
)


# Kalkulyator uchun NAMUNA narxlar: faqat ko'rinishni tekshirish uchun. Haqiqiy narxlar admin'da kiritiladi.
# (xizmat kaliti, birlik, bir birlik narxi, eng kam summa, ko'paytuvchilar)
DEMO_PRICES = [
    ("bosim-ostidagi-qurilmalar", PriceRule.Unit.EQUIPMENT, 300_000, 600_000, "equipment"),
    ("qozonlar", PriceRule.Unit.EQUIPMENT, 500_000, 1_000_000, "equipment"),
    ("yuk-kotarish-inshootlari", PriceRule.Unit.EQUIPMENT, 400_000, 800_000, "equipment"),
    ("kadrlar-malakasini-oshirish", PriceRule.Unit.PERSON, 250_000, 500_000, "training"),
    ("malaka-oshirish-va-qayta-tayyorlash", PriceRule.Unit.PERSON, 300_000, 600_000, "training"),
]
DEMO_TIERS = [(5, 5), (10, 10), (30, 15)]
DEMO_MODIFIERS = {
    "equipment": [
        (
            PriceModifier.Kind.FACTOR,
            "Shoshilinch (3 ish kuni ichida)",
            "Срочно (в течение 3 рабочих дней)",
            "1.3",
        ),
        (
            PriceModifier.Kind.FACTOR,
            "Viloyatdan tashqariga chiqish",
            "Выезд за пределы области",
            "1.15",
        ),
    ],
    "training": [
        (PriceModifier.Kind.FORMAT, "O'quv markazida", "В учебном центре", "1"),
        (PriceModifier.Kind.FORMAT, "Onlayn", "Онлайн", "0.8"),
        (PriceModifier.Kind.FORMAT, "Korxonaga chiqib", "С выездом на предприятие", "1.2"),
    ],
}


# --- d) bosqichi: hududlar, savol-javob, qonunchilik bo'limlari, namuna kurslar -------------

REGIONS = [  # (uz, ru, ofis)
    ("Toshkent shahri", "город Ташкент", False),
    ("Qoraqalpog'iston Respublikasi", "Республика Каракалпакстан", False),
    ("Andijon viloyati", "Андижанская область", False),
    ("Buxoro viloyati", "Бухарская область", False),
    ("Farg'ona viloyati", "Ферганская область", True),
    ("Jizzax viloyati", "Джизакская область", False),
    ("Namangan viloyati", "Наманганская область", False),
    ("Navoiy viloyati", "Навоийская область", False),
    ("Qashqadaryo viloyati", "Кашкадарьинская область", False),
    ("Samarqand viloyati", "Самаркандская область", False),
    ("Sirdaryo viloyati", "Сырдарьинская область", False),
    ("Surxondaryo viloyati", "Сурхандарьинская область", False),
    ("Toshkent viloyati", "Ташкентская область", False),
    ("Xorazm viloyati", "Хорезмская область", False),
]

FAQ = [  # (guruh uz, guruh ru, [(savol uz, savol ru, javob uz, javob ru, bosh sahifada)])
    (
        "Ko'rik va sinov",
        "Осмотр и испытания",
        [
            (
                "Ko'rik va sinovdan keyin qanday hujjat beriladi?",
                "Какой документ выдаётся после осмотра и испытаний?",
                "Har bir uskunaga dalolatnoma rasmiylashtiriladi va QR kodli sertifikat beriladi. "
                "Sertifikatning haqiqiyligini shu saytda tekshirish mumkin.",
                "На каждую единицу оборудования оформляется акт и выдаётся сертификат с QR-кодом. "
                "Подлинность сертификата можно проверить на этом сайте.",
                True,
            ),
            (
                "Korxonaga chiqib ishlaysizmi?",
                "Вы выезжаете на предприятие?",
                "Ha. Mutaxassislarimiz uskuna o'rnatilgan joyga chiqib ko'rik va sinov o'tkazadi.",
                "Да. Наши специалисты проводят осмотр и испытания на месте установки оборудования.",
                True,
            ),
            (
                "Tekshiruvga nimalarni tayyorlash kerak?",
                "Что подготовить к проверке?",
                "Odatda uskuna pasporti va oldingi tekshiruv hujjatlari kerak bo'ladi. Aniq ro'yxat har bir "
                'xizmat sahifasidagi "Kerakli hujjatlar" bo\'limida.',
                "Обычно нужны паспорт оборудования и документы предыдущих проверок. Точный список указан "
                "в разделе «Необходимые документы» на странице каждой услуги.",
                False,
            ),
        ],
    ),
    (
        "O'qitish",
        "Обучение",
        [
            (
                "Xodimlarni korxonaning o'zida o'qitsa bo'ladimi?",
                "Можно ли обучить сотрудников на самом предприятии?",
                "Ha. Guruh to'lsa, o'qituvchilar korxonangizga chiqib o'qitadi. Shartlarni ariza orqali kelishamiz.",
                "Да. При наборе группы преподаватели проводят обучение на вашем предприятии. Условия обсуждаем "
                "после заявки.",
                False,
            ),
            (
                "O'qishdan keyin qanday hujjat olinadi?",
                "Какой документ выдаётся после обучения?",
                "Imtihondan o'tgan har bir tinglovchiga reyestr raqami va QR kodi bor sertifikat beriladi. "
                "Korxonaga imtihon bayonnomasi topshiriladi.",
                "Каждому слушателю, сдавшему экзамен, выдаётся сертификат с номером реестра и QR-кодом. "
                "Предприятию передаётся протокол экзамена.",
                True,
            ),
        ],
    ),
    (
        "Sertifikatlar",
        "Сертификаты",
        [
            (
                "Sertifikat haqiqiyligini qanday tekshiraman?",
                "Как проверить подлинность сертификата?",
                'Sertifikatdagi QR kodni telefon kamerasi bilan skanerlang yoki "Sertifikatni tekshirish" '
                "sahifasida raqam va familiyani kiriting. Natija shu saytda chiqadi.",
                "Отсканируйте QR-код на сертификате камерой телефона или введите номер и фамилию на странице "
                "«Проверить сертификат». Результат показывается на этом сайте.",
                True,
            ),
            (
                "Sertifikatda xato bo'lsa nima qilish kerak?",
                "Что делать, если в сертификате ошибка?",
                "Bizga murojaat qiling. Xato tuzatilgan sertifikat yangi raqam bilan qayta beriladi, eskisi esa "
                "reyestrda bekor qilingan deb belgilanadi.",
                "Обратитесь к нам. Исправленный сертификат выдаётся заново с новым номером, а старый "
                "отмечается в реестре как аннулированный.",
                False,
            ),
        ],
    ),
    (
        "Ariza va narx",
        "Заявка и стоимость",
        [
            (
                "Ariza qoldirgandan keyin nima bo'ladi?",
                "Что происходит после заявки?",
                "Mutaxassis ish kuni davomida bog'lanib, uskunalar yoki xodimlar soni, muddat va narxni aniqlashtiradi. "
                "Keyin shartnoma tuziladi.",
                "Специалист связывается в течение рабочего дня и уточняет количество оборудования или "
                "сотрудников, сроки и стоимость. Затем заключается договор.",
                True,
            ),
            (
                "Narxni oldindan bilsa bo'ladimi?",
                "Можно ли узнать стоимость заранее?",
                "Taxminiy narxni narx kalkulyatorida hisoblang. Aniq narx uskunalar soni va turiga qarab "
                "shartnomada belgilanadi.",
                "Ориентировочную стоимость можно рассчитать в калькуляторе. Точная цена зависит от количества "
                "и вида оборудования и фиксируется в договоре.",
                False,
            ),
        ],
    ),
]

DOCUMENT_TYPES = [
    ("Qonun", "Закон"),
    ("Prezident farmoni", "Указ Президента"),
    ("Prezident qarori", "Постановление Президента"),
    ("Vazirlar Mahkamasi qarori", "Постановление Кабинета Министров"),
    ("Qoidalar", "Правила"),
    ("Nizom", "Положение"),
    ("Davlat standarti", "Государственный стандарт"),
]

LEGAL_CATEGORIES = [
    ("Sanoat xavfsizligi", "Промышленная безопасность"),
    ("Bosim ostida ishlovchi qurilmalar", "Оборудование, работающее под давлением"),
    ("Qozonlar", "Котлы"),
    ("Yuk ko'tarish inshootlari", "Грузоподъёмные сооружения"),
    ("Mehnat muhofazasi", "Охрана труда"),
]

OFFICIAL_SOURCES = [
    (
        "Lex.uz",
        "Lex.uz",
        "O'zbekiston Respublikasi qonunchilik ma'lumotlari milliy bazasi",
        "Национальная база данных законодательства Республики Узбекистан",
        "https://lex.uz/",
    ),
]

# --demo-courses: kurslar sahifasini ko'rish uchun NAMUNA. Haqiqiy dastur va soatlar admin'da kiritiladi.
DEMO_COURSES = [
    (
        "Korxona rahbarlari uchun mehnat muhofazasi",
        "Охрана труда для руководителей предприятий",
        "Rahbarlarning mehnat muhofazasi bo'yicha majburiyatlari, xavfni baholash va hujjatlar.",
        "Обязанности руководителей по охране труда, оценка рисков и документация.",
        "Korxona va bo'linma rahbarlari",
        "Руководители предприятий и подразделений",
    ),
    (
        "Mehnat muhofazasi xizmati mutaxassislari",
        "Специалисты службы охраны труда",
        "Mehnat muhofazasi xizmatini tashkil etish, ichki nazorat va baxtsiz hodisalarni tekshirish.",
        "Организация службы охраны труда, внутренний контроль и расследование несчастных случаев.",
        "Mehnat muhofazasi bo'yicha mutaxassislar",
        "Специалисты по охране труда",
    ),
    (
        "Bosim ostidagi idishlarga xizmat ko'rsatuvchi xodimlar",
        "Персонал, обслуживающий сосуды под давлением",
        "Bosim idishlari va ballonlardan xavfsiz foydalanish, nosozliklarda harakat tartibi.",
        "Безопасная эксплуатация сосудов и баллонов, действия при неисправностях.",
        "Operatorlar va xizmat ko'rsatuvchi xodimlar",
        "Операторы и обслуживающий персонал",
    ),
]


class Command(BaseCommand):
    help = "Boshlang'ich kontentni yaratadi (kompaniya, xizmatlar, ruxsat hujjatlari, sohalar)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--force", action="store_true", help="Mavjud yozuvlarni ham qayta yozish"
        )
        parser.add_argument(
            "--prices",
            action="store_true",
            help="Kalkulyator uchun namuna narxlar (faqat narx qoidasi yo'q xizmatlarga)",
        )
        parser.add_argument(
            "--demo-courses",
            action="store_true",
            help="Kurslar sahifasi uchun namuna kurslar va guruhlar (DEMO- kodli)",
        )
        parser.add_argument(
            "--demo",
            action="store_true",
            help=(
                "Faqat lokal (DEBUG): --demo-courses, --prices, namuna maqola va /verify/ ni "
                "ko'rish uchun DEMO sertifikat"
            ),
        )

    def save(self, model, lookup: dict, values: dict):
        obj = model.objects.filter(**lookup).first()
        if obj and not self.force:
            return obj
        obj = obj or model(**lookup)
        for key, value in values.items():
            setattr(obj, key, value)
            if key.endswith("_uz") and hasattr(obj, f"{key[:-3]}_oz"):
                setattr(obj, f"{key[:-3]}_oz", "")  # lotinchadan qayta o'giriladi
        obj.save()
        return obj

    @transaction.atomic
    def handle(self, *args, force=False, prices=False, demo_courses=False, demo=False, **options):
        if demo and not django_settings.DEBUG:
            # Prod bazada namuna sertifikat haqiqiydek tekshirilib qolmasin.
            raise CommandError("--demo faqat DEBUG=True bo'lganda ishlaydi.")
        self.force = force
        demo_courses = demo_courses or demo
        prices = prices or demo
        settings = SiteSettings.load()
        if force or settings.inn == "":
            values = merge(
                tr("name", "MAGRUR TEX NAZORAT", "MAGRUR TEX NAZORAT"),
                tr(
                    "tagline",
                    "Texnik nazorat va kadrlar malakasini oshirish",
                    "Технический надзор и повышение квалификации",
                ),
                tr(
                    "address",
                    "Farg'ona viloyati, Dang'ara tumani, Pishqaron MFY, Ziynat ko'chasi, 33-uy",
                    "Ферганская область, Дангаринский район, МСГ Пишкарон, ул. Зийнат, 33",
                ),
                tr("work_hours", "Du–Ju 9:00–18:00", "Пн–Пт 9:00–18:00"),
                tr(
                    "accreditation",
                    "Sanoat xavfsizligi qo'mitasi ruxsatnomalari",
                    "Разрешения Комитета промбезопасности",
                ),
                legal_name='"MAGRUR TEX NAZORAT" MChJ',
                inn="312083018",
                phone="+998 00 000-00-00",
                email="info@example.uz",
                stat_regions=0,
            )
            for key, value in values.items():
                setattr(settings, key, value)
                if key.endswith("_uz") and hasattr(settings, f"{key[:-3]}_oz"):
                    # load() yaratgan "Kompaniya nomi" ning kirill nusxasi qolib ketmasin
                    setattr(settings, f"{key[:-3]}_oz", "")
            settings.save()

        industries = {}
        for order, (slug, uz, ru, icon) in enumerate(INDUSTRIES, 1):
            industries[slug] = self.save(
                Industry,
                {"slug_uz": slug},
                merge(tr("name", uz, ru), icon=icon, order=order, is_active=True),
            )

        services = {}
        for order, data in enumerate(SERVICES, 1):
            service = self.save(
                Service,
                {"slug_uz": data["key"]},
                merge(
                    data["fields"],
                    icon=data["icon"],
                    illustration=data["illustration"],
                    is_primary=True,
                    order=order,
                    is_active=True,
                ),
            )
            services[data["key"]] = service
            if force:
                service.steps.all().delete()
                service.documents.all().delete()
            if not service.steps.exists():
                for i, (title, text) in enumerate(data["steps"], 1):
                    ServiceStep.objects.create(
                        service=service, title_uz=title, text_uz=text, order=i
                    )
            if not service.documents.exists():
                for i, title in enumerate(data["documents"], 1):
                    ServiceDocument.objects.create(service=service, title_uz=title, order=i)
            service.industries.add(*[industries[s] for s in data["industries"]])

        # Ro'yxatda yo'q eski qoralama xizmat (faqat faol bo'lmasa): avvalgi seed'dan qolgan.
        Service.objects.filter(
            slug_uz="ish-joylarini-attestatsiyadan-otkazish", is_active=False
        ).delete()

        for order, data in enumerate(PERMITS, 1):
            permit = self.save(
                Permit,
                {"number": data["number"]},
                merge(
                    data["fields"],
                    kind=data["kind"],
                    registry_number=data["registry_number"],
                    valid_from=data["valid_from"],
                    valid_until=data["valid_until"],
                    order=order,
                    is_active=True,
                ),
            )
            permit.services.add(*[services[key] for key in data["services"]])
            attach_permit_file(permit)

        for order, (uz, ru, text_uz, text_ru, dur_uz, dur_ru) in enumerate(PROCESS, 1):
            self.save(
                Feature,
                {"group": Feature.Group.PROCESS, "title_uz": uz},
                merge(
                    tr("title", uz, ru),
                    tr("text", text_uz, text_ru),
                    tr("duration", dur_uz, dur_ru),
                    order=order,
                ),
            )
        for order, (icon, uz, ru, text_uz, text_ru) in enumerate(ADVANTAGES, 1):
            self.save(
                Feature,
                {"group": Feature.Group.ADVANTAGE, "title_uz": uz},
                merge(tr("title", uz, ru), tr("text", text_uz, text_ru), icon=icon, order=order),
            )

        self.save(
            StaticPage,
            {"kind": StaticPage.Kind.ABOUT},
            merge(
                tr("title", "Biz haqimizda", "О компании"),
                tr(
                    "lead",
                    "Uskunalarni ko'rik va sinovdan o'tkazish hamda kadrlar malakasini oshirish bo'yicha "
                    "ruxsatnomaga ega tashkilot.",
                    "Организация с разрешениями на осмотр и испытание оборудования и повышение квалификации кадров.",
                ),
                tr("body", ABOUT_BODY),
            ),
        )
        for kind, uz, ru in [
            (StaticPage.Kind.PRIVACY, "Maxfiylik siyosati", "Политика конфиденциальности"),
            (StaticPage.Kind.TERMS, "Foydalanish shartlari", "Условия использования"),
            (StaticPage.Kind.OFFER, "Ommaviy oferta", "Публичная оферта"),
        ]:
            self.save(
                StaticPage, {"kind": kind}, merge(tr("title", uz, ru), tr("body", LEGAL_DRAFT))
            )

        # Sertifikat blankasi: faqat kompaniya nomi va manzil. Imzolovchilar, litsenziya va rasmlar admin'da kiritiladi.
        cert = CertificateSettings.load()
        if force or not cert.institution_name:
            cert.institution_name = '"MAGRUR TEX NAZORAT" MChJ'
            cert.footer_text = cert.footer_text or settings.address
            cert.save()

        self.seed_stage_d(settings)
        if demo_courses:
            self.seed_demo_courses()
        if prices:
            self.seed_prices(services)
        if demo:
            self.seed_demo_post()
            self.seed_demo_certificate()
        self.stdout.write(self.style.SUCCESS("Boshlang'ich kontent tayyor."))

    def seed_stage_d(self, settings):
        for order, (uz, ru, office) in enumerate(REGIONS, 1):
            values = merge(tr("name", uz, ru), order=order, is_office=office, is_active=True)
            if office:
                values.update(tr("address", settings.address_uz or "", settings.address_ru or ""))
            self.save(Region, {"name_uz": uz}, values)

        for order, (group_uz, group_ru, items) in enumerate(FAQ, 1):
            group = self.save(
                FAQCategory,
                {"name_uz": group_uz},
                merge(tr("name", group_uz, group_ru), order=order),
            )
            for i, (q_uz, q_ru, a_uz, a_ru, home) in enumerate(items, 1):
                self.save(
                    FAQItem,
                    {"category": group, "question_uz": q_uz},
                    merge(
                        tr("question", q_uz, q_ru),
                        tr("answer", a_uz, a_ru),
                        show_on_home=home,
                        order=i,
                    ),
                )

        for order, (uz, ru) in enumerate(DOCUMENT_TYPES, 1):
            self.save(DocumentType, {"name_uz": uz}, merge(tr("name", uz, ru), order=order))
        for order, (uz, ru) in enumerate(LEGAL_CATEGORIES, 1):
            self.save(LegalCategory, {"name_uz": uz}, merge(tr("name", uz, ru), order=order))
        for order, (uz, ru, d_uz, d_ru, url) in enumerate(OFFICIAL_SOURCES, 1):
            self.save(
                OfficialSource,
                {"url": url},
                merge(tr("name", uz, ru), tr("description", d_uz, d_ru), order=order),
            )

    def seed_demo_courses(self):
        category = self.save(
            CourseCategory,
            {"name_uz": "Mehnat muhofazasi"},
            merge(tr("name", "Mehnat muhofazasi", "Охрана труда"), order=1),
        )
        today = dt.date.today()
        for order, (t_uz, t_ru, d_uz, d_ru, a_uz, a_ru) in enumerate(DEMO_COURSES, 1):
            course = self.save(
                Course,
                {"title_uz": t_uz},
                merge(
                    tr("title", t_uz, t_ru),
                    tr("short_description", d_uz, d_ru),
                    tr("audience", a_uz, a_ru),
                    category=category,
                    certificate_validity_months=12,
                    order=order,
                    is_active=True,
                ),
            )
            code = f"DEMO-{today.year}-{order:02d}"
            if not TrainingGroup.objects.filter(code=code).exists():
                start = today + dt.timedelta(days=7 * order)
                TrainingGroup.objects.create(
                    course=course,
                    code=code,
                    start_date=start,
                    end_date=start + dt.timedelta(days=4),
                    seats_total=20,
                    seats_taken=5 * order,
                )
        self.stdout.write(
            self.style.WARNING(
                "NAMUNA kurslar va DEMO- guruhlar qo'shildi: soat, dastur va sanalarni admin'da to'g'rilang."
            )
        )

    def seed_prices(self, services):
        for key, unit, price, minimum, group in DEMO_PRICES:
            service = services.get(key)
            if service is None or PriceRule.objects.filter(service=service).exists():
                continue  # admin'da kiritilgan narxga tegilmaydi
            rule = PriceRule.objects.create(
                service=service, unit=unit, base_price_per_unit=price, min_total=minimum
            )
            for quantity, percent in DEMO_TIERS:
                PriceTier.objects.create(rule=rule, min_quantity=quantity, discount_percent=percent)
            for order, (kind, uz, ru, mult) in enumerate(DEMO_MODIFIERS[group], 1):
                PriceModifier.objects.create(
                    rule=rule, kind=kind, name_uz=uz, name_ru=ru, multiplier=mult, order=order
                )
        self.stdout.write(
            self.style.WARNING(
                "Kalkulyatorga NAMUNA narxlar qo'shildi: admin'da haqiqiysiga almashtiring."
            )
        )

    def seed_demo_post(self):
        from django.utils import timezone

        from apps.blog.models import BlogCategory, Post

        category = self.save(
            BlogCategory,
            {"slug_uz": "namuna"},
            merge(tr("name", "Namuna bo'lim", "Пример раздела"), is_active=True),
        )
        self.save(
            Post,
            {"slug_uz": "namuna-maqola"},
            merge(
                tr("title", "NAMUNA: maqola sahifasi", "ПРИМЕР: страница статьи"),
                tr(
                    "excerpt",
                    "Blog sahifalarini ko'rish uchun namuna. Haqiqiy maqola bilan almashtiring.",
                    "Пример для просмотра страниц блога. Замените настоящей статьёй.",
                ),
                tr(
                    "body",
                    "<p>Bu matn faqat sahifa ko'rinishini tekshirish uchun.</p>",
                    "<p>Этот текст только для проверки вида страницы.</p>",
                ),
                category=category,
                status=Post.Status.PUBLISHED,
                published_at=timezone.now(),
            ),
        )

    def seed_demo_certificate(self):
        """Neytral ma'lumotli bitta o'qitish sertifikati: /verify/ va PDF ko'rinishini tekshirish uchun."""
        from apps.certificates import services as cert_services
        from apps.certificates.models import Certificate
        from apps.registry.models import Organization, Person, TrainingParticipation

        group = TrainingGroup.objects.filter(code__startswith="DEMO-").order_by("code").first()
        if group is None:
            return
        organization, _created = Organization.objects.get_or_create(
            inn="000000000", defaults={"name": '"Namuna korxona" MChJ'}
        )
        person, _created = Person.objects.get_or_create(
            last_name="Namunaviy",
            first_name="Tinglovchi",
            organization=organization,
            defaults={"birth_date": dt.date(1990, 1, 1)},
        )
        participation, _created = TrainingParticipation.objects.get_or_create(
            group=group, person=person, defaults={"exam_score": 90, "passed": True}
        )
        cert = Certificate.objects.filter(participation=participation).first()
        if cert is None:
            cert = cert_services.issue(
                cert_services.create_training_draft(participation), render=False
            )
            try:
                cert_services.attach_pdf(cert)
            except Exception as exc:  # noqa: BLE001 — PDF dvigateli lokalda bo'lmasligi mumkin
                self.stdout.write(
                    self.style.WARNING(f"PDF yaratilmadi ({exc}). Sertifikat PDFsiz.")
                )
        self.stdout.write(
            self.style.WARNING(
                f"DEMO sertifikat № {cert.number}: /verify/{cert.verify_token}/ "
                "(prod bazaga qo'shmang)."
            )
        )
