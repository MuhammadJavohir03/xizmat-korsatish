"""SEO teglari: `{% capture %}` va `{% seo_head %}` (base.html <head> qismi)."""

from django import template
from django.conf import settings
from django.utils.safestring import mark_safe
from django.utils.translation import get_language

from apps.core import seo

register = template.Library()


class CaptureNode(template.Node):
    child_nodelists = ("nodelist",)  # ichidagi {% block %} lar meros olishda topilishi uchun

    def __init__(self, nodelist, name):
        self.nodelist = nodelist
        self.name = name

    def render(self, context):
        # Ichki shablon autoescape bilan render qilingan: qayta qochirish kerak emas
        output = " ".join(self.nodelist.render(context).split())
        context[self.name] = mark_safe(output)  # noqa: S308
        return ""


@register.tag
def capture(parser, token):
    """{% capture as nom %}...{% endcapture %}: ichidagini (bloklar bilan) o'zgaruvchiga yozadi.

    base.html sarlavha va tavsif bloklarini bir marta e'lon qilib, ularni <title>, description
    va OpenGraph teglarida qayta ishlatadi.
    """
    bits = token.split_contents()
    if len(bits) != 3 or bits[1] != "as":
        raise template.TemplateSyntaxError("Foydalanish: {% capture as nom %}…{% endcapture %}")
    nodelist = parser.parse(("endcapture",))
    parser.delete_first_token()
    return CaptureNode(nodelist, bits[2])


@register.filter
def is_default_language(code):
    return code == settings.LANGUAGE_CODE


@register.inclusion_tag("partials/seo_head.html", takes_context=True)
def seo_head(context):
    request = context.get("request")
    company = context.get("company")
    if request is None or company is None:
        return {}
    obj = context.get("seo_object")
    noindex = bool(context.get("robots_noindex"))
    canonical = seo.canonical(request, obj)
    lang = get_language()

    schemas = [seo.organization(company)]
    if request.resolver_match and request.resolver_match.view_name == "core:home":
        schemas.append(seo.website(company))
    if obj is not None:
        schemas.append(seo.for_object(obj, canonical))
    schemas.append(seo.breadcrumbs(context.get("crumbs"), canonical))
    # FAQ sahifasi seo_faq beradi; xizmat, bosh sahifa va kontaktlarda faq_items bor
    faq = context.get("seo_faq") or context.get("faq_items")
    if faq:
        schemas.append(seo.faq_page(faq))

    alternates = [] if noindex else seo.alternates(request, obj)
    return {
        "noindex": noindex,
        "canonical": canonical,
        "alternates": alternates,
        # x-default: asosiy til (uz) manzili
        "x_default": alternates[seo.LANGS.index(settings.LANGUAGE_CODE)][1] if alternates else "",
        "title": context.get("page_title", ""),
        "description": context.get("page_description", ""),
        "image": seo.first_image(obj, company),
        "og_type": (
            "article" if obj is not None and obj._meta.label_lower == "blog.post" else "website"
        ),
        "og_locale": seo.OG_LOCALE.get(lang, "uz_UZ"),
        "site_name": company.name,
        "schemas": [seo.to_json(s) for s in schemas if s],
    }
