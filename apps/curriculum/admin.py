from django.contrib import admin
from django.core.exceptions import PermissionDenied, ValidationError
from django.db.models import Count, Q, Sum
from django.forms.models import BaseInlineFormSet
from django.shortcuts import redirect
from django.urls import path, reverse
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _
from unfold.admin import ModelAdmin, TabularInline
from unfold.decorators import action, display

from apps.core.admin_base import RichTextMixin

from . import documents, quiz, quiz_admin, views
from .models import (
    Choice,
    CurriculumModule,
    Exam,
    ExamAttempt,
    Lesson,
    LessonMedia,
    ModuleLesson,
    Question,
)


def media_url(media) -> str:
    return reverse("admin:curriculum_lesson_media", args=[media.pk])


class LessonMediaInline(TabularInline):
    model = LessonMedia
    extra = 0
    fields = ["kind", "title", "file", "url", "local_name", "preview", "order"]
    readonly_fields = ["preview"]
    ordering_field = "order"
    hide_ordering_field = True
    tab = True
    verbose_name_plural = _("Rasmlar, videolar va fayllar")

    @display(description=_("ko'rinishi"))
    def preview(self, obj):
        if not obj.pk:
            return "—"
        if obj.kind == LessonMedia.Kind.IMAGE and obj.file:
            return format_html(
                '<a href="{0}" target="_blank"><img src="{0}" alt="" '
                'style="height:56px;max-width:96px;object-fit:cover;border-radius:6px"></a>',
                media_url(obj),
            )
        if obj.kind == LessonMedia.Kind.YOUTUBE and obj.youtube_id:
            return format_html(
                '<a href="{}" target="_blank" rel="noopener"><img src="https://i.ytimg.com/vi/{}/default.jpg" '
                'alt="" style="height:56px;border-radius:6px"></a>',
                obj.url,
                obj.youtube_id,
            )
        if obj.file:
            return format_html('<a href="{}" target="_blank">{}</a>', media_url(obj), obj.filename)
        return obj.local_name or "—"


@admin.register(Lesson)
class LessonAdmin(RichTextMixin, ModelAdmin):
    rich_fields = ("body",)
    list_display = ["title", "hours", "materials", "questions_link", "used_in", "is_active"]
    list_filter = ["is_active", "modules__course"]
    search_fields = ["title", "summary"]
    fields = ["title", "summary", "hours", "body", "notes", "is_active"]
    inlines = [LessonMediaInline]
    actions_detail = ["open_preview", "open_questions"]
    actions = ["make_pdf"]
    warn_unsaved_form = True

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .annotate(
                media_count=Count("media", distinct=True),
                plan_count=Count("modules__course", distinct=True),
                question_count=Count("questions", distinct=True),
            )
        )

    @display(description=_("materiallar"), ordering="media_count")
    def materials(self, obj):
        return obj.media_count or "—"

    @display(description=_("test savollari"), ordering="question_count")
    def questions_link(self, obj):
        url = reverse("admin:curriculum_question_changelist") + f"?lesson__id__exact={obj.pk}"
        return format_html('<a href="{}">{}</a>', url, obj.question_count or "+")

    @action(description=_("Test savollari"), url_path="questions", icon="quiz")
    def open_questions(self, request, object_id):
        return redirect(
            reverse("admin:curriculum_question_changelist") + f"?lesson__id__exact={object_id}"
        )

    @display(description=_("o'quv rejalarda"), ordering="plan_count")
    def used_in(self, obj):
        return obj.plan_count or "—"

    @admin.action(description=_("Tanlanganlarni PDF qilish"))
    def make_pdf(self, request, queryset):
        if not views.can_view(request.user):
            raise PermissionDenied
        lessons = views.selected_lessons(queryset.order_by("title").values_list("pk", flat=True))
        return views.pdf_response(lessons, str(_("O'quv materiallari")))

    @action(description=_("Ko'rish"), url_path="preview-lesson", icon="visibility")
    def open_preview(self, request, object_id):
        return redirect("admin:curriculum_lesson_view", object_id)

    def get_urls(self):
        wrap = self.admin_site.admin_view
        return [
            path("reja/<int:course_id>/", wrap(views.plan_view), name="curriculum_lesson_plan"),
            path("<int:pk>/korish/", wrap(views.lesson_view), name="curriculum_lesson_view"),
            path("fayl/<int:pk>/", wrap(views.media_view), name="curriculum_lesson_media"),
            path("pdf/", wrap(views.export_pdf), name="curriculum_lesson_pdf"),
            path("guruh/<int:group_id>/", wrap(views.group_view), name="curriculum_lesson_group"),
            path(
                "guruh/<int:group_id>/dars/",
                wrap(views.present_group),
                name="curriculum_lesson_present_group",
            ),
            path(
                "guruh/<int:group_id>/oflayn/",
                wrap(views.offline_view),
                name="curriculum_lesson_offline",
            ),
            path(
                "guruh/<int:group_id>/davomat/",
                wrap(documents.attendance_view),
                name="curriculum_lesson_attendance",
            ),
            path(
                "guruh/<int:group_id>/davomat.pdf",
                wrap(documents.attendance_pdf),
                name="curriculum_lesson_attendance_pdf",
            ),
            path(
                "guruh/<int:group_id>/bayonnoma.pdf",
                wrap(documents.protocol_pdf),
                name="curriculum_lesson_protocol_pdf",
            ),
            path(
                "guruh/<int:group_id>/hujjatlar.zip",
                wrap(documents.package_zip),
                name="curriculum_lesson_package",
            ),
            path(
                "reja/<int:course_id>/dars/",
                wrap(views.present_course),
                name="curriculum_lesson_present_course",
            ),
            *super().get_urls(),
        ]


