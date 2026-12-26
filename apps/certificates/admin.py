import datetime as dt

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import path, reverse
from django.utils import timezone
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _
from unfold.admin import ModelAdmin, TabularInline
from unfold.decorators import action, display

from . import services
from .models import Certificate, CertificateSettings, CertificateStatusLog, VerificationLog
from .pdf import BLANKS_DIR, PdfEngineError, render_certificate_html


@admin.register(CertificateSettings)
class CertificateSettingsAdmin(ModelAdmin):
    fieldsets = [
        (
            _("Raqamlash"),
            {
                "fields": [
                    ("number_format_training", "prefix_training"),
                    ("number_format_equipment", "prefix_equipment"),
                ]
            },
        ),
        (
            _("Blanka matnlari"),
            {
                "fields": [
                    "country_text",
                    "title_text",
                    "equipment_title_text",
                    "institution_name",
                    "city_text",
                    "license_text",
                    "curriculum_template",
                    "validity_text",
                    "legal_text",
                    "footer_text",
                ]
            },
        ),
        (
            _("Imzolovchilar (standart)"),
            {
                "fields": [
                    ("chairman_position", "chairman_name"),
                    ("head_position", "head_name"),
                    ("inspector_position", "inspector_name"),
                ]
            },
        ),
        (
            _("Rasmlar"),
            {"fields": ["emblem", "background", "signature_image", "stamp_image", "orientation"]},
        ),
        (_("Tekshirish sahifasi"), {"fields": ["abbreviate_person_name", "show_pdf_download"]}),
    ]
    actions_detail = ["refresh_certificates"]

    def has_add_permission(self, request):
        return False

    def has_issue_permission(self, request, object_id=None):
        return request.user.has_perm("certificates.issue_certificate")

    @action(
        description=_("Blankadan yangilash"),
        url_path="refresh-certificates",
        icon="sync",
        permissions=["issue"],
    )
    def refresh_certificates(self, request, object_id):
        """Hamma sertifikatlardagi blanka matnlarini hozirgi sozlamaga moslash (raqam va QR qoladi)."""
        back_url = reverse("admin:certificates_certificatesettings_change", args=[object_id])
        if request.method == "POST":
            try:
                result = services.refresh_from_blank(request.user)
            except PermissionDenied as exc:
                messages.error(request, str(exc))
                return redirect(back_url)
            messages.success(
                request,
                _(
                    "{updated} ta sertifikat yangilandi, {unchanged} tasi allaqachon mos edi."
                ).format(**result),
            )
            for number, error in result["errors"]:
                messages.error(request, _("№ {number}: {error}").format(number=number, error=error))
            return redirect(back_url)
        settings = CertificateSettings.load()
        pending = [
            cert
            for cert in Certificate.objects.exclude(status=Certificate.Status.REVOKED).order_by(
                "kind", "number", "pk"
            )
            if services.follows_blank(cert)
            and any(
                cert.data.get(key) != value
                for key, value in services.blank_values(cert.kind, cert.data, settings).items()
            )
        ]
        context = {
            **self.admin_site.each_context(request),
            "title": _("Blankadan yangilash"),
            "pending": pending,
            "opts": self.model._meta,
            "back_url": back_url,
        }
        return render(request, "admin/certificates/refresh_blank.html", context)

    def has_delete_permission(self, request, obj=None):
        return False

    def changelist_view(self, request, extra_context=None):
        return redirect(
            reverse(
                "admin:certificates_certificatesettings_change",
                args=[CertificateSettings.load().pk],
            )
        )

    ASSETS = ("emblem", "background", "signature_image", "stamp_image")
    # Yangi dizaynning o'z rasmlari (apps/certificates/blanks/), sozlamalardagi rasmlarga bog'liq emas.
    BLANK_ASSETS = {"v2-fon": "v2/fon.png", "v2-gerb": "v2/gerb.png"}

    def get_urls(self):
        view = self.admin_site.admin_view(self.asset_view)
        return [
            path("asset/<str:name>/", view, name="certificates_certificatesettings_asset"),
            *super().get_urls(),
        ]

    def asset_view(self, request, name):
        """Yopiq papkadagi blanka rasmlari: faqat admin ko'rinishi uchun."""
        if not request.user.has_perm("certificates.view_certificate"):
            raise Http404
        if name in self.BLANK_ASSETS:
            response = FileResponse((BLANKS_DIR / self.BLANK_ASSETS[name]).open("rb"))
            response["Cache-Control"] = "private, max-age=300"
            return response
        if name not in self.ASSETS:
            raise Http404
        field = getattr(CertificateSettings.load(), name)
        if not field:
            raise Http404
        response = FileResponse(field.open("rb"))
        response["Cache-Control"] = "private, max-age=300"
        return response


