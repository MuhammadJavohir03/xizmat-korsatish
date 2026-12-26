import io
import zipfile

from django import forms
from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from unfold.admin import TabularInline
from unfold.decorators import action, display

from apps.core.admin_base import TranslatedAdmin
from apps.curriculum.admin import CurriculumModuleInline
from apps.registry import importer
from apps.registry.models import ImportBatch, TrainingParticipation

from .models import Course, CourseCategory, TrainingGroup


@admin.register(CourseCategory)
class CourseCategoryAdmin(TranslatedAdmin):
    list_display = ["name", "order", "is_active"]
    list_editable = ["order", "is_active"]
    fields = ["name", "slug", "order", "is_active"]


@admin.register(Course)
class CourseAdmin(TranslatedAdmin):
    rich_fields = ("description",)
    list_display = [
        "title",
        "category",
        "hours",
        "certificate_validity_months",
        "format",
        "order",
        "is_active",
    ]
    list_editable = ["order", "is_active"]
    list_filter = ["category", "format", "is_active"]
    search_fields = ["title"]
    inlines = [CurriculumModuleInline]
    actions_detail = ["open_plan"]
    fieldsets = [
        (
            None,
            {
                "fields": [
                    "title",
                    "slug",
                    "category",
                    "short_description",
                    "description",
                    "program",
                    "audience",
                ]
            },
        ),
        (
            _("Sertifikat"),
            {
                "fields": [
                    "certificate_title",
                    ("hours", "hours_managers"),
                    "certificate_validity_months",
                    "issued_document",
                ]
            },
        ),
        (_("Narx va format"), {"fields": ["price", "duration", "format"]}),
        (_("Ko'rinish"), {"fields": ["image", "illustration", "order", "is_active"]}),
        (
            _("SEO"),
            {"fields": ["meta_title", "meta_description", "og_image"], "classes": ["collapse"]},
        ),
    ]

    @action(description=_("O'quv rejani ko'rish"), url_path="open-plan", icon="menu_book")
    def open_plan(self, request, object_id):
        return redirect("admin:curriculum_lesson_plan", object_id)


class ParticipationForm(forms.ModelForm):
    """Bo'sh "korxona"/"lavozim" xodim kartasidan olinadi: buni placeholder'da ko'rsatamiz."""

    class Meta:
        model = TrainingParticipation
        fields = ["person", "organization", "position", "exam_score", "exam_date", "passed"]

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        person = getattr(self.instance, "person", None) if self.instance.pk else None
        if "position" in self.fields:
            self.fields["position"].label = _("Lavozimi (boshqa bo'lsa)")
            if person and person.position:
                self.fields["position"].widget.attrs["placeholder"] = person.position
        if "organization" in self.fields:
            self.fields["organization"].label = _("Korxona (boshqa bo'lsa)")


class ParticipationInline(TabularInline):
    model = TrainingParticipation
    form = ParticipationForm
    extra = 0
    fields = [
        "person",
        "on_certificate",
        "organization",
        "position",
        "exam_score",
        "exam_date",
        "passed",
        "certificate_link",
    ]
    readonly_fields = ["on_certificate", "certificate_link"]

    @display(description=_("Sertifikatga tushadi"))
    def on_certificate(self, obj):
        from django.utils.html import format_html

        if not obj.pk:
            return "—"
        org = obj.effective_organization
        return format_html(
            "<strong>{}</strong><br><span style='opacity:.7'>{}</span>",
            org.name if org else "—",
            obj.effective_position or "—",
        )

    autocomplete_fields = ["person", "organization"]
    tab = True

    @display(description=_("Sertifikat"))
    def certificate_link(self, obj):
        from django.utils.html import format_html

        cert = (
            obj.certificates.exclude(status="revoked").order_by("-pk").first() if obj.pk else None
        )
        if not cert:
            return "—"
        url = reverse("admin:certificates_certificate_change", args=[cert.pk])
        return format_html(
            '<a href="{}" class="text-primary-600">{}</a>', url, cert.number or _("Qoralama")
        )


class ImportForm(forms.Form):
    file = forms.FileField(label=_("Excel fayl (.xlsx)"))


