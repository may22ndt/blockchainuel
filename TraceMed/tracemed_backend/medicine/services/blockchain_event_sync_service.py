from django.conf import settings

from ..repository import (
    BlockchainHashRepository,
    BlockchainSyncStateRepository,
    MedicineRepository,
)
from .blockchain_service import BLOCKCHAIN_EVENT_NAMES, BlockchainService


class BlockchainEventSyncService:
    sync_key = "all_contract_events"

    def __init__(
        self,
        blockchain_service=None,
        event_repository=None,
        medicine_repository=None,
        state_repository=None,
        chunk_size=None,
        deployment_block=None,
        confirmations=None,
    ):
        self.blockchain_service = blockchain_service or BlockchainService()
        self.event_repository = event_repository or BlockchainHashRepository()
        self.medicine_repository = medicine_repository or MedicineRepository()
        self.state_repository = state_repository or BlockchainSyncStateRepository()
        self.chunk_size = max(
            1,
            int(chunk_size or getattr(settings, "BLOCKCHAIN_EVENT_CHUNK_SIZE", 10)),
        )
        self.deployment_block = int(
            deployment_block
            if deployment_block is not None
            else getattr(settings, "BLOCKCHAIN_DEPLOYMENT_BLOCK", 0)
        )
        self.confirmations = max(
            0,
            int(
                confirmations
                if confirmations is not None
                else getattr(settings, "BLOCKCHAIN_EVENT_CONFIRMATIONS", 2)
            ),
        )
        self._lot_medicine_cache = {}

    def sync_events(
        self,
        from_block=None,
        to_block="latest",
        dry_run=False,
        max_chunks=None,
        event_names=None,
    ):
        start_block = self._resolve_from_block(from_block)
        target_block = self._resolve_to_block(to_block)
        event_names = tuple(event_names or BLOCKCHAIN_EVENT_NAMES)

        summary = {
            "from_block": start_block,
            "to_block": target_block,
            "last_scanned_block": None,
            "chunks": 0,
            "fetched": 0,
            "created": 0,
            "existing": 0,
            "unmatched_lots": 0,
            "dry_run": dry_run,
            "events": [],
        }
        if start_block > target_block:
            return summary

        chunk_start = start_block
        while chunk_start <= target_block:
            if max_chunks is not None and summary["chunks"] >= int(max_chunks):
                break

            chunk_end = min(chunk_start + self.chunk_size - 1, target_block)
            events = self.blockchain_service.get_events(
                from_block=chunk_start,
                to_block=chunk_end,
                event_names=event_names,
            )
            summary["chunks"] += 1
            summary["fetched"] += len(events)

            for event in events:
                payload = self._event_document(event)
                if payload.get("lot_id") is not None and not payload.get("medicine_id"):
                    summary["unmatched_lots"] += 1
                summary["events"].append(payload)

                if dry_run:
                    continue
                if self.event_repository.upsert_event(payload):
                    summary["created"] += 1
                else:
                    summary["existing"] += 1

            summary["last_scanned_block"] = chunk_end
            if not dry_run:
                self.state_repository.save_checkpoint(self.sync_key, chunk_end)
            chunk_start = chunk_end + 1

        return summary

    def sync_status_events(self, from_block=None, to_block="latest", dry_run=False):
        return self.sync_events(
            from_block=from_block,
            to_block=to_block,
            dry_run=dry_run,
            event_names=("CapNhatTrangThai",),
        )

    def _resolve_from_block(self, from_block):
        if from_block is not None:
            return int(from_block)

        state = self.state_repository.get_state(self.sync_key)
        if state and state.get("last_scanned_block") is not None:
            return int(state["last_scanned_block"]) + 1

        latest_event = self.event_repository.find_latest_event()
        if latest_event and latest_event.get("block_number") is not None:
            return int(latest_event["block_number"])
        return self.deployment_block

    def _resolve_to_block(self, to_block):
        if to_block != "latest":
            return int(to_block)
        self.blockchain_service.get_contract()
        latest_block = int(self.blockchain_service.web3.eth.block_number)
        return max(self.deployment_block, latest_block - self.confirmations)

    def _event_document(self, event):
        payload = dict(event)
        payload.setdefault("event_name", "UnknownEvent")
        payload["event_uid"] = self._event_uid(payload)

        medicine = self._medicine_for_event(payload)
        if medicine:
            payload["medicine_id"] = str(medicine.get("_id"))
            payload["batch_number"] = medicine.get("batch_number")
            payload["medicine_code"] = medicine.get("medicine_code")
        return payload

    def _medicine_for_event(self, payload):
        lot_id = payload.get("blockchain_lot_id") or payload.get("lot_id")
        if lot_id is None:
            return None
        lot_id = int(lot_id)
        if lot_id in self._lot_medicine_cache:
            return self._lot_medicine_cache[lot_id]

        medicine = self.medicine_repository.find_by_blockchain_lot_id(lot_id)
        if medicine is None:
            medicine = self._link_exact_batch_name(lot_id)
        self._lot_medicine_cache[lot_id] = medicine
        return medicine

    def _link_exact_batch_name(self, lot_id):
        try:
            chain_lot = self.blockchain_service.get_batch(lot_id)
        except Exception:
            return None
        batch_number = str(chain_lot.get("name") or "").strip()
        if not batch_number:
            return None
        medicine = self.medicine_repository.find_by_batch_number(batch_number)
        if medicine is None:
            return None
        self.medicine_repository.update_by_id(
            medicine["_id"],
            {"blockchain_lot_id": lot_id},
        )
        medicine["blockchain_lot_id"] = lot_id
        return medicine

    def _event_uid(self, payload):
        tx_hash = payload.get("tx_hash") or "no-tx"
        log_index = payload.get("log_index")
        if log_index is not None:
            return f"{tx_hash}:{log_index}"
        return (
            f"{tx_hash}:{payload.get('block_number')}:{payload.get('event_name')}:"
            f"{payload.get('lot_id')}:{payload.get('stage')}"
        )
