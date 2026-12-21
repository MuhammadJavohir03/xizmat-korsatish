"""/panel/: kelajakdagi ichki tizim uchun rezerv qilingan nomlar fazosi.

Keyin bu yerga xodimlar, loyihalar, davomat, oyliklar va KPI sahifalari qo'shiladi (docs/ROADMAP.md).
Hozir faqat xodimlar uchun bo'sh "tez orada" sahifasi bor.
"""

from django.urls import path

from . import views

app_name = "panel"

urlpatterns = [
    path("", views.index, name="index"),
]
