from django.utils import timezone
from pymongo.errors import DuplicateKeyError

from ..constants import DEFAULT_MEDICINE_STATUS
from ..repository import MedicineRepository
from .blockchain_job_service import BlockchainJobService
from .blockchain_service import is_blockchain_enabled
from .results import ServiceResult


class DuplicateMedicineBatch(Exception):
    pass


class MedicineRolePermissionDenied(Exception):
    pass


class MedicineService:
    def __init__(self, repository=None):
        self.repository = repository or MedicineRepository()

    def create_medicine(self, validated_data, actor_roles=None):
        data = dict(validated_data)
        data.setdefault("status", DEFAULT_MEDICINE_STATUS)
        data.setdefault("blockchain_hash", "")
        data.setdefault(
            "blockchain_sync_status",
            "pending" if is_blockchain_enabled() else "disabled",
        )
        data.setdefault("blockchain_error", "")
        data["timestamp"] = timezone.now()

        if (
            is_blockchain_enabled()
            and actor_roles is not None
            and "manufacturer" not in set(actor_roles)
        ):
            raise MedicineRolePermissionDenied(
                "Only a manufacturer can create a blockchain lot"
            )

        if self.repository.find_by_batch_number(data["batch_number"]):
            raise DuplicateMedicineBatch("Medicine batch_number already exists")

        try:
            medicine_id = self.repository.create(data)
        except DuplicateKeyError as exc:
            raise DuplicateMedicineBatch(self._duplicate_message(exc)) from exc

        response_data = {"id": medicine_id}
        if not is_blockchain_enabled():
            return ServiceResult(response_data, "Medicine added successfully")

        job_id = BlockchainJobService(medicine_repository=self.repository).enqueue_create_lot(
            medicine_id,
            data,
        )
        blockchain_update = {
            "blockchain_sync_status": "pending",
            "blockchain_error": "",
            "blockchain_job_id": job_id,
        }
        self.repository.update_by_id(medicine_id, blockchain_update)
        response_data.update(blockchain_update)
        return ServiceResult(response_data, "Medicine added; blockchain sync queued")

    def _duplicate_message(self, exc):
        key_pattern = (getattr(exc, "details", None) or {}).get("keyPattern", {})
        if "medicine_code" in key_pattern:
            return "Medicine medicine_code already exists"
        if "batch_number" in key_pattern:
            return "Medicine batch_number already exists"
        return "Medicine batch_number or medicine_code already exists"
