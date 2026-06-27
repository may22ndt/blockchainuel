from django.contrib.auth.models import Group
from django.core.management.base import BaseCommand

from medicine.constants import USER_ROLES


class Command(BaseCommand):
    help = "Create TraceMed auth groups for wallet-based role authorization."

    def handle(self, *args, **options):
        for role in USER_ROLES:
            Group.objects.get_or_create(name=role)

        self.stdout.write(self.style.SUCCESS(
            f"Auth seed completed: {len(USER_ROLES)} wallet roles ready."
        ))
