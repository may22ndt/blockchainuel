import base64
import json
import re
import unicodedata

from bson import ObjectId
from django.utils.dateparse import parse_datetime
from django.utils import timezone
from pymongo import ASCENDING, DESCENDING

from .db import get_collection


DEFAULT_PAGE_LIMIT = 50
MAX_PAGE_LIMIT = 100

MEDICINE_LIST_PROJECTION = {
    "_id": 1,
    "medicine_code": 1,
    "name": 1,
    "generic_name": 1,
    "manufacturer": 1,
    "batch_number": 1,
    "category": 1,
    "expiration_date": 1,
    "location": 1,
    "status": 1,
    "quality_status": 1,
    "blockchain_sync_status": 1,
    "created_at": 1,
    "updated_at": 1,
}

RECORD_LIST_PROJECTION = {
    "_id": 1,
    "medicine_id": 1,
    "batch_number": 1,
    "medicine_name": 1,
    "location": 1,
    "status": 1,
    "temperature": 1,
    "humidity": 1,
    "quality_status": 1,
    "timestamp": 1,
    "blockchain_sync_status": 1,
    "created_at": 1,
    "updated_at": 1,
}

SEARCH_FIELD_SOURCES = {
    "name_search": "name",
    "generic_name_search": "generic_name",
    "manufacturer_search": "manufacturer",
    "batch_number_search": "batch_number",
    "medicine_code_search": "medicine_code",
    "category_search": "category",
}


def normalize_search_text(value):
    if value in ("", None):
        return ""
    text = unicodedata.normalize("NFKD", str(value))
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"\s+", " ", text).strip().lower()


def medicine_search_fields(data, partial=False):
    return {
        search_field: normalize_search_text(data.get(source_field))
        for search_field, source_field in SEARCH_FIELD_SOURCES.items()
        if not partial or source_field in data
    }


def normalize_page_limit(value, default=DEFAULT_PAGE_LIMIT, maximum=MAX_PAGE_LIMIT):
    try:
        limit = int(value)
    except (TypeError, ValueError):
        return default
    if limit < 1:
        return default
    return min(limit, maximum)


def encode_cursor(payload):
    raw = json.dumps(payload, separators=(",", ":"), default=str).encode("utf-8")
    return base64.urlsafe_b64encode(raw).decode("ascii").rstrip("=")


def decode_cursor(cursor):
    if not cursor:
        return None
    padding = "=" * (-len(cursor) % 4)
    try:
        raw = base64.urlsafe_b64decode((cursor + padding).encode("ascii"))
        return json.loads(raw.decode("utf-8"))
    except (ValueError, TypeError, json.JSONDecodeError):
        return None


class LazyMongoCollection:
    """Delay MongoDB connection until a collection method is actually used."""

    def __init__(self, collection_name):
        self.collection_name = collection_name

    def _get_collection(self):
        return get_collection(self.collection_name)

    def __getattr__(self, name):
        return getattr(self._get_collection(), name)


