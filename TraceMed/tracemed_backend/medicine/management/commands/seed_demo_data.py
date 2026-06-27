from django.core.management import call_command
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = "Deprecated alias for seed_medicines."

    def handle(self, *args, **options):
        self.stdout.write(
            self.style.WARNING(
                "seed_demo_data is deprecated; running seed_medicines instead."
            )
        )
        call_command("seed_medicines", stdout=self.stdout, stderr=self.stderr)