class StateFilter(admin.SimpleListFilter):
    title = _("muddat")
    parameter_name = "muddat"

    def lookups(self, request, model_admin):
        return [("soon", _("30 kun ichida tugaydi")), ("expired", _("Muddati o'tgan"))]

    def queryset(self, request, queryset):
        today = timezone.localdate()
        if self.value() == "soon":
            return queryset.expiring(30)
        if self.value() == "expired":
            return queryset.filter(status=Certificate.Status.ACTIVE, valid_until__lt=today)
        return queryset


class StatusLogInline(TabularInline):
    model = CertificateStatusLog
    extra = 0
    can_delete = False
    fields = ["changed_at", "from_status", "to_status", "reason", "changed_by"]
    readonly_fields = fields

    def has_add_permission(self, request, obj=None):
        return False


def editor_form_class(kind: str):
    """Muharrir formasi: services.FIELDS ro'yxatidan quriladi (PDF shabloni ham shu kalitlarni ishlatadi)."""
    attrs = {}
    for key, label, kind_ in services.FIELDS[kind]:
        if kind_ == "text":
            field = forms.CharField(
                label=label, required=False, widget=forms.Textarea(attrs={"rows": 3})
            )
        elif kind_ == "date":
            field = forms.DateField(
                label=label, required=False, widget=forms.DateInput(attrs={"type": "date"})
            )
        elif kind_ == "int":
            field = forms.IntegerField(label=label, required=False, min_value=0)
        else:
            field = forms.CharField(label=label, required=False)
        attrs[key] = field
    return type("CertificateEditorForm", (forms.Form,), attrs)


def form_data(form) -> dict:
    data = {}
    for key, value in form.cleaned_data.items():
        if isinstance(value, dt.date):
            value = value.isoformat()
        data[key] = "" if value is None else value
    return data


class StatusForm(forms.Form):
    to_status = forms.ChoiceField(choices=Certificate.Status.choices)
    reason = forms.CharField(required=False, max_length=300)