class AddPersonForm(forms.Form):
    """Guruhga bitta tinglovchi: xodim kartasi va korxona shu yerning o'zida yaratiladi."""

    last_name = forms.CharField(label=_("Familiya"), max_length=80)
    first_name = forms.CharField(label=_("Ism"), max_length=80)
    middle_name = forms.CharField(label=_("Otasining ismi"), max_length=80, required=False)
    birth_date = forms.DateField(
        label=_("Tug'ilgan sana"),
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    organization = forms.CharField(
        label=_("Korxona"),
        max_length=255,
        help_text=_("Ro'yxatdan tanlang yoki yangi nom yozing: korxona o'zi yaratiladi."),
        widget=forms.TextInput(attrs={"list": "org-list", "autocomplete": "off"}),
    )
    position = forms.CharField(label=_("Lavozimi"), max_length=200, required=False)
    exam_score = forms.IntegerField(label=_("Imtihon bali"), required=False, min_value=0)
    exam_date = forms.DateField(
        label=_("Imtihon sanasi"),
        required=False,
        widget=forms.DateInput(attrs={"type": "date"}),
    )
    passed = forms.BooleanField(label=_("Imtihondan o'tdi"), required=False, initial=True)


@admin.register(TrainingGroup)
class TrainingGroupAdmin(TranslatedAdmin):
    inlines = [ParticipationInline]
    list_display = [
        "code",
        "course",
        "start_date",
        "end_date",
        "status",
        "participants",
        "is_public",
    ]
    list_filter = ["status", "course", "format", "trainer", "is_public"]
    search_fields = ["code", "course__title", "organization__name"]
    autocomplete_fields = ["organization"]
    date_hierarchy = "start_date"
    actions_detail = [
        "open_lessons",
        "open_exam",
        "open_attendance",
        "add_person",
        "import_excel",
        "download_template",
        "issue_all",
        "download_pdf",
        "download_zip",
    ]
    fieldsets = [
        (
            None,
            {
                "fields": [
                    "course",
                    "code",
                    "start_date",
                    "end_date",
                    "status",
                    "format",
                    "location",
                    "organization",
                    "trainer",
                ]
            },
        ),
        (_("O'rinlar"), {"fields": ["seats_total", "seats_taken", "is_public"]}),
        (
            _("Sertifikatdagi imzolar"),
            {
                "fields": [
                    "certificate_date",
                    ("chairman_position", "chairman_name"),
                    ("head_position", "head_name"),
                    ("inspector_position", "inspector_name"),
                ],
                "description": _(
                    "Bo'sh qoldirilsa blanka sozlamasidagi qiymat olinadi (maydonda och rangda "
                    "ko'rinib turadi). Faqat shu guruh uchun boshqacha bo'lsa yozing."
                ),
            },
        ),
    ]

    SIGNATURE_FIELDS = (
        "chairman_position",
        "chairman_name",
        "head_position",
        "head_name",
        "inspector_position",
        "inspector_name",
    )

    def get_form(self, request, obj=None, change=False, **kwargs):
        """Bo'sh imzo maydonida blanka sozlamasidagi qiymat ko'rinadi: qayta yozish shart emas."""
        from apps.certificates.models import CertificateSettings

        form = super().get_form(request, obj, change=change, **kwargs)
        settings = CertificateSettings.load()
        for name in self.SIGNATURE_FIELDS:
            field = form.base_fields.get(name)
            value = getattr(settings, name, "")
            if field is not None and value:
                field.widget.attrs["placeholder"] = value
        return form

    @display(description=_("Tinglovchilar"))
    def participants(self, obj):
        return obj.participations.count()

    def has_issue_permission(self, request, object_id=None):
        return request.user.has_perm("certificates.issue_certificate")

    def has_certificates_permission(self, request, object_id=None):
        # Guruh PDF/ZIP: ichida shaxsiy ma'lumotli sertifikatlar, guruhni ko'rish huquqi yetmaydi.
        return request.user.has_perm("certificates.view_certificate")

    def has_import_permission(self, request, object_id=None):
        # Tinglovchilar ro'yxati registry'ga yoziladi: guruhni tahrirlash huquqi shart emas.
        return request.user.has_perm("registry.add_trainingparticipation")

    def _change_url(self, object_id):
        return reverse("admin:training_traininggroup_change", args=[object_id])

    @action(description=_("Dars rejasi"), url_path="lessons", icon="co_present")
    def open_lessons(self, request, object_id):
        return redirect("admin:curriculum_lesson_group", object_id)

    @action(description=_("Davomat"), url_path="attendance", icon="fact_check")
    def open_attendance(self, request, object_id):
        return redirect("admin:curriculum_lesson_attendance", object_id)

    @action(description=_("Test (QR)"), url_path="exam", icon="quiz")
    def open_exam(self, request, object_id):
        return redirect("admin:curriculum_exam_group", object_id)

    @action(
        description=_("Tinglovchi qo'shish"),
        url_path="add-person",
        icon="person_add",
        permissions=["import"],
    )
    def add_person(self, request, object_id):
        from apps.registry.models import Organization

        group = get_object_or_404(TrainingGroup, pk=object_id)
        form = AddPersonForm(request.POST or None)
        if request.method == "POST" and form.is_valid():
            participation, created = importer.add_person(group, form.cleaned_data)
            name = participation.person.full_name
            if created:
                msg = _("{name} guruhga qo'shildi (yangi xodim kartasi yaratildi).")
            else:
                msg = _("{name} guruhga qo'shildi (mavjud xodim kartasi ishlatildi).")
            messages.success(request, msg.format(name=name))
            if "another" in request.POST:
                # Keyingi tinglovchi ko'pincha shu korxonadan: korxona, lavozim va natija eslab qolinadi.
                keep = ("organization", "position", "exam_date", "passed")
                form = AddPersonForm(initial={k: form.cleaned_data[k] for k in keep})
            else:
                return redirect(self._change_url(object_id) + "#participations-group")
        context = {
            **self.admin_site.each_context(request),
            "title": _("Tinglovchi qo'shish: {code}").format(code=group.code),
            "group": group,
            "form": form,
            "organizations": Organization.objects.filter(is_active=True)
            .order_by("name")
            .values_list("name", flat=True)[:500],
            "members": group.participations.select_related("person", "person__organization"),
            "opts": self.model._meta,
            "back_url": self._change_url(object_id),
            "import_url": reverse("admin:training_traininggroup_import_excel", args=[object_id]),
        }
        return render(request, "admin/training/add_person.html", context)

    @action(description=_("Excel shablon"), url_path="import-template", icon="description")
    def download_template(self, request, object_id):
        response = HttpResponse(
            importer.template_workbook(),
            content_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        )
        response["Content-Disposition"] = 'attachment; filename="tinglovchilar-shablon.xlsx"'
        return response

    @action(
        description=_("Excel import"), url_path="import", icon="upload_file", permissions=["import"]
    )
    def import_excel(self, request, object_id):
        group = get_object_or_404(TrainingGroup, pk=object_id)
        batch = None
        if request.method == "POST" and "confirm" in request.POST:
            batch = get_object_or_404(ImportBatch, pk=request.POST["confirm"], group=group)
            try:
                count = importer.apply(batch)
            except ValueError as exc:
                messages.error(request, str(exc))
            else:
                messages.success(
                    request, _("{count} ta tinglovchi guruhga qo'shildi.").format(count=count)
                )
                return redirect(self._change_url(object_id))
        form = ImportForm(request.POST or None, request.FILES or None)
        if request.method == "POST" and "confirm" not in request.POST and form.is_valid():
            try:
                batch = importer.create_batch(form.cleaned_data["file"], group, request.user)
            except ValueError as exc:
                form.add_error("file", str(exc))
        context = {
            **self.admin_site.each_context(request),
            "title": _("Excel import: {code}").format(code=group.code),
            "group": group,
            "form": form,
            "batch": batch,
            "opts": self.model._meta,
            "back_url": self._change_url(object_id),
            "template_url": reverse(
                "admin:training_traininggroup_download_template", args=[object_id]
            ),
        }
        return render(request, "admin/training/import.html", context)

    @action(
        description=_("O'tganlarga sertifikat berish"),
        url_path="issue-all",
        icon="workspace_premium",
        permissions=["issue"],
    )
    def issue_all(self, request, object_id):
        from apps.certificates import services
        from apps.certificates.pdf import PdfEngineError

        group = get_object_or_404(TrainingGroup, pk=object_id)
        if request.method != "POST":
            pending = [
                p
                for p in group.participations.select_related("person")
                if p.passed and not p.certificates.filter(status="active").exists()
            ]
            context = {
                **self.admin_site.each_context(request),
                "title": _("Sertifikat berish: {code}").format(code=group.code),
                "group": group,
                "pending": pending,
                "opts": self.model._meta,
                "back_url": self._change_url(object_id),
            }
            return render(request, "admin/training/issue_all.html", context)
        try:
            issued = services.issue_group(group, request.user)
        except (ValidationError, PermissionDenied, PdfEngineError) as exc:
            messages.error(request, " ".join(getattr(exc, "messages", [str(exc)])))
        else:
            messages.success(request, _("{count} ta sertifikat berildi.").format(count=len(issued)))
        return redirect(self._change_url(object_id))

    def _group_certificates(self, object_id):
        from apps.certificates.models import Certificate

        group = get_object_or_404(TrainingGroup, pk=object_id)
        certificates = (
            Certificate.objects.filter(participation__group=group, status=Certificate.Status.ACTIVE)
            .exclude(pdf_file="")
            .order_by("number")
        )
        return group, certificates

    @action(
        description=_("Hammasi bitta PDF"),
        url_path="pdf",
        icon="picture_as_pdf",
        permissions=["certificates"],
    )
    def download_pdf(self, request, object_id):
        from apps.certificates.bundle import merged_pdf_response

        group, certificates = self._group_certificates(object_id)
        if not certificates.exists():
            messages.warning(request, _("Bu guruhda PDF'li sertifikat yo'q."))
            return redirect(self._change_url(object_id))
        return merged_pdf_response(certificates, f"{group.code}.pdf")

    @action(
        description=_("PDF'lar (ZIP)"),
        url_path="zip",
        icon="folder_zip",
        permissions=["certificates"],
    )
    def download_zip(self, request, object_id):
        group, certificates = self._group_certificates(object_id)
        if not certificates.exists():
            messages.warning(request, _("Bu guruhda PDF'li sertifikat yo'q."))
            return redirect(self._change_url(object_id))
        return zip_response(certificates, f"{group.code}.zip")


def zip_response(certificates, filename: str) -> HttpResponse:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as archive:
        for cert in certificates:
            name = cert.data.get("holder_name") or cert.data.get("equipment_name") or ""
            safe = "".join(ch if ch.isalnum() else "_" for ch in name)[:60].strip("_")
            with cert.pdf_file.open("rb") as fh:
                archive.writestr(f"{cert.number}_{safe}.pdf", fh.read())
    response = HttpResponse(buf.getvalue(), content_type="application/zip")
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response
