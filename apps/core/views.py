from django.http import HttpResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache


def home(request):
    # Vaqtinchalik: to'liq bosh sahifa c) bosqichida.
    return render(request, "core/home.html")


@never_cache
def healthz(request):
    """Docker/nginx uchun sog'liq tekshiruvi."""
    return HttpResponse("ok", content_type="text/plain")


def ratelimited(request, exception=None):
    """django-ratelimit bloklaganda (RATELIMIT_VIEW) va admin login cheklovida."""
    return render(request, "429.html", status=429)
