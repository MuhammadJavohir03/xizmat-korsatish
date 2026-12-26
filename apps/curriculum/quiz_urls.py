from django.urls import path

from . import quiz_views

urlpatterns = [
    path("<str:token>/", quiz_views.start, name="quiz_start"),
    path("<str:token>/savollar/", quiz_views.take, name="quiz_take"),
    path("<str:token>/saqlash/", quiz_views.save, name="quiz_save"),
    path("<str:token>/rasm/<int:question_id>/", quiz_views.image, name="quiz_image"),
]
