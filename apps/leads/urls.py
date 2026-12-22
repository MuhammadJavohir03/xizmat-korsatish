from django.urls import path
from django.utils.translation import pgettext_lazy

from . import views

app_name = "leads"

urlpatterns = [
    path(pgettext_lazy("url", "ariza/"), views.submit, name="submit"),
    path(pgettext_lazy("url", "ariza/rahmat/"), views.thanks, name="thanks"),
    path(pgettext_lazy("url", "narx-kalkulyatori/"), views.calculator, name="calculator"),
    path(
        pgettext_lazy("url", "narx-kalkulyatori/hisoblash/"),
        views.calculate,
        name="calculate",
    ),
]