class BaseMongoRepository:
    """Thin repository wrapper around a MongoDB collection."""

    collection_name = None

    def __init__(self):
        if not self.collection_name:
            raise ValueError("collection_name must be defined")
        self.collection = LazyMongoCollection(self.collection_name)

    def _normalize_document(self, document):
        if not document:
            return None
        if "_id" in document and isinstance(document["_id"], ObjectId):
            document["_id"] = str(document["_id"])
        return document

    def create(self, data):
        payload = dict(data)
        payload.setdefault("created_at", timezone.now())
        payload.setdefault("updated_at", timezone.now())
        result = self.collection.insert_one(payload)
        return str(result.inserted_id)

    def find_all(self, query=None, limit=None, sort=None, projection=None):
        cursor = self.collection.find(query or {}, projection)
        if sort is not None:
            cursor = cursor.sort(sort)
        if limit is not None:
            cursor = cursor.limit(limit)
        return [self._normalize_document(doc) for doc in cursor]

    def find_one(self, query, projection=None):
        return self._normalize_document(self.collection.find_one(query, projection))

    def find_by_id(self, document_id, projection=None):
        try:
            object_id = ObjectId(document_id)
        except Exception:
            object_id = document_id
        return self.find_one({"_id": object_id}, projection)

    def find_page_by_id(self, query=None, limit=DEFAULT_PAGE_LIMIT, cursor=None, projection=None):
        page_limit = normalize_page_limit(limit)
        page_query = dict(query or {})
        cursor_payload = decode_cursor(cursor)
        if cursor_payload and cursor_payload.get("_id"):
            try:
                page_query["_id"] = {"$gt": ObjectId(cursor_payload["_id"])}
            except Exception:
                pass

        raw_items = list(
            self.collection.find(page_query, projection)
            .sort([("_id", ASCENDING)])
            .limit(page_limit + 1)
        )
        return self._page_payload(raw_items, page_limit, self._id_cursor)

    def find_page_by_timestamp(
        self,
        query=None,
        limit=DEFAULT_PAGE_LIMIT,
        cursor=None,
        projection=None,
    ):
        page_limit = normalize_page_limit(limit)
        base_query = dict(query or {})
        page_query = base_query
        cursor_payload = decode_cursor(cursor)
        if cursor_payload and cursor_payload.get("timestamp") and cursor_payload.get("_id"):
            timestamp = parse_datetime(cursor_payload["timestamp"])
            try:
                object_id = ObjectId(cursor_payload["_id"])
            except Exception:
                object_id = None
            if timestamp is not None and object_id is not None:
                page_query = {
                    "$and": [
                        base_query,
                        {
                            "$or": [
                                {"timestamp": {"$gt": timestamp}},
                                {"timestamp": timestamp, "_id": {"$gt": object_id}},
                            ]
                        },
                    ]
                }

        raw_items = list(
            self.collection.find(page_query, projection)
            .sort([("timestamp", ASCENDING), ("_id", ASCENDING)])
            .limit(page_limit + 1)
        )
        return self._page_payload(raw_items, page_limit, self._timestamp_cursor)

    def _page_payload(self, raw_items, page_limit, cursor_factory):
        has_more = len(raw_items) > page_limit
        page_items = raw_items[:page_limit]
        next_cursor = cursor_factory(page_items[-1]) if has_more and page_items else None
        return {
            "items": [self._normalize_document(doc) for doc in page_items],
            "pagination": {
                "limit": page_limit,
                "has_more": has_more,
                "next_cursor": next_cursor,
            },
        }

    def _id_cursor(self, document):
        return encode_cursor({"_id": str(document["_id"])})

    def _timestamp_cursor(self, document):
        timestamp = document.get("timestamp")
        return encode_cursor({
            "timestamp": timestamp.isoformat() if hasattr(timestamp, "isoformat") else timestamp,
            "_id": str(document["_id"]),
        })

    def update(self, query, data):
        result = self.update_result(query, data)
        return result.modified_count

    def update_result(self, query, data):
        payload = dict(data)
        payload["updated_at"] = timezone.now()
        return self.collection.update_one(query, {"$set": payload})

    def update_by_id(self, document_id, data):
        try:
            object_id = ObjectId(document_id)
        except Exception:
            object_id = document_id
        return self.update_result({"_id": object_id}, data)

    def delete(self, query):
        result = self.collection.delete_one(query)
        return result.deleted_count

    def create_indexes(self):
        return []


