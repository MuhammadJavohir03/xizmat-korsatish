"""Sertifikatni tekshirish: QR havolasi va qo'lda qidirish.

Sahifalar qidiruv tizimlariga kirmaydi (noindex), keshlanmaydi (no-store), har urinish jurnalga yoziladi.
Shaxsiy ma'lumotlar (tug'ilgan sana, hujjat raqamlari) hech qachon ko'rsatilmaydi: sahifa faqat
sertifikat berilgan paytdagi `data`dan chiziladi.
"""

import re

from django import forms
from django.conf import settings
from django.db.models import F
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import translation
from django.utils.translation import gettext_lazy as _
from django.views.decorators.cache import never_cache
from django_ratelimit.decorators import ratelimit

from apps.core.crypto import ip_hash
from apps.core.translit import to_latin

from .models import Certificate, CertificateSettings, VerificationLog
from .services import abbreviate_name

TOKEN_RE = re.compile(r"^[A-Za-z0-9_-]{16,43}$")
_MOBILE = re.compile(r"Mobile|Android|iPhone|iPod|Opera Mini|IEMobile", re.I)
_TABLET = re.compile(r"iPad|Tablet|Kindle|Silk|PlayBook", re.I)
_BOT = re.compile(r"bot|crawl|spider|slurp|preview|curl|wget|python-requests|httpx", re.I)


def device_type(user_agent: str) -> str:
    if not user_agent or _BOT.search(user_agent):
        return VerificationLog.Device.BOT
    if _TABLET.search(user_agent):
        return VerificationLog.Device.TABLET
    if _MOBILE.search(user_agent):
        return VerificationLog.Device.MOBILE
    return VerificationLog.Device.DESKTOP


def client_ip(request) -> str:
    value = request.META.get(settings.RATELIMIT_IP_META_KEY) or request.META.get("REMOTE_ADDR", "")
    return value.split(",")[0].strip()


def _log(request, certificate, method, success):
    VerificationLog.objects.create(
        certificate=certificate,
        method=method,
        success=success,
        ip_hash=ip_hash(client_ip(request)),
        device_type=device_type(request.META.get("HTTP_USER_AGENT", "")),
    )
    if certificate is not None and success:
        Certificate.objects.filter(pk=certificate.pk).update(
            verification_count=F("verification_count") + 1
        )


def _private(response):
    response["X-Robots-Tag"] = "noindex, nofollow"
    response["Cache-Control"] = "no-store"
    return response


def normalize(value: str) -> str:
    """Taqqoslash uchun: katta-kichik harf, lotin/kirill, tutuq belgisi va bo'shliqlar farq qilmaydi."""
    value = to_latin(value or "").casefold()
    return re.sub(r"[\s'ʻʼ‘’`\-.№#]", "", value)


STATE_LABELS = {
    "valid": (_("Amal qiladi"), "ok"),
    "expired": (_("Muddati o'tgan"), "warn"),
    "suspended": (_("To'xtatilgan"), "warn"),
    "revoked": (_("Bekor qilingan"), "danger"),
}


def verify_redirect(request, token):
    """QR ichidagi tilsiz manzil: brauzer tiliga qarab /uz|oz|ru/verify/<token>/ ga yo'naltiradi."""
    language = translation.get_language_from_request(request)
    with translation.override(language):
        return redirect(reverse("certificates:detail", args=[token]))


@never_cache
@ratelimit(key="ip", rate="120/m", block=True)  # token terish va jurnalni to'ldirishga qarshi
def detail(request, token):
    certificate = None
    if TOKEN_RE.match(token):
        certificate = Certificate.objects.issued().filter(verify_token=token).first()
    if certificate is None:
        _log(request, None, VerificationLog.Method.QR, False)
        response = render(
            request, "certificates/not_found.html", {"robots_noindex": True}, status=404
        )
        return _private(response)

    manual_token = (
        request.session.pop("verify_manual", None) if hasattr(request, "session") else None
    )
    method = VerificationLog.Method.MANUAL if manual_token == token else VerificationLog.Method.QR
    _log(request, certificate, method, True)
    cfg = CertificateSettings.load()
    data = certificate.data
    label, tone = STATE_LABELS[certificate.public_state]
    context = {
        "certificate": certificate,
        "data": data,
        "state": certificate.public_state,
        "state_label": label,
        "state_tone": tone,
        "holder": (
            abbreviate_name(
                data.get("holder_last_name", ""),
                data.get("holder_first_name", ""),
                data.get("holder_middle_name", ""),
                cfg.abbreviate_person_name,
            )
            if certificate.kind == Certificate.Kind.TRAINING
            else ""
        ),
        "successor": (
            certificate.successor if certificate.status == Certificate.Status.REVOKED else None
        ),
        # Sertifikatning o'zi (rasm) va PDF: faqat amaldagi yoki muddati o'tgan bo'lsa;
        # bekor qilingan / to'xtatilgan sertifikat nusxasi tarqatilmaydi.
        "show_pdf": _can_share(cfg, certificate),
        "robots_noindex": True,
    }
    return _private(render(request, "certificates/detail.html", context))