class ModuleLessonInline(TabularInline):
    model = ModuleLesson
    extra = 0
    fields = ["lesson", "lesson_hours", "order"]
    readonly_fields = ["lesson_hours"]
    autocomplete_fields = ["lesson"]
    ordering_field = "order"
    hide_ordering_field = True
    verbose_name_plural = _("Bo'limdagi mavzular (sudrab tartiblang)")

    @display(description=_("soat"))
    def lesson_hours(self, obj):
        return obj.lesson.hours if obj.pk else "—"


@admin.register(CurriculumModule)
class CurriculumModuleAdmin(ModelAdmin):
    list_display = ["title", "course", "lesson_count", "hours_total", "order"]
    list_filter = ["course"]
    search_fields = ["title", "course__title"]
    fields = ["course", "title", "description", "order"]
    autocomplete_fields = ["course"]
    inlines = [ModuleLessonInline]
    warn_unsaved_form = True

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .select_related("course")
            .annotate(n=Count("items", distinct=True), h=Sum("items__lesson__hours"))
        )

    @display(description=_("mavzular"), ordering="n")
    def lesson_count(self, obj):
        return obj.n

    @display(description=_("soat"), ordering="h")
    def hours_total(self, obj):
        return obj.h or 0

    def response_post_save_change(self, request, obj):
        return redirect(reverse("admin:training_course_change", args=[obj.course_id]))

    def response_post_save_add(self, request, obj):
        return redirect(reverse("admin:curriculum_curriculummodule_change", args=[obj.pk]))


class CurriculumModuleInline(TabularInline):
    """Kurs sahifasidagi "O'quv reja" tabi: bo'limlar ro'yxati, mavzular bo'lim sahifasida."""

    model = CurriculumModule
    extra = 0
    fields = ["title", "summary", "order"]
    readonly_fields = ["summary"]
    ordering_field = "order"
    hide_ordering_field = True
    show_change_link = True
    tab = True
    verbose_name_plural = _("O'quv reja (bo'limlar)")

    @display(description=_("mavzular"))
    def summary(self, obj):
        if not obj.pk:
            return _("Saqlangandan keyin mavzu qo'shasiz")
        lessons = [item.lesson.title for item in obj.items.select_related("lesson")]
        return format_html(
            '{} · <a href="{}" class="text-primary-600">{} →</a>',
            _("%(n)s ta mavzu, %(h)s soat") % {"n": len(lessons), "h": obj.hours},
            reverse("admin:curriculum_curriculummodule_change", args=[obj.pk]),
            _("mavzularni tahrirlash"),
        )


# --- Test ----------------------------------------------------------------------------------
class ChoiceFormSet(BaseInlineFormSet):
    def clean(self):
        super().clean()
        rows = [
            f.cleaned_data
            for f in self.forms
            if getattr(f, "cleaned_data", None) and not f.cleaned_data.get("DELETE")
        ]
        rows = [r for r in rows if r.get("text")]
        if len(rows) < 2:
            raise ValidationError(_("Kamida 2 ta javob varianti kiriting."))
        if sum(1 for r in rows if r.get("is_correct")) != 1:
            raise ValidationError(_("Aynan bitta javobni to'g'ri deb belgilang."))


class ChoiceInline(TabularInline):
    model = Choice
    formset = ChoiceFormSet
    fields = ["text", "is_correct", "order"]
    ordering_field = "order"
    hide_ordering_field = True
    verbose_name_plural = _("Javob variantlari (bittasi to'g'ri)")

    def get_extra(self, request, obj=None, **kwargs):
        return 0 if obj else 4


