"""Material o'chirilsa yoki fayli almashtirilsa, eski fayl yopiq papkadan ham o'chadi (disk to'lmasin)."""

from django.db import transaction
from django.db.models.signals import post_delete, pre_save
from django.dispatch import receiver

from .models import LessonMedia


def _delete_later(storage, name):
    if name:
        transaction.on_commit(lambda: storage.exists(name) and storage.delete(name))


@receiver(post_delete, sender=LessonMedia, dispatch_uid="curriculum_media_delete_file")
def delete_file(sender, instance, **kwargs):
    if instance.file:
        _delete_later(instance.file.storage, instance.file.name)


@receiver(pre_save, sender=LessonMedia, dispatch_uid="curriculum_media_replace_file")
def delete_replaced_file(sender, instance, **kwargs):
    if not instance.pk:
        return
    old = LessonMedia.objects.filter(pk=instance.pk).values_list("file", flat=True).first()
    if old and old != instance.file.name:
        _delete_later(instance.file.storage, old)
