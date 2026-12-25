"""Obunachi korxonaga bog'langanda korxona kartasidagi telefonni yuritish.

- Telefoni bo'sh korxonaga bog'lansa, obunachi raqami kartaga yoziladi (va eslab qolinadi).
- Bog'lash bekor qilinsa yoki obunachi o'chirilsa, faqat bot o'zi yozgan raqam kartadan o'chadi;
  xodim qo'lda yozgan yoki keyin o'zgartirgan telefonga tegilmaydi.
"""

from django.db.models.signals import m2m_changed, pre_delete
from django.dispatch import receiver

from apps.leads.phone import normalize_phone
from apps.registry.models import Organization

from .models import Chat


def fill_phone(chat: Chat, organizations) -> None:
    if not chat.phone or chat.kind != Chat.Kind.PRIVATE:
        return
    for org in organizations:
        if not org.phone.strip():
            org.phone = chat.phone
            org.save(update_fields=["phone", "updated_at"])
            chat.phone_filled.add(org)


def clear_phone(chat: Chat, organizations) -> None:
    filled = set(chat.phone_filled.values_list("pk", flat=True))
    for org in organizations:
        if org.pk not in filled:
            continue
        if chat.phone and normalize_phone(org.phone) == chat.phone:
            org.phone = ""
            org.save(update_fields=["phone", "updated_at"])
        chat.phone_filled.remove(org)


@receiver(m2m_changed, sender=Chat.organizations.through)
def organizations_changed(sender, instance, action, reverse, pk_set, **kwargs):
    if reverse:  # Organization tomonidan o'zgartirish: admin'da yo'q
        return
    if action == "post_add":
        fill_phone(instance, Organization.objects.filter(pk__in=pk_set))
    elif action == "post_remove":
        clear_phone(instance, Organization.objects.filter(pk__in=pk_set))
    elif action == "pre_clear":
        clear_phone(instance, list(instance.organizations.all()))


@receiver(pre_delete, sender=Chat)
def chat_deleted(sender, instance, **kwargs):
    clear_phone(instance, list(instance.organizations.all()))
