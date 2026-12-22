"""Ariza yuborish va narx kalkulyatori.

Ariza alohida /ariza/ sahifasida to'ldiriladi: saytdagi hamma "Ariza qoldirish" tugmalari shu yerga olib keladi.
Xizmat sahifasidan kelinsa (?xizmat=<slug>) qiziqish oldindan tanlanadi. Qisqa forma kalkulyator natijasi ostida ham bor.
HTMX bilan yuborilsa forma o'rnida natija (partial) chiqadi, JS bo'lmasa oddiy POST va redirect ishlaydi.
"""

from urllib.parse import urlsplit

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.translation import get_language
from django.utils.translation import gettext as _
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_POST
from django_ratelimit.decorators import ratelimit

from apps.certificates.views import client_ip
from apps.core.crypto import ip_hash
from apps.core.i18n import LANGS
from apps.services.models import Service
from apps.training.models import Course, TrainingGroup

from . import notify, pricing
from .forms import CalculatorForm, LeadForm, default_calculator_form, sign_quote
from .middleware import UTM_FIELDS, UTM_SESSION_KEY
from .models import PriceRule

VARIANTS = {"page", "calc"}


def _variant(request) -> str:
    value = request.POST.get("variant") or request.GET.get("variant")
    return value if value in VARIANTS else "page"


@never_cache
@ratelimit(key="ip", rate=settings.LEAD_RATELIMIT, method="POST", block=True)
def submit(request):
    variant = _variant(request)
    if request.method != "POST":
        initial = {"source_url": _referer_path(request)}
        slug = request.GET.get("xizmat", "")
        service = Service.objects.active().filter(slug=slug).first() if slug else None
        if service is not None:
            initial["service"] = service.pk
        initial.update(_enrollment_initial(request))
        form = LeadForm(initial=initial)
        return render(request, "leads/page.html", {"form": form, **_page_context()})

    form = LeadForm(request.POST)
    if not form.is_valid():
        context = {"form": form, "variant": variant, "quote": form.quote}
        if request.htmx:
            return render(request, "leads/_form.html", context, status=422)
        return render(request, "leads/page.html", {**context, **_page_context()}, status=400)

    if not form.is_bot:  # bot to'ldirgan bo'lsa saqlamaymiz, lekin javob bir xil
        lead = form.save(commit=False)
        lead.language = get_language() or ""
        lead.ip_hash = ip_hash(client_ip(request))
        lead.user_agent = request.META.get("HTTP_USER_AGENT", "")[:300]
        for key, value in request.session.get(UTM_SESSION_KEY, {}).items():
            if key in UTM_FIELDS:
                setattr(lead, key, str(value)[:120])
        lead.save()
        transaction.on_commit(lambda: notify.notify(lead))

    if request.htmx:
        return render(request, "leads/_success.html", {"variant": variant})
    return redirect("leads:thanks")


def _enrollment_initial(request) -> dict:
    """?kurs=<slug>&guruh=<kod>: kurs sahifasidagi "Yozilish" tugmasidan."""
    result = {}
    code = request.GET.get("guruh", "")[:40]
    group = TrainingGroup.objects.upcoming().filter(code=code).first() if code else None
    if group is not None:
        result.update(training_group=group.pk, course=group.course_id)
        return result
    slug = request.GET.get("kurs", "")[:100]
    if slug:
        query = Q()
        for lang in LANGS:
            query |= Q(**{f"slug_{lang}": slug})
        course = Course.objects.filter(query, is_active=True).first()
        if course is not None:
            result["course"] = course.pk
    return result


def _referer_path(request) -> str:
    """Qaysi sahifadan "Ariza qoldirish" bosilgani (faqat shu saytdan bo'lsa)."""
    referer = urlsplit(request.META.get("HTTP_REFERER", ""))
    if referer.netloc != request.get_host():
        return ""
    return (referer.path + (f"?{referer.query}" if referer.query else ""))[:500]


def _page_context():
    return {"crumbs": [(_("Ariza qoldirish"), "")], "hide_lead_band": True}


def thanks(request):
    context = {"crumbs": [(_("Ariza qabul qilindi"), "")], "hide_lead_band": True}
    return render(request, "leads/thanks.html", context)


def _calculator_context(form: CalculatorForm) -> dict:
    quote = None
    if form.is_bound and form.rule is not None and form.is_valid():
        quote = pricing.calculate(
            form.rule, form.cleaned_data["quantity"], form.selected_modifiers()
        )
    lead_form = None
    if quote:
        lead_form = LeadForm(
            initial={
                "calc": sign_quote(quote.as_dict()),
                "service": form.rule.service_id,
                "source_url": reverse("leads:calculator"),
            }
        )
    return {"form": form, "quote": quote, "lead_form": lead_form}


def calculator(request):
    rule_pk = None
    slug = request.GET.get("xizmat")
    if slug:
        rule = PriceRule.objects.filter(service__slug=slug, is_active=True).first()
        rule_pk = rule.pk if rule else None
    form = default_calculator_form(rule_pk)
    context = {
        **_calculator_context(form),
        "crumbs": [(_("Narx kalkulyatori"), "")],
        "hide_lead_band": True,
    }
    return render(request, "leads/calculator.html", context)


@require_POST
def calculate(request):
    form = CalculatorForm(request.POST)
    if request.htmx and request.htmx.trigger_name == "rule" and form.rule is not None:
        # Xizmat almashtirildi: boshqa xizmatning ko'paytuvchilari eski tanlovlarga mos kelmaydi.
        form = default_calculator_form(form.rule.pk, request.POST.get("quantity"))
    context = _calculator_context(form)
    if request.htmx:
        return render(request, "leads/_calculator.html", context)
    return render(
        request,
        "leads/calculator.html",
        {**context, "crumbs": [(_("Narx kalkulyatori"), "")], "hide_lead_band": True},
    )
