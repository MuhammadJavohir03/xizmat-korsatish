from django.urls import path
from django.utils.translation import pgettext_lazy

from . import views

app_name = "blog"

urlpatterns = [
    path("", views.post_list, name="list"),
    path(
        pgettext_lazy("url", "kategoriya/<slug:slug>/"),
        views.post_list,
        {"by": "category"},
        name="category",
    ),
    path(pgettext_lazy("url", "teg/<slug:slug>/"), views.post_list, {"by": "tag"}, name="tag"),
    path("<slug:slug>/", views.post_detail, name="detail"),
]
