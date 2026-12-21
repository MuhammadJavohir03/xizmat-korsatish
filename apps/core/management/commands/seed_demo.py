"""Saytning boshlang'ich (qoralama) kontenti: kompaniya rekvizitlari, 4 yo'nalish, ruxsat hujjatlari.

    python manage.py seed_demo

Qayta ishga tushirsa ham takrorlanmaydi (update_or_create). Admin'da o'zgartirilgan matnlar
ustidan yozmaslik uchun mavjud yozuvlar faqat --force bilan yangilanadi.
Kirill ("oz") matnlar saqlashda lotinchadan avtomatik o'giriladi.
"""

import datetime as dt

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.certificates.models import CertificateSettings
from apps.core.models import Feature, Permit, SiteSettings, StaticPage
from apps.industries.models import Industry
from apps.services.models import MeasuredFactor, Service, ServiceDocument, ServiceStep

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
                "Bosim ostida ishlovchi qurilmalarni ko'rik va sinovdan o'tkazish",
                "Осмотр и испытание оборудования, работающего под давлением",
            ),
            tr("short_title", "Bosim ostidagi qurilmalar", "Оборудование под давлением"),
            tr("menu_hint", "Idishlar, resiverlar, kolonnalar", "Сосуды, ресиверы, колонны"),
            tr(
                "short_description",
                "Bosim idishlari, resiverlar, kolonna apparatlari va quvurlarni tashqi va ichki ko'rikdan, "
                "gidravlik sinovdan o'tkazamiz va dalolatnoma rasmiylashtiramiz.",
                "Наружный и внутренний осмотр, гидравлические испытания сосудов, ресиверов, колонн и "
                "трубопроводов с оформлением акта.",
            ),
            tr(
                "objects_text",
                "Bosim idishlari va resiverlar\nKolonna apparatlari\nIssiqlik almashtirgichlar\n"
                "Bug' va issiq suv quvurlari\nAvtoklavlar\nGaz ballonlari",
                "Сосуды и ресиверы\nКолонные аппараты\nТеплообменники\nТрубопроводы пара и горячей воды\n"
                "Автоклавы\nГазовые баллоны",
            ),
            tr(
                "audience",
                "Bosim ostidagi uskunadan foydalanadigan korxonalar",
                "Предприятия с оборудованием под давлением",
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
                "Uskuna pasporti va oldingi dalolatnomalar bilan tanishamiz, muddatni kelishamiz.",
            ),
            (
                "Tashqi va ichki ko'rik",
                "Korpus, payvand choklari, armatura va nazorat-o'lchov asboblari tekshiriladi.",
            ),
            ("Gidravlik sinov", "Sinov bosimi ostida mustahkamlik va zichlik tekshiriladi."),
            (
                "Dalolatnoma",
                "Natijalar dalolatnoma va xulosada rasmiylashtiriladi, keyingi muddat belgilanadi.",
            ),
        ],
        "documents": [
            "Uskuna pasporti",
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
            tr("title", "Qozonlarni ko'rik va sinovdan o'tkazish", "Осмотр и испытание котлов"),
            tr("short_title", "Qozonlar", "Котлы"),
            tr("menu_hint", "Bug' va suv isitish qozonlari", "Паровые и водогрейные котлы"),
            tr(
                "short_description",
                "Bug' va suv isitish qozonlari, ularning armaturasi va xavfsizlik asboblarini ko'rik va sinovdan "
                "o'tkazamiz.",
                "Осмотр и испытание паровых и водогрейных котлов, их арматуры и приборов безопасности.",
            ),
            tr(
                "objects_text",
                "Bug' qozonlari\nSuv isitish qozonlari\nUtilizator qozonlar\nQozon armaturasi va saqlash klapanlari\n"
                "Ta'minot nasoslari va suv sathi ko'rsatkichlari",
                "Паровые котлы\nВодогрейные котлы\nКотлы-утилизаторы\nАрматура и предохранительные клапаны\n"
                "Питательные насосы и указатели уровня",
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
                "Yuk ko'tarish inshootlarini ko'rik va sinovdan o'tkazish",
                "Осмотр и испытание грузоподъёмных сооружений",
            ),
            tr("short_title", "Yuk ko'tarish inshootlari", "Грузоподъёмные сооружения"),
            tr("menu_hint", "Kranlar, ko'targichlar, tallar", "Краны, подъёмники, тали"),
            tr(
                "short_description",
                "Kranlar, ko'targichlar va yuk ilish moslamalarini to'liq texnik ko'rikdan, statik va dinamik "
                "sinovlardan o'tkazamiz.",
                "Полное техническое освидетельствование, статические и динамические испытания кранов, "
                "подъёмников и съёмных грузозахватных приспособлений.",
            ),
            tr(
                "objects_text",
                "Minorali va ko'prikli kranlar\nAvtokranlar va kran-manipulyatorlar\nKo'targichlar (podyomniklar)\n"
                "Tal va lebyodkalar\nYuk ilish moslamalari",
                "Башенные и мостовые краны\nАвтокраны и краны-манипуляторы\nПодъёмники\nТали и лебёдки\n"
                "Грузозахватные приспособления",
            ),
            tr(
                "audience",
                "Kran va ko'targichlardan foydalanadigan korxonalar",
                "Предприятия, эксплуатирующие краны",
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
            ("Ariza va hujjatlar", "Kran pasporti va vaxta jurnali ko'rib chiqiladi."),
            (
                "Ko'rik",
                "Metall konstruksiya, mexanizmlar, arqonlar va xavfsizlik asboblari tekshiriladi.",
            ),
            (
                "Statik va dinamik sinov",
                "Sinov yuki bilan mustahkamlik va mexanizmlar ishlashi tekshiriladi.",
            ),
            ("Dalolatnoma", "Natijalar pasportga yoziladi va dalolatnoma rasmiylashtiriladi."),
        ],
        "documents": [
            "Kran (ko'targich) pasporti",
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
                "Kadrlar malakasini oshirish va qayta tayyorlash",
                "Повышение квалификации и переподготовка кадров",
            ),
            tr("short_title", "Xodimlarni o'qitish", "Обучение персонала"),
            tr("menu_hint", "Malaka oshirish va sertifikat", "Повышение квалификации и сертификат"),
            tr(
                "short_description",
                "Xavfli ishlab chiqarish obyektlari xodimlarini o'qitamiz, imtihon olamiz va QR kod bilan "
                "tekshiriladigan sertifikat beramiz.",
                "Обучаем персонал опасных производственных объектов, принимаем экзамен и выдаём сертификат с "
                "QR-кодом.",
            ),
            tr(
                "objects_text",
                "Mehnat muhofazasi\nSanoat xavfsizligi\nBosim ostidagi idishlarga xizmat ko'rsatuvchi xodimlar\n"
                "Qozon operatorlari\nKran mashinistlari va stropalchilar",
                "Охрана труда\nПромышленная безопасность\nПерсонал, обслуживающий сосуды под давлением\n"
                "Операторы котельных\nКрановщики и стропальщики",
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
        "service": "kadrlar-malakasini-oshirish",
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
        "service": "bosim-ostidagi-qurilmalar",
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
        "service": "qozonlar",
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
        "service": "yuk-kotarish-inshootlari",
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

FACTORS = [
    ("Shovqin", "Шум", "volume-2"),
    ("Tebranish", "Вибрация", "activity"),
    ("Yoritilganlik", "Освещённость", "sun"),
    ("Mikroiqlim", "Микроклимат", "thermometer"),
    ("Havodagi chang", "Пыль в воздухе", "wind"),
    ("Elektromagnit maydon", "Электромагнитное поле", "zap"),
]

ABOUT_BODY = (
    "<p>MAGRUR TEX NAZORAT — bosim ostida ishlovchi qurilmalar, qozonlar va yuk ko'tarish inshootlarini ko'rik "
    "va sinovdan o'tkazadigan, shuningdek kadrlar malakasini oshirish bilan shug'ullanadigan tashkilot.</p>"
    "<p>Har bir yo'nalish bo'yicha davlat ruxsatnomasi yoki tasdiqnomasi bor. Tekshiruv natijalari dalolatnomada, "
    "o'qitish natijalari esa QR kod bilan tekshiriladigan sertifikatda rasmiylashtiriladi.</p>"
    "<p><em>Bu qoralama matn: kompaniya tarixi, jamoa va tajriba haqidagi ma'lumot keyin qo'shiladi.</em></p>"
)
LEGAL_DRAFT = (
    "<p>Matn tayyorlanmoqda. Yakuniy tahrir yurist bilan kelishilgandan keyin joylanadi.</p>"
)


class Command(BaseCommand):
    help = "Boshlang'ich kontentni yaratadi (kompaniya, 4 yo'nalish, ruxsat hujjatlari, sohalar)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--force", action="store_true", help="Mavjud yozuvlarni ham qayta yozish"
        )

    def save(self, model, lookup: dict, values: dict):
        obj = model.objects.filter(**lookup).first()
        if obj and not self.force:
            return obj
        obj = obj or model(**lookup)
        for key, value in values.items():
            setattr(obj, key, value)
        obj.save()
        return obj

    @transaction.atomic
    def handle(self, *args, force=False, **options):
        self.force = force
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
            if not service.steps.exists():
                for i, (title, text) in enumerate(data["steps"], 1):
                    ServiceStep.objects.create(
                        service=service, title_uz=title, text_uz=text, order=i
                    )
            if not service.documents.exists():
                for i, title in enumerate(data["documents"], 1):
                    ServiceDocument.objects.create(service=service, title_uz=title, order=i)
            service.industries.add(*[industries[s] for s in data["industries"]])

        # Ikkinchi darajali xizmat: admin'da yoqilmaguncha saytda ko'rinmaydi.
        self.save(
            Service,
            {"slug_uz": "ish-joylarini-attestatsiyadan-otkazish"},
            merge(
                tr("title", "Ish joylarini attestatsiyadan o'tkazish", "Аттестация рабочих мест"),
                tr(
                    "short_description",
                    "Ish joylaridagi mehnat sharoitlarini o'lchash va baholash.",
                    "Измерение и оценка условий труда на рабочих местах.",
                ),
                icon="clipboard-check",
                illustration="gauge-dial",
                show_factors=True,
                is_primary=False,
                order=10,
                is_active=False,
            ),
        )
        for order, (uz, ru, icon) in enumerate(FACTORS, 1):
            self.save(
                MeasuredFactor, {"name_uz": uz}, merge(tr("name", uz, ru), icon=icon, order=order)
            )

        for order, data in enumerate(PERMITS, 1):
            self.save(
                Permit,
                {"number": data["number"]},
                merge(
                    data["fields"],
                    kind=data["kind"],
                    registry_number=data["registry_number"],
                    valid_from=data["valid_from"],
                    valid_until=data["valid_until"],
                    service=services[data["service"]],
                    order=order,
                    is_active=True,
                ),
            )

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

        self.stdout.write(self.style.SUCCESS("Boshlang'ich kontent tayyor."))
