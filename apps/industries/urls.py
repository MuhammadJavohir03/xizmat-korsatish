from django.urls import path

from . import views

app_name = "industries"

urlpatterns = [
    path("", views.industry_list, name="list"),
    path("<slug:slug>/", views.industry_detail, name="detail"),
]
