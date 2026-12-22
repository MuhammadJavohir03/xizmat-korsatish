from django import template

from ..forms import LeadForm

register = template.Library()


@register.inclusion_tag("leads/_form.html", takes_context=True)
def lead_form(context, variant="band"):
    """Ariza formasi. Sahifa kontekstida `lead_service` bo'lsa (xizmat sahifasi) qiziqish oldindan tanlanadi."""
    request = context.get("request")
    initial = {"source_url": request.get_full_path()[:500] if request else ""}
    service = context.get("lead_service")
    if service is not None:
        initial["service"] = service.pk
    return {
        "form": LeadForm(initial=initial),
        "variant": variant,
        "request": request,
        "csrf_token": context.get("csrf_token"),
    }


@register.filter
def getfield(form, name):
    return form[name]


@register.filter
def is_multiple(bound_field):
    return getattr(bound_field.field.widget, "allow_multiple_selected", False)
