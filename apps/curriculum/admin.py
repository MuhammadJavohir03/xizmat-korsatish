from pathlib import Path

from django.contrib import admin, messages
from django.core.exceptions import PermissionDenied, ValidationError
from django.core.files import File
from django.db.models import Count, Q
from django.forms.models import BaseInlineFormSet
from django.shortcuts import get_object_or_404, redirect, render
from django.template.loader import render_to_string
from django.urls import path, reverse
from django.utils.html import format_html, strip_tags
from django.utils.text import Truncator
from django.utils.translation import gettext_lazy as _
from unfold.admin import ModelAdmin, TabularInline
from unfold.decorators import action, display
from unfold.widgets import UnfoldAdminCheckboxSelectMultipleWidget, UnfoldAdminTextareaWidget

from apps.core.admin_base import RichTextMixin

from . import builder, documents, quiz, quiz_admin, views
from .models import Choice, Exam, ExamAttempt, Lesson, LessonMedia, Question, Tag, readiness


def media_url(media) -> str:
    return reverse("admin:curriculum_lesson_media", args=[media.pk])


class CardInline(TabularInline):
    """Mavzu sahifasidagi kartochkalar ro'yxati: sudrab tartiblanadi, tahrirlash alohida sahifada."""

    model = LessonMedia
    extra = 0
    fields = ["kind", "title", "preview", "order"]
    readonly_fields = ["kind", "title", "preview"]
    ordering_field = "order"
    hide_ordering_field = True
    show_change_link = True
    verbose_name_plural = _("Kartochkalar (sudrab tartiblang)")

    def has_add_permission(self, request, obj=None):
        return False  # yangi kartochka tepadagi tugmalardan, turiga mos forma bilan

    @display(description=_("ko'rinishi"))
    def preview(self, obj):
        return card_preview(obj)


def card_preview(obj):
    if not obj.pk:
        return "—"
    K = LessonMedia.Kind
    if obj.kind in (K.TEXT, K.NOTE):
        text = " ".join(strip_tags((obj.body or "").replace("<", " <")).split())
        return Truncator(text).chars(140) or "—"
    if obj.kind == K.IMAGE and obj.file:
        return format_html(
            '<a href="{0}" target="_blank"><img src="{0}" alt="" '
            'style="height:56px;max-width:96px;object-fit:cover;border-radius:6px"></a>',
            media_url(obj),
        )
    if obj.kind == K.YOUTUBE and obj.youtube_id:
        return format_html(
            '<a href="{}" target="_blank" rel="noopener"><img src="https://i.ytimg.com/vi/{}/default.jpg" '
            'alt="" style="height:56px;border-radius:6px"></a>',
            obj.url,
            obj.youtube_id,
        )
    if obj.file:
        return format_html('<a href="{}" target="_blank">{}</a>', media_url(obj), obj.filename)
    return obj.local_name or "—"


@admin.register(Tag)
class TagAdmin(ModelAdmin):
    list_display = ["name", "kind", "lesson_count"]
    list_filter = ["kind"]
    search_fields = ["name"]
    fields = ["name", "kind"]

    def get_queryset(self, request):
        return super().get_queryset(request).annotate(n=Count("lessons", distinct=True))

    @display(description=_("mavzular"), ordering="n")
    def lesson_count(self, obj):
        return obj.n


