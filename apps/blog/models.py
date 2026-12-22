"""Blog: maqolalar, bo'limlar va teglar. Saytda faqat chop etilgan va vaqti kelgan maqolalar chiqadi."""

import math

from django.conf import settings
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.html import strip_tags
from django.utils.translation import gettext_lazy as _

from apps.core.models import OrderedModel, SeoMixin, TimeStampedModel
from apps.core.translit import slugify_any

WORDS_PER_MINUTE = 200


class BlogCategory(OrderedModel):
    slug_source = "name"

    name = models.CharField(_("nomi"), max_length=120)  # [T]
    slug = models.SlugField(_("manzil (slug)"), max_length=100, blank=True, db_index=True)  # [T]

    class Meta(OrderedModel.Meta):
        verbose_name = _("blog bo'limi")
        verbose_name_plural = _("blog bo'limlari")

    def __str__(self):
        return self.name

    def get_absolute_url(self):
        return reverse("blog:category", kwargs={"slug": self.slug})


class Tag(models.Model):
    name = models.CharField(_("nomi"), max_length=60)  # [T]
    slug = models.SlugField(_("manzil (slug)"), max_length=60, unique=True)

    class Meta:
        verbose_name = _("teg")
        verbose_name_plural = _("teglar")
        ordering = ["name"]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify_any(self.name_uz or self.name or "")[:60] or "teg"
        super().save(*args, **kwargs)

    def get_absolute_url(self):
        return reverse("blog:tag", kwargs={"slug": self.slug})


class PostQuerySet(models.QuerySet):
    def published(self):
        return self.filter(status=Post.Status.PUBLISHED, published_at__lte=timezone.now())


class Post(SeoMixin, TimeStampedModel):
    class Status(models.TextChoices):
        DRAFT = "draft", _("Qoralama")
        PUBLISHED = "published", _("Chop etilgan")

    category = models.ForeignKey(
        BlogCategory,
        verbose_name=_("bo'lim"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="posts",
    )
    tags = models.ManyToManyField(Tag, verbose_name=_("teglar"), blank=True, related_name="posts")
    title = models.CharField(_("sarlavha"), max_length=250)  # [T]
    slug = models.SlugField(_("manzil (slug)"), max_length=120, blank=True, db_index=True)  # [T]
    excerpt = models.TextField(
        _("qisqa matn"), blank=True, help_text=_("Ro'yxatda va SEO'da.")
    )  # [T]
    body = models.TextField(_("matn"), blank=True)  # [T] HTML
    cover = models.ImageField(_("muqova"), upload_to="blog/", blank=True)
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("muallif"),
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="posts",
    )
    status = models.CharField(
        _("holati"), max_length=10, choices=Status.choices, default=Status.DRAFT
    )
    published_at = models.DateTimeField(
        _("chop etilgan vaqt"),
        default=timezone.now,
        help_text=_("Kelajakdagi vaqt qo'yilsa maqola o'sha vaqtda chiqadi."),
    )

    objects = PostQuerySet.as_manager()

    class Meta:
        verbose_name = _("maqola")
        verbose_name_plural = _("maqolalar")
        ordering = ["-published_at", "-pk"]

    def __str__(self):
        return self.title

    def get_absolute_url(self):
        return reverse("blog:detail", kwargs={"slug": self.slug})

    @property
    def reading_minutes(self) -> int:
        words = len(strip_tags(self.body or "").split())
        return max(1, math.ceil(words / WORDS_PER_MINUTE))

    @property
    def author_name(self) -> str:
        if not self.author:
            return ""
        return self.author.get_full_name() or ""
