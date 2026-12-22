from django.urls import path
from django.utils.translation import pgettext_lazy

from . import views

app_name = "training"

urlpatterns = [
    path("", views.course_list, name="list"),
    path(pgettext_lazy("url", "jadval/"), views.schedule, name="schedule"),
    path("<slug:slug>/", views.course_detail, name="detail"),
]