class MedicineRepository(BaseMongoRepository):
    collection_name = "medicines"

    def create_indexes(self):
        return [
            self.collection.create_index(
                "batch_number",
                unique=True,
                name="uniq_medicines_batch_number",
            ),
            self.collection.create_index(
                "medicine_code",
                unique=True,
                name="uniq_medicines_medicine_code",
                partialFilterExpression={
                    "medicine_code": {
                        "$type": "string",
                        "$gt": "",
                    },
                },
            ),
            self.collection.create_index("name", name="idx_medicines_name"),
            self.collection.create_index("manufacturer", name="idx_medicines_manufacturer"),
            self.collection.create_index("name_search", name="idx_medicines_name_search"),
            self.collection.create_index(
                "manufacturer_search",
                name="idx_medicines_manufacturer_search",
            ),
            self.collection.create_index(
                "category_search",
                name="idx_medicines_category_search",
            ),
            self.collection.create_index(
                "batch_number_search",
                name="idx_medicines_batch_number_search",
            ),
            self.collection.create_index(
                "medicine_code_search",
                name="idx_medicines_medicine_code_search",
            ),
            self.collection.create_index("status", name="idx_medicines_status"),
            self.collection.create_index(
                [("created_at", ASCENDING), ("_id", ASCENDING)],
                name="idx_medicines_created_at_id",
            ),
            self.collection.create_index(
                [("status", ASCENDING), ("created_at", ASCENDING), ("_id", ASCENDING)],
                name="idx_medicines_status_created_at_id",
            ),
            self.collection.create_index(
                [("manufacturer_search", ASCENDING), ("created_at", ASCENDING), ("_id", ASCENDING)],
                name="idx_medicines_manufacturer_search_created_at_id",
            ),
            self.collection.create_index(
                [("category_search", ASCENDING), ("created_at", ASCENDING), ("_id", ASCENDING)],
                name="idx_medicines_category_search_created_at_id",
            ),
            self.collection.create_index(
                "blockchain_sync_status",
                name="idx_medicines_blockchain_sync_status",
            ),
            self.collection.create_index(
                [
                    ("blockchain_sync_status", ASCENDING),
                    ("updated_at", ASCENDING),
                    ("_id", ASCENDING),
                ],
                name="idx_medicines_sync_status_updated_at_id",
            ),
            self.collection.create_index(
                "blockchain_lot_id",
                sparse=True,
                name="idx_medicines_blockchain_lot_id",
            ),
            self.collection.create_index("created_at", name="idx_medicines_created_at"),
        ]

    def create(self, data):
        return super().create(self.with_search_fields(data, partial=False))

    def update_result(self, query, data):
        return super().update_result(query, self.with_search_fields(data, partial=True))

    def with_search_fields(self, data, partial=False):
        payload = dict(data)
        payload.update(medicine_search_fields(payload, partial=partial))
        return payload

    def find_by_batch_number(self, batch_number):
        return self.find_one({"batch_number": batch_number})

    def find_by_medicine_code(self, medicine_code):
        return self.find_one({"medicine_code": medicine_code})

    def find_by_blockchain_lot_id(self, blockchain_lot_id):
        try:
            lot_id = int(blockchain_lot_id)
        except (TypeError, ValueError):
            return None
        return self.find_one({"blockchain_lot_id": lot_id})

    def search(self, search_query, limit=50):
        page_limit = normalize_page_limit(limit, default=50, maximum=100)
        normalized_query = normalize_search_text(search_query)
        exact_query = {
            "$or": [
                {"batch_number": search_query},
                {"medicine_code": search_query},
                {"batch_number_search": normalized_query},
                {"medicine_code_search": normalized_query},
            ]
        }
        exact_matches = self.find_all(
            exact_query,
            limit=page_limit,
            projection=MEDICINE_LIST_PROJECTION,
        )
        if exact_matches:
            return exact_matches

        escaped_query = re.escape(normalized_query)
        prefix_query = {"$regex": f"^{escaped_query}"}
        return self.find_all(
            {
                "$or": [
                    {"name_search": prefix_query},
                    {"generic_name_search": prefix_query},
                    {"manufacturer_search": prefix_query},
                    {"batch_number_search": prefix_query},
                    {"medicine_code_search": prefix_query},
                    {"category_search": prefix_query},
                ]
            },
            limit=page_limit,
            projection=MEDICINE_LIST_PROJECTION,
            sort=[("name_search", ASCENDING), ("batch_number_search", ASCENDING)],
        )

    def find_page(self, limit=DEFAULT_PAGE_LIMIT, cursor=None, projection=None):
        return self.find_page_by_id(
            limit=limit,
            cursor=cursor,
            projection=projection or MEDICINE_LIST_PROJECTION,
        )


