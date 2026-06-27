from django.utils import timezone

from ..repository import MedicineRecordRepository, MedicineRepository
from .blockchain_job_service import BlockchainJobService
from .blockchain_service import is_blockchain_enabled
from .results import ServiceResult


STATUS_ACTOR_ROLES = {
    "Produced": {"manufacturer"},
    "Inspected": {"inspector"},
    "InTransit": {"logistics"},
    "Delivered": {"pharmacy"},
    "Sold": {"pharmacy"},
    "Cancelled": {"manufacturer"},
}

RECALL_ACTOR_ROLE_BY_STATUS = {
    "Produced": {"manufacturer"},
    "Inspected": {"inspector"},
    "InTransit": {"logistics"},
    "Delivered": {"pharmacy"},
    "Sold": {"pharmacy"},
}

CURRENT_STATE_FIELDS = (
    "status",
    "location",
    "temperature",
    "humidity",
    "quality_status",
    "blockchain_hash",
    "blockchain_lot_id",
    "blockchain_sync_status",
    "blockchain_error",
    "blockchain_job_id",
)


class MedicineBatchNotFound(Exception):
    pass


class RecordRolePermissionDenied(Exception):
    pass


def normalize_document_id(value):
    return "" if value is None else str(value)


def medicine_current_state_update(record_data):
    return {
        field: record_data[field]
        for field in CURRENT_STATE_FIELDS
        if field in record_data and record_data[field] is not None
    }


class RecordService:
    def __init__(self, medicine_repository=None, record_repository=None):
        self.medicine_repository = medicine_repository or MedicineRepository()
        self.record_repository = record_repository or MedicineRecordRepository()

    def create_record(self, validated_data, actor_roles=None):
        data = dict(validated_data)
        medicine = self.medicine_repository.find_by_batch_number(data["batch_number"])
        if not medicine:
            raise MedicineBatchNotFound("Batch not found")
        self._validate_actor_role(data, medicine, actor_roles)

        medicine_id = normalize_document_id(medicine.get("_id"))
        data["medicine_id"] = medicine_id
        if not data.get("medicine_name"):
            data["medicine_name"] = medicine.get("name", "")
        if data.get("blockchain_lot_id") is None:
            data["blockchain_lot_id"] = medicine.get("blockchain_lot_id")
        data.setdefault(
            "blockchain_sync_status",
            "pending" if is_blockchain_enabled() else "disabled",
        )
        data.setdefault("blockchain_error", "")
        data["timestamp"] = timezone.now()

        record_id = self.record_repository.create(data)
        response_data = {"id": record_id}

        if not is_blockchain_enabled():
            self._update_medicine_current_state(medicine_id, data)
            return ServiceResult(response_data, "Record added successfully")

        job_id = BlockchainJobService(
            medicine_repository=self.medicine_repository,
            record_repository=self.record_repository,
        ).enqueue_record_status(medicine_id, record_id, medicine, data)
        blockchain_update = {
            "blockchain_sync_status": "pending",
            "blockchain_error": "",
            "blockchain_job_id": job_id,
        }
        self.record_repository.update_by_id(record_id, blockchain_update)
        self._update_medicine_current_state(medicine_id, blockchain_update)
        response_data.update(blockchain_update)
        return ServiceResult(response_data, "Record added; blockchain sync queued")

    def _validate_actor_role(self, record_data, medicine, actor_roles):
        if not is_blockchain_enabled() or actor_roles is None:
            return

        status = record_data.get("status")
        required_roles = self._required_roles_for_status(status, medicine)
        if not required_roles:
            return

        if not set(actor_roles).intersection(required_roles):
            allowed = ", ".join(sorted(required_roles))
            raise RecordRolePermissionDenied(
                f"Status {status} requires role: {allowed}"
            )

    def _required_roles_for_status(self, status, medicine):
        if status == "Recalled":
            current_status = medicine.get("status")
            required_roles = RECALL_ACTOR_ROLE_BY_STATUS.get(current_status)
            if not required_roles:
                raise RecordRolePermissionDenied(
                    f"Lot status {current_status or 'unknown'} cannot be recalled"
                )
            return required_roles
        return STATUS_ACTOR_ROLES.get(status)

    def _update_record_and_medicine(self, record_id, medicine_id, record_data, update_data):
        self.record_repository.update_by_id(record_id, update_data)
        self._update_medicine_current_state(medicine_id, {**record_data, **update_data})

    def _update_medicine_current_state(self, medicine_id, state_data):
        update_data = medicine_current_state_update(state_data)
        if update_data:
            self.medicine_repository.update_by_id(medicine_id, update_data)
