from django.core.management.base import BaseCommand, CommandError

from medicine.services.sync_audit_service import PROBLEM_AUDIT_STATUSES, SyncAuditService


class Command(BaseCommand):
    help = "Audit MongoDB medicine sync state against blockchain lot status."

    def add_arguments(self, parser):
        parser.add_argument(
            "--no-chain",
            action="store_true",
            help="Only summarize MongoDB sync fields without reading blockchain lots.",
        )
        parser.add_argument(
            "--only-problems",
            action="store_true",
            help="Print only medicines that need attention.",
        )

    def handle(self, *args, **options):
        try:
            payload = SyncAuditService().audit_medicines(
                check_chain=not options["no_chain"],
                only_problems=options["only_problems"],
            )
        except RuntimeError as exc:
            raise CommandError(
                "Cannot audit blockchain sync because MongoDB is not available. "
                "Start MongoDB or update MONGO_URI."
            ) from exc

        summary = payload["summary"]
        self.stdout.write(
            "Summary: "
            f"total={summary['total']}, synced={summary['synced']}, "
            f"pending={summary['pending']}, failed={summary['failed']}, "
            f"disabled={summary['disabled']}, "
            f"skipped={summary['skipped']}, ok={summary['ok']}, "
            f"mismatch={summary['status_mismatch']}, "
            f"chain_read_failed={summary['chain_read_failed']}"
        )

        for item in payload["items"]:
            audit_status = item["audit_status"]
            style = self.style.WARNING if audit_status in PROBLEM_AUDIT_STATUSES else str
            self.stdout.write(style(
                f"{item['batch_number']} | mongo={item['mongo_status']} | "
                f"chain={item['blockchain_status']} | sync={item['blockchain_sync_status']} | "
                f"audit={audit_status}"
            ))