class MedicineRecordRepository(BaseMongoRepository):
    collection_name = "medicine_records"

    def create_indexes(self):
        return [
            self.collection.create_index("medicine_id", name="idx_records_medicine_id"),
            self.collection.create_index("batch_number", name="idx_records_batch_number"),
            self.collection.create_index("status", name="idx_records_status"),
            self.collection.create_index("timestamp", name="idx_records_timestamp"),
            self.collection.create_index(
                [("batch_number", ASCENDING), ("timestamp", ASCENDING), ("_id", ASCENDING)],
                name="idx_records_batch_number_timestamp_id",
            ),
            self.collection.create_index(
                [("medicine_id", ASCENDING), ("timestamp", ASCENDING), ("_id", ASCENDING)],
                name="idx_records_medicine_id_timestamp_id",
            ),
            self.collection.create_index(
                [("status", ASCENDING), ("timestamp", ASCENDING), ("_id", ASCENDING)],
                name="idx_records_status_timestamp_id",
            ),
            self.collection.create_index(
                "blockchain_sync_status",
                name="idx_records_blockchain_sync_status",
            ),
        ]

    def find_by_medicine_id(self, medicine_id, limit=None):
        query_values = [str(medicine_id)]
        object_id = None
        if medicine_id is not None:
            try:
                object_id = ObjectId(medicine_id)
            except Exception:
                object_id = None
        if object_id is not None:
            query_values.append(object_id)
        return self.find_all(
            {"medicine_id": {"$in": query_values}},
            limit=limit,
            projection=RECORD_LIST_PROJECTION,
            sort=[("timestamp", ASCENDING), ("created_at", ASCENDING)],
        )

    def find_by_batch_number(self, batch_number, limit=None):
        return self.find_all(
            {"batch_number": batch_number},
            limit=limit,
            projection=RECORD_LIST_PROJECTION,
            sort=[("timestamp", ASCENDING), ("created_at", ASCENDING)],
        )

    def find_page(self, limit=DEFAULT_PAGE_LIMIT, cursor=None, projection=None):
        return self.find_page_by_timestamp(
            limit=limit,
            cursor=cursor,
            projection=projection or RECORD_LIST_PROJECTION,
        )

    def find_page_by_medicine_id(self, medicine_id, limit=DEFAULT_PAGE_LIMIT, cursor=None):
        query_values = [str(medicine_id)]
        try:
            query_values.append(ObjectId(medicine_id))
        except Exception:
            pass
        return self.find_page_by_timestamp(
            {"medicine_id": {"$in": query_values}},
            limit=limit,
            cursor=cursor,
            projection=RECORD_LIST_PROJECTION,
        )

    def find_page_by_batch_number(self, batch_number, limit=DEFAULT_PAGE_LIMIT, cursor=None):
        return self.find_page_by_timestamp(
            {"batch_number": batch_number},
            limit=limit,
            cursor=cursor,
            projection=RECORD_LIST_PROJECTION,
        )


class BlockchainHashRepository(BaseMongoRepository):
    collection_name = "blockchain_hashes"

    def create_indexes(self):
        self._drop_legacy_unique_tx_hash_index()
        return [
            self.collection.create_index(
                "event_uid",
                unique=True,
                sparse=True,
                name="uniq_blockchain_event_uid",
            ),
            self.collection.create_index("tx_hash", name="idx_blockchain_tx_hash"),
            self.collection.create_index("batch_number", name="idx_blockchain_batch_number"),
            self.collection.create_index("event_name", name="idx_blockchain_event_name"),
            self.collection.create_index("block_number", name="idx_blockchain_block_number"),
            self.collection.create_index(
                [("block_number", ASCENDING), ("log_index", ASCENDING)],
                name="idx_blockchain_block_log",
            ),
            self.collection.create_index(
                [("lot_id", ASCENDING), ("block_number", ASCENDING), ("log_index", ASCENDING)],
                name="idx_blockchain_lot_block_log",
            ),
            self.collection.create_index(
                [("blockchain_lot_id", ASCENDING), ("block_number", ASCENDING)],
                name="idx_blockchain_lot_id_block",
            ),
        ]

    def _drop_legacy_unique_tx_hash_index(self):
        index_info = self.collection.index_information()
        legacy_index = index_info.get("uniq_blockchain_tx_hash")
        if not legacy_index:
            return
        if legacy_index.get("unique") and legacy_index.get("key") == [("tx_hash", 1)]:
            self.collection.drop_index("uniq_blockchain_tx_hash")

    def find_by_batch_number(self, batch_number, limit=None):
        return self.find_all(
            {"batch_number": batch_number},
            limit=limit,
            sort=[("block_number", ASCENDING), ("log_index", ASCENDING)],
        )

    def find_by_lot_id(self, blockchain_lot_id, limit=None):
        try:
            lot_id = int(blockchain_lot_id)
        except (TypeError, ValueError):
            return []
        return self.find_all(
            {
                "$or": [
                    {"lot_id": lot_id},
                    {"blockchain_lot_id": lot_id},
                ]
            },
            limit=limit,
            sort=[("block_number", ASCENDING), ("log_index", ASCENDING)],
        )

    def find_events(self, query=None, limit=500):
        return self.find_all(
            query or {},
            limit=normalize_page_limit(limit, default=100, maximum=1000),
            sort=[("block_number", ASCENDING), ("log_index", ASCENDING)],
        )

    def find_by_tx_hash(self, tx_hash):
        return self.find_one({"tx_hash": tx_hash})

    def find_latest_event(self):
        events = self.find_all(
            query={},
            limit=1,
            sort=[("block_number", DESCENDING), ("log_index", DESCENDING)],
        )
        return events[0] if events else None

    def upsert_event(self, event_data):
        payload = dict(event_data)
        payload.setdefault("synced_at", timezone.now())
        result = self.collection.update_one(
            {"event_uid": payload["event_uid"]},
            {"$setOnInsert": payload},
            upsert=True,
        )
        return result.upserted_id is not None


