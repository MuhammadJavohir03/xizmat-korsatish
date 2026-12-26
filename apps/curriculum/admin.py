from django.contrib import admin
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Sum
from django.shortcuts import redirect
from django.urls import path, reverse
from django.utils.html import format_html
from django.utils.translation import gettext_lazy as _
from unfold.admin import ModelAdmin, TabularInline
from unfold.decorators import action, display

from apps.core.admin_base import RichTextMixin

from . import views
from .models import CurriculumModule, Lesson, LessonMedia, ModuleLesson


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
    list_display = ["title", "hours", "materials", "used_in", "is_active"]
    list_filter = ["is_active", "modules__course"]
    search_fields = ["title", "summary"]
    fields = ["title", "summary", "hours", "body", "notes", "is_active"]
    inlines = [LessonMediaInline]
    actions_detail = ["open_preview"]
    actions = ["make_pdf"]
    warn_unsaved_form = True

    def get_queryset(self, request):
        return (
            super()
            .get_queryset(request)
            .annotate(
                media_count=Count("media", distinct=True),
                plan_count=Count("modules__course", distinct=True),
            )
        )

    @display(description=_("materiallar"), ordering="media_count")
    def materials(self, obj):
        return obj.media_count or "—"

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
