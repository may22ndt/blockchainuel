from django.core.management.base import BaseCommand

from medicine.services.blockchain_reconciliation_service import BlockchainReconciliationService


class Command(BaseCommand):
    help = "Update medicine current state from already persisted blockchain events."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=1000)
        parser.add_argument("--dry-run", action="store_true")
        parser.add_argument(
            "--quiet-if-idle",
            action="store_true",
            help="Do not print anything when no medicine state changed.",
        )

    def handle(self, *args, **options):
        payload = BlockchainReconciliationService().reconcile_status_events(
            limit=options["limit"],
            dry_run=options["dry_run"],
        )
        if not options["quiet_if_idle"] or self._has_activity(payload):
            self.stdout.write(
                "events={events} matched_medicines={matched_medicines} "
                "updated={updated} skipped={skipped} dry_run={dry_run}".format(**payload)
            )

    def _has_activity(self, payload):
        return any(payload.get(field, 0) for field in ("updated", "skipped"))
