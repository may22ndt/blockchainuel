from django.core.management.base import BaseCommand

from medicine.services.blockchain_job_service import BlockchainJobService


class Command(BaseCommand):
    help = "Process pending blockchain write jobs."

    def add_arguments(self, parser):
        parser.add_argument("--limit", type=int, default=20)
        parser.add_argument("--once", action="store_true", help="Process one batch and exit.")
        parser.add_argument("--poll-interval", type=int, default=10)
        parser.add_argument(
            "--quiet-if-idle",
            action="store_true",
            help="Do not print anything when there are no jobs or failures.",
        )

    def handle(self, *args, **options):
        service = BlockchainJobService()
        while True:
            summary = service.process_pending(limit=options["limit"])
            if not options["quiet_if_idle"] or self._has_activity(summary):
                self.stdout.write(
                    "processed={processed} synced={synced} failed={failed}".format(**summary)
                )
            if options["once"]:
                break
            import time

            time.sleep(options["poll_interval"])

    def _has_activity(self, summary):
        return any(summary.get(field, 0) for field in ("processed", "synced", "failed"))
