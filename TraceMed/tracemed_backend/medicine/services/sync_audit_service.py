from ..repository import MedicineRepository
from .blockchain_service import (
    BlockchainConfigError,
    BlockchainService,
    BlockchainTransactionError,
)


SYNC_STATUS_KEYS = ("disabled", "pending", "synced", "failed", "skipped", "unknown")
PROBLEM_AUDIT_STATUSES = {
    "sync_failed",
    "missing_lot_id",
    "chain_read_failed",
    "status_mismatch",
}
AUDIT_COUNTER_KEYS = PROBLEM_AUDIT_STATUSES | {"ok"}


class SyncAuditService:
    def __init__(self, medicine_repository=None, blockchain_service=None):
        self.medicine_repository = medicine_repository or MedicineRepository()
        self.blockchain_service = blockchain_service or BlockchainService()

    def audit_medicines(self, check_chain=True, only_problems=False):
        medicines = self.medicine_repository.find_all()
        summary = {
            "total": len(medicines),
            "disabled": 0,
            "pending": 0,
            "synced": 0,
            "failed": 0,
            "skipped": 0,
            "unknown": 0,
            "ok": 0,
            "sync_failed": 0,
            "missing_lot_id": 0,
            "chain_read_failed": 0,
            "status_mismatch": 0,
        }
        items = []

        for medicine in medicines:
            item = self._audit_one(medicine, check_chain)
            sync_status = item["blockchain_sync_status"]
            summary[sync_status if sync_status in SYNC_STATUS_KEYS else "unknown"] += 1
            audit_status = item["audit_status"]
            if audit_status in AUDIT_COUNTER_KEYS:
                summary[audit_status] += 1
            if not only_problems or audit_status in PROBLEM_AUDIT_STATUSES:
                items.append(item)

        return {
            "summary": summary,
            "items": items,
        }

    def _audit_one(self, medicine, check_chain):
        sync_status = medicine.get("blockchain_sync_status") or "disabled"
        if sync_status not in SYNC_STATUS_KEYS:
            sync_status = "unknown"

        item = {
            "medicine_id": str(medicine.get("_id", "")),
            "batch_number": medicine.get("batch_number"),
            "medicine_code": medicine.get("medicine_code"),
            "name": medicine.get("name"),
            "mongo_status": medicine.get("status"),
            "blockchain_sync_status": sync_status,
            "blockchain_lot_id": medicine.get("blockchain_lot_id"),
            "blockchain_hash": medicine.get("blockchain_hash"),
            "blockchain_error": medicine.get("blockchain_error"),
            "blockchain_status": None,
            "audit_status": self._local_audit_status(sync_status),
        }

        if sync_status != "synced":
            return item

        if not check_chain:
            item["audit_status"] = "chain_check_skipped"
            return item

        lot_id = medicine.get("blockchain_lot_id")
        if lot_id in ("", None):
            item["audit_status"] = "missing_lot_id"
            return item

        try:
            chain_payload = self.blockchain_service.get_batch(lot_id)
        except (BlockchainConfigError, BlockchainTransactionError, TypeError, ValueError) as exc:
            item["audit_status"] = "chain_read_failed"
            item["audit_error"] = str(exc)
            return item

        item["blockchain_status"] = chain_payload.get("stage_text")
        if item["mongo_status"] != item["blockchain_status"]:
            item["audit_status"] = "status_mismatch"
        else:
            item["audit_status"] = "ok"
        return item

    def _local_audit_status(self, sync_status):
        if sync_status == "failed":
            return "sync_failed"
        if sync_status in {"disabled", "pending", "skipped"}:
            return sync_status
        if sync_status == "unknown":
            return "unknown"
        return "pending_chain_check"