@admin.register(Lesson)
class LessonAdmin(ModelAdmin):
    list_display = [
        "title",
        "hours",
        "ready_badge",
        "card_count",
        "questions_link",
        "used_in",
        "is_active",
    ]
    list_filter = ["is_active", "tags", "modules__course"]
    search_fields = ["title", "summary", "media__title", "media__body"]
    fields = ["title", "summary", "hours", "tags", "notes", "is_active"]
    inlines = [CardInline]
    actions_detail = ["open_preview", "open_questions"]
    actions = ["make_pdf"]
    actions_list = ["import_word"]
    change_form_before_template = "admin/curriculum/_lesson_toolbar.html"
    warn_unsaved_form = True

    def formfield_for_dbfield(self, db_field, request, **kwargs):
        if db_field.name in ("summary", "notes"):
            kwargs["widget"] = UnfoldAdminTextareaWidget(attrs={"rows": 3})
        return super().formfield_for_dbfield(db_field, request, **kwargs)

    def formfield_for_manytomany(self, db_field, request, **kwargs):
        if db_field.name == "tags":
            kwargs["widget"] = UnfoldAdminCheckboxSelectMultipleWidget()
        return super().formfield_for_manytomany(db_field, request, **kwargs)

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .annotate(
                media_count=Count("media", distinct=True),
                plan_count=Count("modules", distinct=True),
                question_count=Count(
                    "questions", filter=Q(questions__is_active=True), distinct=True
                ),
            )
        )

    def changelist_view(self, request, extra_context=None):
        # Tayyorlik belgisi uchun kartochka turlari bitta so'rovda
        self._kinds = {}
        for lesson_id, kind in LessonMedia.objects.values_list("lesson_id", "kind"):
            self._kinds.setdefault(lesson_id, set()).add(kind)
        return super().changelist_view(request, extra_context)

    def render_change_form(self, request, context, add=False, change=False, form_url="", obj=None):
        if obj is not None:
            context["ready"] = readiness(obj)
            context["card_kinds"] = CARD_BUTTONS
            context["card_add"] = reverse("admin:curriculum_lessonmedia_add")
            context["question_add"] = reverse("admin:curriculum_question_add")
        return super().render_change_form(request, context, add, change, form_url, obj)

    @display(description=_("tayyorlik"))
    def ready_badge(self, obj):
        kinds = getattr(self, "_kinds", {}).get(obj.pk, set())
        ready = readiness(obj, kinds, obj.question_count)
        return render_to_string("admin/curriculum/_ready.html", {"ready": ready})

    @display(description=_("kartochkalar"), ordering="media_count")
    def card_count(self, obj):
        return obj.media_count or "—"

    @display(description=_("o'quv rejalarda"), ordering="plan_count")
    def used_in(self, obj):
        return obj.plan_count or "—"

    @display(description=_("test savollari"), ordering="question_count")
    def questions_link(self, obj):
        url = reverse("admin:curriculum_question_changelist") + f"?lesson__id__exact={obj.pk}"
        return format_html('<a href="{}">{}</a>', url, obj.question_count or "+")

    @action(description=_("Test savollari"), url_path="questions", icon="quiz")
    def open_questions(self, request, object_id):
        return redirect(
            reverse("admin:curriculum_question_changelist") + f"?lesson__id__exact={object_id}"
        )

    @action(
        description=_("Word'dan qo'shish"),
        url_path="import-word",
        icon="upload_file",
        permissions=["add"],
    )
    def import_word(self, request):
        return redirect("admin:curriculum_lesson_import")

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
        group = "guruh/<int:group_id>/"
        return [
            path(
                "reja/<int:course_id>/", wrap(builder.course_builder), name="curriculum_lesson_plan"
            ),
            path(
                "reja/taklif/",
                wrap(builder.builder_suggest),
                name="curriculum_lesson_builder_suggest",
            ),
            path(
                "reja/nusxa/", wrap(builder.builder_source), name="curriculum_lesson_builder_source"
            ),
            path("<int:pk>/korish/", wrap(views.lesson_view), name="curriculum_lesson_view"),
            path("fayl/<int:pk>/", wrap(views.media_view), name="curriculum_lesson_media"),
            path("pdf/", wrap(views.export_pdf), name="curriculum_lesson_pdf"),
            path("word/", wrap(views.lesson_import), name="curriculum_lesson_import"),
            path(group, wrap(builder.group_builder), name="curriculum_lesson_group"),
            path(
                f"{group}dars/", wrap(views.present_group), name="curriculum_lesson_present_group"
            ),
            path(f"{group}oflayn/", wrap(views.offline_view), name="curriculum_lesson_offline"),
            path(
                f"{group}davomat/",
                wrap(documents.attendance_view),
                name="curriculum_lesson_attendance",
            ),
            path(
                f"{group}davomat.pdf",
                wrap(documents.attendance_pdf),
                name="curriculum_lesson_attendance_pdf",
            ),
            path(
                f"{group}bayonnoma.pdf",
                wrap(documents.protocol_pdf),
                name="curriculum_lesson_protocol_pdf",
            ),
            path(
                f"{group}hujjatlar.zip",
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


# Mavzu sahifasidagi "kartochka qo'shish" tugmalari: (turi, ikonka)
CARD_BUTTONS = [
    (LessonMedia.Kind.TEXT, "file-text"),
    (LessonMedia.Kind.NOTE, "lightbulb"),
    (LessonMedia.Kind.IMAGE, "image"),
    (LessonMedia.Kind.VIDEO, "film-strip"),
    (LessonMedia.Kind.YOUTUBE, "youtube-logo"),
    (LessonMedia.Kind.LOCAL, "laptop"),
    (LessonMedia.Kind.FILE, "paperclip"),
]

# Kartochka turiga qarab formada faqat kerakli maydon ko'rinadi (Unfold conditional_fields).
_SHOW = {
    "body": ["text", "note"],
    "file": ["image", "video", "file"],
    "url": ["youtube"],
    "local_name": ["local"],
}


@admin.register(LessonMedia)
class CardAdmin(RichTextMixin, ModelAdmin):
    """Kartochka formasi. Menyuda yo'q: mavzu sahifasidan ochiladi va saqlangach o'sha yerga qaytadi."""

    rich_fields = ("body",)
    list_display = ["__str__", "kind", "lesson"]
    list_filter = ["kind"]
    search_fields = ["title", "body", "lesson__title"]
    fields = ["lesson", "kind", "title", "body", "file", "url", "local_name"]
    autocomplete_fields = ["lesson"]
    conditional_fields = {
        name: " || ".join(f"kind == '{k}'" for k in kinds) for name, kinds in _SHOW.items()
    }
    actions_detail = ["copy_to"]

    def has_copy_permission(self, request, object_id=None):
        return self.has_add_permission(request)

    def get_changeform_initial_data(self, request):
        initial = super().get_changeform_initial_data(request)
        kind = request.GET.get("kind")
        if kind in LessonMedia.Kind.values:
            initial["kind"] = kind
        return initial

    def save_model(self, request, obj, form, change):
        if not change:
            last = LessonMedia.objects.filter(lesson=obj.lesson).order_by("-order").first()
            obj.order = (last.order + 1) if last else 0
        super().save_model(request, obj, form, change)

    def _back(self, obj):
        return redirect(
            reverse("admin:curriculum_lesson_change", args=[obj.lesson_id]) + "#kartochkalar"
        )

    def response_add(self, request, obj, post_url_continue=None):
        if "_continue" in request.POST or "_addanother" in request.POST:
            return super().response_add(request, obj, post_url_continue)
        return self._back(obj)

    def response_change(self, request, obj):
        if "_continue" in request.POST or "_addanother" in request.POST:
            return super().response_change(request, obj)
        return self._back(obj)

    def response_delete(self, request, obj_display, obj_id):
        lesson_id = getattr(self, "_deleted_lesson", None)
        if lesson_id:
            return redirect("admin:curriculum_lesson_change", lesson_id)
        return super().response_delete(request, obj_display, obj_id)

    def delete_model(self, request, obj):
        self._deleted_lesson = obj.lesson_id
        super().delete_model(request, obj)

    @action(
        description=_("Boshqa mavzuga nusxa"),
        url_path="copy",
        icon="content_copy",
        permissions=["copy"],
    )
    def copy_to(self, request, object_id):
        card = get_object_or_404(LessonMedia, pk=object_id)
        if request.method == "POST":
            target = Lesson.objects.filter(pk=request.POST.get("lesson") or 0).first()
            if target is None:
                messages.error(request, _("Mavzuni tanlang."))
            else:
                copy_card(card, target)
                messages.success(
                    request,
                    _("Kartochka “%(lesson)s” mavzusiga nusxalandi.") % {"lesson": target.title},
                )
                return redirect("admin:curriculum_lesson_change", target.pk)
        return render(
            request,
            "admin/curriculum/card_copy.html",
            {
                **self.admin_site.each_context(request),
                "title": _("Kartochkani boshqa mavzuga nusxalash"),
                "card": card,
                "lessons": Lesson.objects.exclude(pk=card.lesson_id).order_by("title"),
                "opts": self.model._meta,
            },
        )


def copy_card(card: LessonMedia, lesson: Lesson) -> LessonMedia:
    """Nusxa o'z faylini oladi: asl kartochka o'chirilsa ham nusxa buzilmaydi."""
    last = LessonMedia.objects.filter(lesson=lesson).order_by("-order").first()
    copy = LessonMedia(
        lesson=lesson,
        kind=card.kind,
        title=card.title,
        body=card.body,
        url=card.url,
        local_name=card.local_name,
        order=(last.order + 1) if last else 0,
    )
    if card.file:
        with card.file.open("rb") as fh:
            copy.file.save(Path(card.file.name).name, File(fh), save=False)
    copy.save()
    return copy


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