class BlockchainSyncStateRepository(BaseMongoRepository):
    collection_name = "blockchain_sync_state"

    def create_indexes(self):
        return [
            self.collection.create_index(
                "sync_key",
                unique=True,
                name="uniq_blockchain_sync_key",
            ),
        ]

    def get_state(self, sync_key):
        return self.find_one({"sync_key": sync_key})

    def save_checkpoint(self, sync_key, last_scanned_block):
        return self.collection.update_one(
            {"sync_key": sync_key},
            {
                "$set": {
                    "last_scanned_block": int(last_scanned_block),
                    "updated_at": timezone.now(),
                },
                "$setOnInsert": {
                    "sync_key": sync_key,
                    "created_at": timezone.now(),
                },
            },
            upsert=True,
        )


class BlockchainJobRepository(BaseMongoRepository):
    collection_name = "blockchain_jobs"

    def create_indexes(self):
        return [
            self.collection.create_index("status", name="idx_blockchain_jobs_status"),
            self.collection.create_index("job_type", name="idx_blockchain_jobs_type"),
            self.collection.create_index(
                [("status", ASCENDING), ("created_at", ASCENDING), ("_id", ASCENDING)],
                name="idx_blockchain_jobs_status_created_at_id",
            ),
            self.collection.create_index("medicine_id", name="idx_blockchain_jobs_medicine_id"),
            self.collection.create_index("record_id", name="idx_blockchain_jobs_record_id"),
        ]

    def enqueue(self, job_type, payload, medicine_id=None, record_id=None):
        return self.create({
            "job_type": job_type,
            "payload": dict(payload or {}),
            "medicine_id": str(medicine_id or ""),
            "record_id": str(record_id or ""),
            "status": "pending",
            "attempts": 0,
            "last_error": "",
        })

    def find_pending(self, limit=20):
        return self.find_all(
            {"status": "pending"},
            limit=normalize_page_limit(limit, default=20, maximum=100),
            sort=[("created_at", ASCENDING), ("_id", ASCENDING)],
        )

    def mark_processing(self, job_id):
        return self.update_by_id(job_id, {
            "status": "processing",
            "started_at": timezone.now(),
        })

    def mark_synced(self, job_id, result=None):
        return self.update_by_id(job_id, {
            "status": "synced",
            "result": dict(result or {}),
            "finished_at": timezone.now(),
            "last_error": "",
        })

    def mark_failed(self, job_id, error, retry=False):
        status = "pending" if retry else "failed"
        try:
            object_id = ObjectId(job_id)
        except Exception:
            object_id = job_id
        return self.collection.update_one(
            {"_id": object_id},
            {
                "$set": {
                    "status": status,
                    "last_error": str(error),
                    "finished_at": timezone.now() if not retry else None,
                    "updated_at": timezone.now(),
                },
                "$inc": {"attempts": 1},
            },
        )
