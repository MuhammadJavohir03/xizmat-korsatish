from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import FileResponse, Http404, HttpResponse
from django.shortcuts import get_object_or_404, redirect
from django.urls import path, reverse
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _
from unfold.admin import ModelAdmin, TabularInline
from unfold.decorators import action, display

from apps.core.admin_base import TranslatedAdmin
from apps.core.crypto import pii_hash

from . import reports
from .models import (
    Equipment,
    EquipmentType,
    ImportBatch,
    Inspection,
    InspectionAttachment,
    Organization,
    Person,
    TrainingParticipation,
)


@admin.register(Organization)
class OrganizationAdmin(ModelAdmin):
    list_display = ["name", "inn", "contact_person", "phone", "is_active"]
    list_filter = ["is_active"]
    search_fields = ["name", "inn", "contact_person"]
    actions_detail = ["report_xlsx", "report_csv"]

    def _report(self, object_id, kind):
        organization = get_object_or_404(Organization, pk=object_id)
        if kind == "xlsx":
            content, mime, ext = (
                reports.as_xlsx(organization),
                ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"),
                "xlsx",
            )
        else:
            content, mime, ext = reports.as_csv(organization), "text/csv; charset=utf-8", "csv"
        response = HttpResponse(content, content_type=mime)
        response["Content-Disposition"] = (
            f'attachment; filename="hisobot-{organization.inn or organization.pk}.{ext}"'
        )
        return response

    @action(description=_("Hisobot (Excel)"), url_path="report-xlsx", icon="table_view")
    def report_xlsx(self, request, object_id):
        return self._report(object_id, "xlsx")

    @action(description=_("Hisobot (CSV)"), url_path="report-csv", icon="download")
    def report_csv(self, request, object_id):
        return self._report(object_id, "csv")


@admin.register(Person)
class PersonAdmin(ModelAdmin):
    list_display = ["full_name", "organization", "position", "birth_date"]
    list_filter = ["organization"]
    search_fields = ["last_name", "first_name", "middle_name"]
    autocomplete_fields = ["organization"]
    SENSITIVE = ("passport", "pinfl")

    def _can_see_sensitive(self, request):
        return request.user.has_perm("registry.view_sensitive_person")

    def get_fields(self, request, obj=None):
        fields = [
            "last_name",
            "first_name",
            "middle_name",
            "birth_date",
            "position",
            "organization",
        ]
        return fields + list(self.SENSITIVE) if self._can_see_sensitive(request) else fields

    def get_search_results(self, request, queryset, search_term):
        # JShShIR yoki pasport bo'yicha qidirish: shifrlangan maydon emas, uning HMAC'i bilan.
        queryset, may_have_duplicates = super().get_search_results(request, queryset, search_term)
        term = search_term.strip()
        if term and self._can_see_sensitive(request) and any(ch.isdigit() for ch in term):
            digest = pii_hash(term)
            queryset |= self.model.objects.filter(pinfl_hash=digest) | self.model.objects.filter(
                passport_hash=digest
            )
        return queryset, may_have_duplicates

    @display(description=_("F.I.Sh."), ordering="last_name")
    def full_name(self, obj):
        return obj.full_name


@admin.register(EquipmentType)
class EquipmentTypeAdmin(TranslatedAdmin):
    list_display = ["name", "order", "is_active"]
    list_editable = ["order", "is_active"]
    fields = ["name", "order", "is_active"]


@admin.register(Equipment)
class EquipmentAdmin(ModelAdmin):
    list_display = ["name", "equipment_type", "serial_number", "organization", "is_active"]
    list_filter = ["equipment_type", "is_active", "organization"]
    search_fields = ["name", "serial_number", "registration_number", "organization__name"]
    autocomplete_fields = ["organization"]


