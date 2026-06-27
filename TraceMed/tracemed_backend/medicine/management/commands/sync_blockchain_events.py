from django.core.management.base import BaseCommand, CommandError

from medicine.services.blockchain_event_sync_service import BlockchainEventSyncService


class Command(BaseCommand):
    help = "Sync all supported smart-contract events into MongoDB."

    def add_arguments(self, parser):
        parser.add_argument(
            "--from-block",
            type=int,
            default=None,
            help=(
                "Start block. Defaults to the saved checkpoint or "
                "BLOCKCHAIN_DEPLOYMENT_BLOCK."
            ),
        )
        parser.add_argument(
            "--to-block",
            default="latest",
            help="End block number or 'latest'.",
        )
        parser.add_argument(
            "--dry-run",
            action="store_true",
            help="Read and print summary without writing MongoDB.",
        )
        parser.add_argument(
            "--max-chunks",
            type=int,
            default=None,
            help="Maximum chunks to scan in this run.",
        )
        parser.add_argument(
            "--quiet-if-idle",
            action="store_true",
            help="Do not print anything when no events were found or written.",
        )

    def handle(self, *args, **options):
        to_block = self._parse_to_block(options["to_block"])

        try:
            payload = BlockchainEventSyncService().sync_events(
                from_block=options["from_block"],
                to_block=to_block,
                dry_run=options["dry_run"],
                max_chunks=options["max_chunks"],
            )
        except Exception as exc:
            raise CommandError(f"Cannot sync blockchain events: {exc}") from exc

        if not options["quiet_if_idle"] or self._has_activity(payload):
            self.stdout.write(
                "Blockchain event sync completed: "
                f"from_block={payload['from_block']}, to_block={payload['to_block']}, "
                f"fetched={payload['fetched']}, created={payload['created']}, "
                f"existing={payload['existing']}, unmatched_lots={payload['unmatched_lots']}, "
                f"chunks={payload['chunks']}, last_scanned={payload['last_scanned_block']}, "
                f"dry_run={payload['dry_run']}."
            )

    def _parse_to_block(self, value):
        if value == "latest":
            return value
        try:
            return int(value)
        except (TypeError, ValueError) as exc:
            raise CommandError("--to-block must be an integer or 'latest'.") from exc

    def _has_activity(self, payload):
        return any(
            payload.get(field, 0)
            for field in ("fetched", "created", "existing", "unmatched_lots")
        )