class ManualVerifyForm(forms.Form):
    number = forms.CharField(label=_("Sertifikat raqami"), max_length=40)
    secret = forms.CharField(
        label=_("Familiya yoki zavod raqami"),
        max_length=80,
        help_text=_(
            "O'quv sertifikati uchun egasining familiyasi, uskuna sertifikati uchun zavod raqami."
        ),
    )
    website = forms.CharField(required=False, label="", widget=forms.HiddenInput)  # honeypot


def find_certificate(number: str, secret: str):
    """Raqam va maxfiy qism (familiya yoki zavod raqami) bo'yicha berilgan sertifikat. Sayt va bot uchun."""
    wanted = normalize(number)
    if not wanted:
        return None
    for certificate in Certificate.objects.issued().filter(
        number__iexact=number.strip().lstrip("№#").strip()
    ):
        if normalize(certificate.number) != wanted:
            continue
        key = (
            "holder_last_name" if certificate.kind == Certificate.Kind.TRAINING else "serial_number"
        )
        if normalize(certificate.data.get(key, "")) == normalize(secret) and normalize(secret):
            return certificate
    return None


@never_cache
@ratelimit(key="ip", rate="10/m", method="POST", block=True)
@ratelimit(key="ip", rate="100/d", method="POST", block=True, group="verify-manual-day")
def manual(request):
    form = ManualVerifyForm(request.POST or None)
    not_found = False
    if request.method == "POST" and form.is_valid():
        if form.cleaned_data["website"]:  # bot
            not_found = True
        else:
            certificate = find_certificate(form.cleaned_data["number"], form.cleaned_data["secret"])
            if certificate is not None:
                # Natija QR bilan bir xil sahifada; jurnalga "qo'lda" deb yozilishi uchun belgi qoldiramiz.
                request.session["verify_manual"] = certificate.verify_token
                return redirect(certificate.get_absolute_url())
            _log(request, None, VerificationLog.Method.MANUAL, False)
            not_found = True
    context = {
        "form": form,
        "not_found": not_found,
        "robots_noindex": True,
        "crumbs": [(_("Sertifikatni tekshirish"), "")],
    }
    return _private(
        render(request, "certificates/verify.html", context, status=404 if not_found else 200)
    )


def _can_share(cfg, certificate) -> bool:
    return (
        cfg.show_pdf_download
        and bool(certificate.pdf_file)
        and certificate.status == Certificate.Status.ACTIVE
    )


def _shared_certificate(token):
    cfg = CertificateSettings.load()
    if not TOKEN_RE.match(token):
        raise Http404
    certificate = Certificate.objects.issued().filter(verify_token=token).first()
    if certificate is None or not _can_share(cfg, certificate):
        raise Http404
    return certificate


@never_cache
def pdf(request, token):
    certificate = _shared_certificate(token)
    _log(request, certificate, VerificationLog.Method.PDF, True)
    response = FileResponse(certificate.pdf_file.open("rb"), content_type="application/pdf")
    disposition = "attachment" if request.GET.get("download") else "inline"
    response["Content-Disposition"] = f'{disposition}; filename="{certificate.number}.pdf"'
    return _private(response)


@never_cache
def image(request, token):
    """Sertifikatning birinchi sahifasi rasm sifatida: tekshirish sahifasida ko'rsatiladi."""
    from .bundle import preview_image

    certificate = _shared_certificate(token)
    data = preview_image(certificate)
    if data is None:
        raise Http404
    return _private(HttpResponse(data, content_type="image/webp"))