@admin.register(Question)
class QuestionAdmin(ModelAdmin):
    list_display = ["short_text", "lesson", "choice_count", "is_active"]
    list_filter = ["is_active", "lesson__modules__course", "lesson"]
    list_editable = ["is_active"]
    search_fields = ["text", "choices__text"]
    fields = ["lesson", "text", "image", "is_active", "order"]
    autocomplete_fields = ["lesson"]
    inlines = [ChoiceInline]
    actions_list = ["import_text"]
    warn_unsaved_form = True

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .select_related("lesson")
            .annotate(n=Count("choices", distinct=True))
        )

    @display(description=_("savol"), ordering="text")
    def short_text(self, obj):
        return str(obj)

    @display(description=_("variantlar"), ordering="n")
    def choice_count(self, obj):
        return obj.n

    @action(
        description=_("Matndan qo'shish"),
        url_path="import-text",
        icon="playlist_add",
        permissions=["add"],
    )
    def import_text(self, request):
        lesson = request.GET.get("lesson__id__exact", "")
        return redirect(
            reverse("admin:curriculum_question_import") + (f"?lesson={lesson}" if lesson else "")
        )

    def get_urls(self):
        wrap = self.admin_site.admin_view
        return [
            path("import/", wrap(quiz_admin.question_import), name="curriculum_question_import"),
            *super().get_urls(),
        ]


class ExamAttemptInline(TabularInline):
    model = ExamAttempt
    extra = 0
    fields = ["name", "started_at", "finished_at", "correct", "total", "score", "passed"]
    readonly_fields = fields
    can_delete = False
    tab = True
    verbose_name_plural = _("Natijalar")

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Exam)
class ExamAdmin(ModelAdmin):
    list_display = ["title", "group", "status", "attempt_count", "passed_count", "created_at"]
    list_filter = ["status", "group__course"]
    search_fields = ["title", "group__code"]
    fields = [
        "group",
        "title",
        "question_count",
        "pass_percent",
        "duration_minutes",
        "shuffle",
        "show_answers",
        "status_info",
    ]
    readonly_fields = ["status_info"]
    autocomplete_fields = ["group"]
    inlines = [ExamAttemptInline]
    actions_detail = ["open_screen", "open_results", "download_paper", "download_key"]

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .select_related("group")
            .annotate(
                n=Count("attempts", distinct=True),
                ok=Count("attempts", filter=Q(attempts__passed=True), distinct=True),
            )
        )

    def save_model(self, request, obj, form, change):
        if not change:
            obj.created_by = request.user
        super().save_model(request, obj, form, change)

    def response_add(self, request, obj, post_url_continue=None):
        if "_continue" in request.POST or "_addanother" in request.POST:
            return super().response_add(request, obj, post_url_continue)
        return redirect("admin:curriculum_exam_screen", obj.pk)

    @display(description=_("holati"))
    def status_info(self, obj):
        if not obj.pk:
            return "—"
        available = quiz.usable_questions(quiz.plan_lesson_ids(obj)).count()
        return format_html(
            "{} · {}",
            obj.get_status_display(),
            _("bazada %(n)s ta yaroqli savol") % {"n": available},
        )

    @display(description=_("topshirgan"), ordering="n")
    def attempt_count(self, obj):
        return obj.n

    @display(description=_("o'tgan"), ordering="ok")
    def passed_count(self, obj):
        return obj.ok

    @action(description=_("Ekranga chiqarish (QR)"), url_path="screen", icon="qr_code_2")
    def open_screen(self, request, object_id):
        return redirect("admin:curriculum_exam_screen", object_id)

    @action(description=_("Natijalar"), url_path="results", icon="leaderboard")
    def open_results(self, request, object_id):
        return redirect("admin:curriculum_exam_results", object_id)

    @action(description=_("Qog'oz varianti (PDF)"), url_path="paper", icon="print")
    def download_paper(self, request, object_id):
        return redirect("admin:curriculum_exam_paper", object_id)

    @action(description=_("Javoblar kaliti (PDF)"), url_path="paper-key", icon="key")
    def download_key(self, request, object_id):
        return redirect(reverse("admin:curriculum_exam_paper", args=[object_id]) + "?key=1")

    def get_urls(self):
        wrap = self.admin_site.admin_view
        return [
            path("<int:pk>/ekran/", wrap(quiz_admin.exam_screen), name="curriculum_exam_screen"),
            path("<int:pk>/jonli/", wrap(quiz_admin.exam_live), name="curriculum_exam_live"),
            path(
                "<int:pk>/natijalar/", wrap(quiz_admin.exam_results), name="curriculum_exam_results"
            ),
            path("<int:pk>/qogoz/", wrap(quiz_admin.exam_paper), name="curriculum_exam_paper"),
            path(
                "guruh/<int:group_id>/", wrap(quiz_admin.group_exam), name="curriculum_exam_group"
            ),
            *super().get_urls(),
        ]
