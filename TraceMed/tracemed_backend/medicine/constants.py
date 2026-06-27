MEDICINE_STATUSES = (
    "Created",
    "Produced",
    "Inspected",
    "InTransit",
    "Delivered",
    "Sold",
    "Recalled",
    "Cancelled",
)

DEFAULT_MEDICINE_STATUS = "Created"

BLOCKCHAIN_SYNC_STATUSES = (
    "disabled",
    "pending",
    "synced",
    "failed",
    "skipped",
)

MEDICINE_DOCUMENT_SCHEMA = {
    "collection": "medicines",
    "required": (
        "name",
        "manufacturer",
        "batch_number",
        "expiration_date",
        "status",
    ),
    "fields": {
        "_id": "string(ObjectId)",
        "medicine_code": "string, optional, unique when present",
        "name": "string",
        "generic_name": "string, optional",
        "dosage_form": "string, optional",
        "strength": "string, optional",
        "category": "string, optional",
        "manufacturer": "string",
        "batch_number": "string, unique",
        "name_search": "string, normalized internal search field",
        "generic_name_search": "string, normalized internal search field",
        "manufacturer_search": "string, normalized internal search field",
        "batch_number_search": "string, normalized internal search field",
        "medicine_code_search": "string, normalized internal search field",
        "category_search": "string, normalized internal search field",
        "manufacture_date": "ISO date string, optional",
        "expiration_date": "ISO date string",
        "description": "string, optional",
        "location": "string, optional",
        "storage_condition": "string, optional",
        "quality_status": "string, optional",
        "status": f"string, one of {MEDICINE_STATUSES}",
        "temperature": "float, optional",
        "humidity": "float, optional",
        "blockchain_hash": "string, optional",
        "blockchain_lot_id": "integer, optional",
        "blockchain_sync_status": f"string, one of {BLOCKCHAIN_SYNC_STATUSES}",
        "blockchain_error": "string, optional",
        "blockchain_job_id": "string(ObjectId from blockchain_jobs), optional",
        "timestamp": "datetime",
        "created_at": "datetime",
        "updated_at": "datetime",
    },
}

RECORD_DOCUMENT_SCHEMA = {
    "collection": "medicine_records",
    "required": (
        "medicine_id",
        "batch_number",
        "location",
        "status",
        "timestamp",
    ),
    "fields": {
        "_id": "string(ObjectId)",
        "medicine_id": "string(ObjectId from medicines._id)",
        "batch_number": "string",
        "medicine_name": "string, denormalized from medicines.name",
        "location": "string",
        "status": f"string, one of {MEDICINE_STATUSES}",
        "temperature": "float, optional",
        "humidity": "float, optional",
        "quality_status": "string, optional",
        "timestamp": "datetime",
        "blockchain_hash": "string, optional",
        "blockchain_lot_id": "integer, optional",
        "blockchain_sync_status": f"string, one of {BLOCKCHAIN_SYNC_STATUSES}",
        "blockchain_error": "string, optional",
        "blockchain_job_id": "string(ObjectId from blockchain_jobs), optional",
        "note": "string, optional",
        "created_at": "datetime",
        "updated_at": "datetime",
    },
}

USER_ROLES = (
    "admin",
    "manufacturer",
    "inspector",
    "logistics",
    "pharmacy",
)

WRITE_MEDICINE_ROLES = ("admin", "manufacturer")
WRITE_RECORD_ROLES = (
    "admin",
    "manufacturer",
    "inspector",
    "logistics",
    "pharmacy",
)
