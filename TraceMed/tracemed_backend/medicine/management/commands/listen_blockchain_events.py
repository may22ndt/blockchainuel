import time

from django.core.management.base import BaseCommand, CommandError

from medicine.services.blockchain_event_sync_service import BlockchainEventSyncService


class Command(BaseCommand):
    help = "Continuously poll smart contract events and persist them to MongoDB."

    def add_arguments(self, parser):
        parser.add_argument("--poll-interval", type=float, default=15.0)
        parser.add_argument("--max-chunks", type=int, default=100)

    def handle(self, *args, **options):
        poll_interval = max(1.0, options["poll_interval"])
        max_chunks = max(1, options["max_chunks"])
        self.stdout.write(
            self.style.SUCCESS(
                "Blockchain event listener started. Press Ctrl+C to stop."
            )
        )

        try:
            while True:
                payload = BlockchainEventSyncService().sync_events(
                    max_chunks=max_chunks,
                )
                self.stdout.write(
                    "Event poll: "
                    f"chunks={payload['chunks']}, fetched={payload['fetched']}, "
                    f"created={payload['created']}, existing={payload['existing']}, "
                    f"last_scanned={payload['last_scanned_block']}"
                )
                time.sleep(poll_interval)
        except KeyboardInterrupt:
            self.stdout.write(self.style.WARNING("Blockchain event listener stopped."))
        except Exception as exc:
            raise CommandError(f"Blockchain event listener failed: {exc}") from exc
