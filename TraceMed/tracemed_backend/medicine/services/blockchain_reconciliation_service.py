from ..repository import BlockchainHashRepository, MedicineRepository


class BlockchainReconciliationService:
    def __init__(self, event_repository=None, medicine_repository=None):
        self.event_repository = event_repository or BlockchainHashRepository()
        self.medicine_repository = medicine_repository or MedicineRepository()

    def reconcile_status_events(self, limit=1000, dry_run=False):
        # Emit storage stays in BlockchainEventSyncService. This service only
        # projects the already persisted CapNhatTrangThai events into medicines.
        events = self.event_repository.find_events(
            query={"event_name": "CapNhatTrangThai"},
            limit=limit,
        )
        latest_by_medicine = {}
        skipped = 0
        for event in events:
            medicine_id = event.get("medicine_id")
            stage_text = event.get("stage_text")
            if not medicine_id or not stage_text:
                skipped += 1
                continue
            latest_by_medicine[str(medicine_id)] = event

        updated = 0
        updates = []
        for medicine_id, event in latest_by_medicine.items():
            update = {
                "status": event.get("stage_text"),
                "blockchain_hash": event.get("tx_hash"),
                "blockchain_lot_id": event.get("blockchain_lot_id") or event.get("lot_id"),
                "blockchain_sync_status": "synced",
                "blockchain_error": "",
            }
            updates.append({
                "medicine_id": medicine_id,
                "batch_number": event.get("batch_number"),
                "update": update,
            })
            if not dry_run and self._medicine_needs_update(medicine_id, update):
                self.medicine_repository.update_by_id(medicine_id, update)
                updated += 1

        return {
            "events": len(events),
            "matched_medicines": len(latest_by_medicine),
            "updated": updated,
            "skipped": skipped,
            "dry_run": dry_run,
            "updates": updates,
        }

    def _medicine_needs_update(self, medicine_id, update):
        medicine = self.medicine_repository.find_by_id(medicine_id)
        if not medicine:
            return False
        return any(medicine.get(field) != value for field, value in update.items())