class AttachmentInline(TabularInline):
    model = InspectionAttachment
    extra = 0
    fields = ["title", "file", "download"]
    readonly_fields = ["download"]

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        if db_field.name == "file":
            # Standart vidjet /media/ havolasini ko'rsatadi; fayl yopiq papkada, havola admin orqali.
            kwargs["widget"] = forms.FileInput
        return super().formfield_for_dbfield(db_field, request, **kwargs)

    @display(description=_("yuklab olish"))
    def download(self, obj):
        if not obj.pk or not obj.file:
            return "—"
        url = reverse("admin:registry_inspection_attachment", args=[obj.pk])
        return format_html('<a href="{}">{}</a>', url, obj.file.name.rsplit("/", 1)[-1])


@admin.register(Inspection)
class InspectionAdmin(ModelAdmin):
    inlines = [AttachmentInline]
    list_display = [
        "equipment",
        "date",
        "inspection_type",
        "result_badge",
        "next_inspection_date",
        "inspector",
    ]
    list_filter = ["result", "inspection_type", "equipment__organization"]
    search_fields = ["equipment__serial_number", "equipment__name", "act_number"]
    autocomplete_fields = ["equipment"]
    date_hierarchy = "date"
    actions_detail = ["issue_certificate"]

    @display(
        description=_("Natija"),
        label={"fit": "success", "conditional": "warning", "unfit": "danger"},
    )
    def result_badge(self, obj):
        return obj.result, obj.get_result_display()

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)

    def get_urls(self):
        custom = [
            path(
                "attachment/<int:pk>/",
                self.admin_site.admin_view(self.attachment_view),
                name="registry_inspection_attachment",
            )
        ]
        return custom + super().get_urls()

    def attachment_view(self, request, pk):
        attachment = get_object_or_404(
            InspectionAttachment.objects.select_related("inspection"), pk=pk
        )
        if not attachment.file or not self.has_view_permission(request, attachment.inspection):
            raise Http404
        try:
            handle = attachment.file.open("rb")
        except FileNotFoundError:
            raise Http404 from None
        response = FileResponse(
            handle, as_attachment=True, filename=attachment.file.name.rsplit("/", 1)[-1]
        )
        response["Cache-Control"] = "private, no-store"
        response["X-Content-Type-Options"] = "nosniff"
        return response

    def has_issue_certificate_permission(self, request, object_id=None):
        return request.user.has_perm("certificates.issue_certificate")

    @action(
        description=_("Sertifikat berish"),
        url_path="issue-certificate",
        icon="workspace_premium",
        permissions=["issue_certificate"],
    )
    def issue_certificate(self, request, object_id):
        from apps.certificates import services
        from apps.certificates.models import Certificate

        inspection = get_object_or_404(Inspection, pk=object_id)
        existing = inspection.certificates.filter(
            status__in=[Certificate.Status.DRAFT, Certificate.Status.ACTIVE]
        ).first()
        if existing:
            messages.info(request, _("Bu tekshiruv uchun sertifikat bor."))
            return redirect(reverse("admin:certificates_certificate_change", args=[existing.pk]))
        try:
            cert = services.create_equipment_draft(inspection, request.user)
        except (ValidationError, PermissionDenied) as exc:
            messages.error(request, " ".join(getattr(exc, "messages", [str(exc)])))
            return redirect(reverse("admin:registry_inspection_change", args=[object_id]))
        return redirect(reverse("admin:certificates_certificate_change", args=[cert.pk]))


@admin.register(TrainingParticipation)
class TrainingParticipationAdmin(ModelAdmin):
    list_display = ["person", "group", "organization", "exam_score", "passed"]
    list_filter = ["passed", "group"]
    search_fields = ["person__last_name", "person__first_name", "group__code"]
    autocomplete_fields = ["person", "organization", "group"]


@admin.register(ImportBatch)
class ImportBatchAdmin(ModelAdmin):
    list_display = ["__str__", "filename", "status", "uploaded_by"]
    list_filter = ["status"]
    readonly_fields = ["group", "filename", "status", "uploaded_by"]
    exclude = ["rows"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
