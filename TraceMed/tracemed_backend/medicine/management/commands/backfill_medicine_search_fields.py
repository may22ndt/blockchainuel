from django.core.management.base import BaseCommand, CommandError

from medicine.repository import MedicineRepository, medicine_search_fields


class Command(BaseCommand):
    help = "Backfill normalized medicine search fields for existing MongoDB documents."

    def handle(self, *args, **options):
        repository = MedicineRepository()
        updated_count = 0

        try:
            medicines = repository.find_all()
            for medicine in medicines:
                repository.update_by_id(
                    medicine["_id"],
                    medicine_search_fields(medicine, partial=False),
                )
                updated_count += 1
        except RuntimeError as exc:
            raise CommandError(
                "Cannot backfill search fields because MongoDB is not available. "
                "Start MongoDB or update MONGO_URI."
            ) from exc

        self.stdout.write(
            self.style.SUCCESS(
                f"Medicine search fields backfilled for {updated_count} documents."
            )
        )
