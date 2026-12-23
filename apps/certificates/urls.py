from django.urls import path

from . import views

app_name = "certificates"

urlpatterns = [
    path("", views.manual, name="verify"),
    path("<str:token>/", views.detail, name="detail"),
    path("<str:token>/pdf/", views.pdf, name="pdf"),
    path("<str:token>/rasm/", views.image, name="image"),
]
