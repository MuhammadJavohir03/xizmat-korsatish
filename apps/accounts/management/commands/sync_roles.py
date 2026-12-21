from django.core.management.base import BaseCommand

from apps.accounts.roles import sync_roles


class Command(BaseCommand):
    help = "Rollarni (Group) yaratadi va apps/accounts/roles.py dagi huquqlarni qo'shadi."

    def handle(self, *args, **options):
        for name, count in sync_roles().items():
            self.stdout.write(f"{name}: +{count} huquq")
        self.stdout.write(self.style.SUCCESS("Rollar sinxronlandi."))