@admin.register(Certificate)
class CertificateAdmin(ModelAdmin):
    list_display = [
        "number_display",
        "kind",
        "holder",
        "state_badge",
        "issued_at",
        "valid_until",
        "verification_count",
        "pdf_link",
    ]
    list_filter = ["status", "kind", StateFilter]
    search_fields = ["number", "data__holder_name", "data__serial_number", "data__organization"]
    date_hierarchy = "issued_at"
    inlines = [StatusLogInline]
    actions = ["download_pdf", "download_zip"]
    list_per_page = 50

    # --- ro'yxat ---------------------------------------------------------------------------
    @display(description=_("Raqami"), ordering="number")
    def number_display(self, obj):
        return obj.number or format_html("<em>{}</em>", _("qoralama"))

    @display(description=_("Egasi / uskuna"))
    def holder(self, obj):
        return obj.data.get("holder_name") or obj.data.get("equipment_name", "")

    @display(
        description=_("Holati"),
        label={
            "valid": "success",
            "expired": "warning",
            "suspended": "warning",
            "revoked": "danger",
            "draft": "info",
        },
    )
    def state_badge(self, obj):
        if obj.is_draft:
            return "draft", _("Qoralama")
        labels = {
            "valid": _("Amal qiladi"),
            "expired": _("Muddati o'tgan"),
            "suspended": _("To'xtatilgan"),
            "revoked": _("Bekor qilingan"),
        }
        return obj.public_state, labels[obj.public_state]

    @display(description=_("PDF"))
    def pdf_link(self, obj):
        if not obj.pdf_file:
            return "—"
        return format_html(
            '<a href="{}?download=1" style="font-weight:600;color:#244579">{}</a>',
            self._url("pdf", obj),
            _("Yuklab olish"),
        )

    @admin.action(description=_("Bitta PDF qilib yuklash"))
    def download_pdf(self, request, queryset):
        from .bundle import merged_pdf_response

        queryset = queryset.exclude(pdf_file="").order_by("number")
        if not queryset.exists():
            self.message_user(request, _("Tanlanganlar orasida PDF yo'q."), messages.WARNING)
            return None
        return merged_pdf_response(queryset, "sertifikatlar.pdf")

    @admin.action(description=_("Alohida PDF fayllar (ZIP)"))
    def download_zip(self, request, queryset):
        from apps.training.admin import zip_response

        queryset = queryset.exclude(pdf_file="")
        if not queryset.exists():
            self.message_user(request, _("Tanlanganlar orasida PDF yo'q."), messages.WARNING)
            return None
        return zip_response(queryset, "sertifikatlar.zip")

    # --- huquqlar ----------------------------------------------------------------------------
    def has_add_permission(self, request):
        return False  # sertifikat o'qish natijasi yoki tekshiruvdan yaratiladi

    def has_delete_permission(self, request, obj=None):
        return bool(
            obj and obj.is_draft and request.user.has_perm("certificates.issue_certificate")
        )

    # --- sahifalar ---------------------------------------------------------------------------
    def get_urls(self):
        prefix = f"{self.opts.app_label}_{self.opts.model_name}"
        custom = [
            path(
                "<int:pk>/preview/",
                self.admin_site.admin_view(self.preview_view),
                name=f"{prefix}_preview",
            ),
            path(
                "<int:pk>/status/",
                self.admin_site.admin_view(self.status_view),
                name=f"{prefix}_status",
            ),
            path(
                "<int:pk>/reissue/",
                self.admin_site.admin_view(self.reissue_view),
                name=f"{prefix}_reissue",
            ),
            path("<int:pk>/pdf/", self.admin_site.admin_view(self.pdf_view), name=f"{prefix}_pdf"),
        ]
        return custom + super().get_urls()

    def _url(self, name, cert):
        return reverse(f"admin:certificates_certificate_{name}", args=[cert.pk])

    def change_view(self, request, object_id, form_url="", extra_context=None):
        cert = get_object_or_404(Certificate, pk=object_id)
        if not self.has_view_permission(request, cert):
            raise PermissionDenied
        can_issue = request.user.has_perm("certificates.issue_certificate")
        can_revoke = request.user.has_perm("certificates.revoke_certificate")
        form = None
        if cert.is_draft:
            initial = {k: v for k, v in cert.data.items()}
            form = editor_form_class(cert.kind)(request.POST or None, initial=initial)
            if request.method == "POST":
                if not can_issue:
                    raise PermissionDenied
                if "_delete" in request.POST:
                    cert.delete()
                    messages.success(request, _("Qoralama o'chirildi."))
                    return redirect(reverse("admin:certificates_certificate_changelist"))
                if form.is_valid():
                    services.update_draft(cert, form_data(form), request.user)
                    if "_issue" in request.POST:
                        try:
                            cert = services.issue(cert, request.user)
                        except (ValidationError, PdfEngineError) as exc:
                            messages.error(request, " ".join(getattr(exc, "messages", [str(exc)])))
                        else:
                            messages.success(
                                request,
                                _("Sertifikat berildi: № {number}").format(number=cert.number),
                            )
                    else:
                        messages.success(request, _("Qoralama saqlandi."))
                    return redirect(self._url("change", cert))
        context = {
            **self.admin_site.each_context(request),
            "title": str(cert),
            "opts": self.opts,
            "original": cert,
            "cert": cert,
            "form": form,
            "can_issue": can_issue,
            "can_revoke": can_revoke,
            "preview_url": self._url("preview", cert),
            "status_url": self._url("status", cert),
            "reissue_url": self._url("reissue", cert),
            "pdf_url": self._url("pdf", cert) if cert.pdf_file else "",
            "preview_html": render_certificate_html(cert, for_preview=True),
            "logs": cert.status_logs.select_related("changed_by")[:20],
            "verifications": cert.verifications.all()[:15],
            "successor": cert.replaced_by.order_by("-pk").first(),
            "statuses": Certificate.Status,
            "public_url": (
                request.build_absolute_uri(cert.get_absolute_url()) if cert.verify_token else ""
            ),
            "fields": services.FIELDS[cert.kind],
        }
        return render(request, "admin/certificates/certificate.html", context)

    def preview_view(self, request, pk):
        """Muharrirdagi jonli ko'rinish: formadagi qiymatlar bilan, bazaga yozmasdan."""
        cert = get_object_or_404(Certificate, pk=pk)
        if not self.has_view_permission(request, cert):
            raise PermissionDenied
        if request.method == "POST" and cert.is_draft:
            form = editor_form_class(cert.kind)(request.POST)
            if form.is_valid():
                cert.data = {**cert.data, **form_data(form)}
                cert.data["holder_name"] = services.holder_name(cert.data)
        response = HttpResponse(render_certificate_html(cert, for_preview=True))
        response["Cache-Control"] = "no-store"
        return response

    def status_view(self, request, pk):
        cert = get_object_or_404(Certificate, pk=pk)
        if request.method != "POST":
            raise Http404
        form = StatusForm(request.POST)
        if form.is_valid():
            try:
                services.change_status(
                    cert, form.cleaned_data["to_status"], form.cleaned_data["reason"], request.user
                )
            except (ValidationError, PermissionDenied) as exc:
                messages.error(request, " ".join(getattr(exc, "messages", [str(exc)])))
            else:
                messages.success(request, _("Holat o'zgartirildi."))
        return redirect(self._url("change", cert))

    def reissue_view(self, request, pk):
        cert = get_object_or_404(Certificate, pk=pk)
        if request.method != "POST":
            raise Http404
        try:
            draft = services.start_reissue(cert, request.user)
        except (ValidationError, PermissionDenied) as exc:
            messages.error(request, " ".join(getattr(exc, "messages", [str(exc)])))
            return redirect(self._url("change", cert))
        messages.info(
            request,
            _(
                "Yangi qoralama ochildi. Tuzatib «Saqlash va berish»ni bossangiz, eski sertifikat bekor bo'ladi."
            ),
        )
        return redirect(self._url("change", draft))

    def pdf_view(self, request, pk):
        cert = get_object_or_404(Certificate, pk=pk)
        if not cert.pdf_file or not self.has_view_permission(request, cert):
            raise Http404
        response = FileResponse(cert.pdf_file.open("rb"), content_type="application/pdf")
        disposition = "attachment" if request.GET.get("download") else "inline"
        response["Content-Disposition"] = f'{disposition}; filename="{cert.number}.pdf"'
        return response


@admin.register(VerificationLog)
class VerificationLogAdmin(ModelAdmin):
    list_display = ["created_at", "certificate", "method", "success", "device_type"]
    list_filter = ["success", "method", "device_type"]
    date_hierarchy = "created_at"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
