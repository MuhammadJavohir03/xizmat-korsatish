from django.shortcuts import render
from django.utils.translation import gettext as _

from apps.industries.models import Industry

from .models import ClientLogo, Testimonial


def client_list(request):
    context = {
        "logos": ClientLogo.objects.filter(is_active=True),
        "testimonials": Testimonial.objects.filter(is_active=True),
        "industries": Industry.objects.filter(is_active=True),
        "crumbs": [(_("Mijozlar"), "")],
    }
    return render(request, "clients/list.html", context)
