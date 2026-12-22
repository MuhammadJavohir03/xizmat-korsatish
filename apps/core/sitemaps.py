"""/sitemap.xml: hamma ommaviy sahifalar uchala tilda, hreflang muqobillari bilan.

/verify/ sahifalari (sertifikat holati) sitemap'ga kirmaydi: ular noindex.
"""

from django.conf import settings
from django.contrib.sitemaps import Sitemap
from django.urls import NoReverseMatch, reverse

from apps.blog.models import BlogCategory, Post
from apps.industries.models import Industry
from apps.legislation.models import LegalDocument
from apps.regions.models import Region
from apps.services.models import Service
from apps.training.models import Course


class BaseSitemap(Sitemap):
    i18n = True
    alternates = True
    # x-default shablonda qo'shiladi (templates/seo/sitemap.xml): Django prefikssiz manzil beradi,
    # bizda esa prefikssiz ichki sahifalar yo'q.
    x_default = False
    protocol = settings.SITE_SCHEME

    def get_domain(self, site=None):
        # So'rovdagi Host emas, sozlamadagi domen: kanonik manzillar bilan bir xil bo'lsin
        return settings.SITE_DOMAIN

    def lastmod(self, item):
        return getattr(item, "updated_at", None)


class StaticViewSitemap(BaseSitemap):
    changefreq = "weekly"

    NAMES = [
        ("core:home", 1.0),
        ("services:list", 0.9),
        ("training:list", 0.9),
        ("training:schedule", 0.7),
        ("certificates:verify", 0.6),
        ("leads:submit", 0.6),
        ("leads:calculator", 0.6),
        ("industries:list", 0.6),
        ("legislation:list", 0.6),
        ("blog:list", 0.6),
        ("faq:list", 0.6),
        ("regions:list", 0.5),
        ("clients:list", 0.5),
        ("core:about", 0.5),
        ("core:contacts", 0.5),
        ("core:licenses", 0.5),
        ("core:privacy", 0.2),
        ("core:terms", 0.2),
        ("core:offer", 0.2),
    ]

    def items(self):
        result = []
        for name, _priority in self.NAMES:
            try:
                reverse(name)
            except NoReverseMatch:  # ilova o'chirilgan
                continue
            result.append(name)
        return result

    def location(self, item):
        return reverse(item)

    def priority(self, item):
        return dict(self.NAMES)[item]

    def lastmod(self, item):
        return None


class ServiceSitemap(BaseSitemap):
    priority = 0.9

    def items(self):
        return Service.objects.active()


class CourseSitemap(BaseSitemap):
    priority = 0.8

    def items(self):
        return Course.objects.filter(is_active=True)


class IndustrySitemap(BaseSitemap):
    priority = 0.5

    def items(self):
        return Industry.objects.filter(is_active=True)


class RegionSitemap(BaseSitemap):
    priority = 0.5

    def items(self):
        return Region.objects.filter(is_active=True)


class LegalDocumentSitemap(BaseSitemap):
    priority = 0.4

    def items(self):
        return LegalDocument.objects.active()


class BlogCategorySitemap(BaseSitemap):
    priority = 0.4

    def items(self):
        return BlogCategory.objects.filter(is_active=True)


class PostSitemap(BaseSitemap):
    priority = 0.6

    def items(self):
        return Post.objects.published()


SITEMAPS = {
    "static": StaticViewSitemap,
    "services": ServiceSitemap,
    "courses": CourseSitemap,
    "industries": IndustrySitemap,
    "regions": RegionSitemap,
    "legislation": LegalDocumentSitemap,
    "blog-categories": BlogCategorySitemap,
    "blog": PostSitemap,
}
