from ..repository import BlockchainJobRepository, MedicineRecordRepository, MedicineRepository
from .blockchain_service import (
    BlockchainConfigError,
    BlockchainTransactionError,
    create_lot_on_chain,
    record_status_on_chain,
)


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


class UnknownBlockchainJob(Exception):
    pass


class BlockchainJobService:
    def __init__(
        self,
        job_repository=None,
        medicine_repository=None,
        record_repository=None,
        blockchain_service=None,
    ):
        self.job_repository = job_repository or BlockchainJobRepository()
        self.medicine_repository = medicine_repository or MedicineRepository()
        self.record_repository = record_repository or MedicineRecordRepository()
        self.blockchain_service = blockchain_service

    def enqueue_create_lot(self, medicine_id, medicine):
        return self.job_repository.enqueue(
            "create_lot",
            payload={"medicine": dict(medicine)},
            medicine_id=medicine_id,
        )

    def enqueue_record_status(self, medicine_id, record_id, medicine, record):
        return self.job_repository.enqueue(
            "record_status",
            payload={
                "medicine": dict(medicine),
                "record": dict(record),
            },
            medicine_id=medicine_id,
            record_id=record_id,
        )

    def process_pending(self, limit=20):
        jobs = self.job_repository.find_pending(limit=limit)
        summary = {
            "processed": 0,
            "synced": 0,
            "failed": 0,
            "jobs": [],
        }
        for job in jobs:
            summary["processed"] += 1
            result = self.process_job(job)
            summary["jobs"].append(result)
            if result["status"] == "synced":
                summary["synced"] += 1
            elif result["status"] == "failed":
                summary["failed"] += 1
        return summary

    def process_job(self, job):
        # Keep blockchain writes outside HTTP requests: API calls enqueue work,
        # this worker performs the slow Sepolia transaction later.
        job_id = str(job.get("_id"))
        self.job_repository.mark_processing(job_id)
        try:
            if job.get("job_type") == "create_lot":
                result = self._process_create_lot(job)
            elif job.get("job_type") == "record_status":
                result = self._process_record_status(job)
            else:
                raise UnknownBlockchainJob(f"Unknown blockchain job: {job.get('job_type')}")
        except (
            BlockchainConfigError,
            BlockchainTransactionError,
            UnknownBlockchainJob,
            TypeError,
            ValueError,
        ) as exc:
            self._mark_target_failed(job, exc)
            self.job_repository.mark_failed(job_id, exc)
            return {
                "id": job_id,
                "job_type": job.get("job_type"),
                "status": "failed",
                "error": str(exc),
            }

        self.job_repository.mark_synced(job_id, result)
        return {
            "id": job_id,
            "job_type": job.get("job_type"),
            "status": "synced",
            "result": result,
        }

    def _process_create_lot(self, job):
        payload = job.get("payload") or {}
        medicine = dict(payload.get("medicine") or {})
        medicine_id = job.get("medicine_id")
        blockchain_result = create_lot_on_chain(
            medicine,
            blockchain_service=self.blockchain_service,
        )
        update = {
            "blockchain_hash": blockchain_result["tx_hash"],
            "blockchain_lot_id": blockchain_result["lot_id"],
            "blockchain_sync_status": "synced",
            "blockchain_error": "",
            "blockchain_job_id": str(job.get("_id")),
        }
        self.medicine_repository.update_by_id(medicine_id, update)
        return update

    def _process_record_status(self, job):
        payload = job.get("payload") or {}
        medicine = dict(payload.get("medicine") or {})
        record = dict(payload.get("record") or {})
        medicine_id = job.get("medicine_id")
        record_id = job.get("record_id")

        latest_medicine = self.medicine_repository.find_by_batch_number(
            record.get("batch_number") or medicine.get("batch_number")
        )
        if latest_medicine:
            # Use the latest MongoDB lot state so queued records do not reuse
            # a stale blockchain_lot_id captured before the create-lot job ran.
            medicine.update(latest_medicine)

        blockchain_result = record_status_on_chain(
            medicine,
            record,
            blockchain_service=self.blockchain_service,
        )
        if blockchain_result:
            update = {
                "blockchain_hash": blockchain_result["tx_hash"],
                "blockchain_lot_id": blockchain_result["lot_id"],
                "blockchain_sync_status": "synced",
                "blockchain_error": "",
                "blockchain_job_id": str(job.get("_id")),
            }
            if blockchain_result.get("stage_text"):
                update["status"] = blockchain_result["stage_text"]
        else:
            update = {
                "blockchain_sync_status": "skipped",
                "blockchain_error": "",
                "blockchain_job_id": str(job.get("_id")),
            }

        self.record_repository.update_by_id(record_id, update)
        self._update_medicine_current_state(medicine_id, {**record, **update})
        return update

    def _mark_target_failed(self, job, exc):
        update = {
            "blockchain_sync_status": "failed",
            "blockchain_error": str(exc),
            "blockchain_job_id": str(job.get("_id")),
        }
        medicine_id = job.get("medicine_id")
        record_id = job.get("record_id")
        if record_id:
            self.record_repository.update_by_id(record_id, update)
        if medicine_id:
            self.medicine_repository.update_by_id(medicine_id, update)

    def _update_medicine_current_state(self, medicine_id, state_data):
        update_data = {
            field: state_data[field]
            for field in CURRENT_STATE_FIELDS
            if field in state_data and state_data[field] is not None
        }
        if update_data:
            self.medicine_repository.update_by_id(medicine_id, update_data)
