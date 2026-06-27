from django.core.management.base import BaseCommand, CommandError

from medicine.repository import (
    BlockchainHashRepository,
    BlockchainJobRepository,
    BlockchainSyncStateRepository,
    MedicineRecordRepository,
    MedicineRepository,
)


class Command(BaseCommand):
    help = "Create or update MongoDB indexes required by TraceMed."

    def handle(self, *args, **options):
        repositories = (
            MedicineRepository(),
            MedicineRecordRepository(),
            BlockchainHashRepository(),
            BlockchainSyncStateRepository(),
            BlockchainJobRepository(),
        )

        try:
            for repository in repositories:
                index_names = repository.create_indexes()
                self.stdout.write(
                    f"{repository.collection_name}: {', '.join(index_names)}"
                )
        except RuntimeError as exc:
            raise CommandError(
                "Cannot create MongoDB indexes because MongoDB is not available. "
                "Start MongoDB or update MONGO_URI."
            ) from exc

        self.stdout.write(self.style.SUCCESS("MongoDB indexes are ready."))
