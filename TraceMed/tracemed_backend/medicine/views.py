from bson.objectid import ObjectId
from django.conf import settings
from django.http import HttpResponse
from rest_framework import status
from rest_framework.decorators import api_view, permission_classes

from .auth_utils import user_roles
from .constants import DEFAULT_MEDICINE_STATUS
from .permissions import MedicineWritePermission, RecordWritePermission
from .repository import (
    BlockchainHashRepository,
    MedicineRecordRepository,
    MedicineRepository,
)
from .responses import error_response, success_response
from .serializers import MedicineRecordSerializer, MedicineSerializer
from .services.blockchain_service import (
    BlockchainService,
    BlockchainConfigError,
    BlockchainTransactionError,
    is_blockchain_enabled,
)
from .services.medicine_service import (
    DuplicateMedicineBatch,
    MedicineRolePermissionDenied,
    MedicineService,
)
from .services.record_service import (
    MedicineBatchNotFound,
    RecordRolePermissionDenied,
    RecordService,
)
from .services.sync_audit_service import SyncAuditService


def index(request):
    return HttpResponse("TraceMed medicine app is working")


def _object_id(value):
    try:
        return ObjectId(value)
    except Exception:
        return None


def _page_params(request):
    return {
        "limit": request.query_params.get("limit"),
        "cursor": request.query_params.get("cursor"),
    }


def _history_sort_key(item):
    timestamp = item.get("timestamp")
    if hasattr(timestamp, "timestamp"):
        return float(timestamp.timestamp())
    try:
        return float(timestamp)
    except (TypeError, ValueError):
        return float(item.get("block_number") or 0)


def _etherscan_tx_url(tx_hash):
    if not tx_hash:
        return None
    return f"{settings.ETHERSCAN_BASE_URL.rstrip('/')}/tx/{tx_hash}"


def _etherscan_address_url(address):
    if not address:
        return None
    return f"{settings.ETHERSCAN_BASE_URL.rstrip('/')}/address/{address}"


def _blockchain_verification_payload(medicine):
    sync_status = medicine.get("blockchain_sync_status") or "disabled"
    tx_hash = medicine.get("blockchain_hash")
    lot_id = medicine.get("blockchain_lot_id")
    return {
        "sync_status": sync_status,
        "has_tx": bool(tx_hash),
        "has_lot_id": lot_id not in ("", None),
        "tx_url": _etherscan_tx_url(tx_hash),
        "contract_url": _etherscan_address_url(settings.CONTRACT_ADDRESS),
    }


@api_view(["GET", "POST"])
@permission_classes([MedicineWritePermission])
def medicine_list(request):
    if request.method == "GET":
        page = MedicineRepository().find_page(**_page_params(request))
        medicines = page["items"]
        serializer = MedicineSerializer(medicines, many=True)
        return success_response(
            serializer.data,
            count=len(medicines),
            pagination=page["pagination"],
        )

    serializer = MedicineSerializer(data=request.data)
    if not serializer.is_valid():
        return error_response(
            "Invalid medicine data",
            errors=serializer.errors,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    try:
        result = MedicineService().create_medicine(
            serializer.validated_data,
            actor_roles=user_roles(request.user),
        )
    except DuplicateMedicineBatch as exc:
        return error_response(
            str(exc),
            status_code=status.HTTP_409_CONFLICT,
        )
    except MedicineRolePermissionDenied as exc:
        return error_response(
            str(exc),
            status_code=status.HTTP_403_FORBIDDEN,
        )

    return success_response(
        result.data,
        message=result.message,
        status_code=status.HTTP_201_CREATED,
    )


@api_view(["GET", "PUT", "DELETE"])
@permission_classes([MedicineWritePermission])
def medicine_detail(request, medicine_id):
    object_id = _object_id(medicine_id)
    if object_id is None:
        return error_response("Invalid medicine id", status_code=status.HTTP_400_BAD_REQUEST)

    medicine_repo = MedicineRepository()
    query = {"_id": object_id}

    if request.method == "GET":
        medicine = medicine_repo.find_one(query)
        if not medicine:
            return error_response("Medicine not found", status_code=status.HTTP_404_NOT_FOUND)

        serializer = MedicineSerializer(medicine)
        return success_response(serializer.data)

    if request.method == "PUT":
        serializer = MedicineSerializer(data=request.data, partial=True)
        if not serializer.is_valid():
            return error_response(
                "Invalid medicine data",
                errors=serializer.errors,
                status_code=status.HTTP_400_BAD_REQUEST,
            )

        update_result = medicine_repo.update_result(query, dict(serializer.validated_data))
        if update_result.matched_count == 0:
            return error_response("Medicine not found", status_code=status.HTTP_404_NOT_FOUND)

        if update_result.modified_count == 0:
            return success_response(message="Medicine unchanged")

        return success_response(message="Medicine updated successfully")

    deleted_count = medicine_repo.delete(query)
    if deleted_count == 0:
        return error_response("Medicine not found", status_code=status.HTTP_404_NOT_FOUND)

    return success_response(message="Medicine deleted successfully")


@api_view(["GET", "POST"])
@permission_classes([RecordWritePermission])
def medicine_records(request, medicine_id=None):
    if request.method == "GET":
        record_repo = MedicineRecordRepository()
        if medicine_id:
            page = record_repo.find_page_by_medicine_id(
                medicine_id,
                **_page_params(request),
            )
        else:
            page = record_repo.find_page(**_page_params(request))

        records = page["items"]
        serializer = MedicineRecordSerializer(records, many=True)
        return success_response(
            serializer.data,
            count=len(records),
            pagination=page["pagination"],
        )

    serializer = MedicineRecordSerializer(data=request.data)
    if not serializer.is_valid():
        return error_response(
            "Invalid medicine record data",
            errors=serializer.errors,
            status_code=status.HTTP_400_BAD_REQUEST,
        )

    try:
        result = RecordService().create_record(
            serializer.validated_data,
            actor_roles=user_roles(request.user),
        )
    except MedicineBatchNotFound:
        return error_response("Batch not found", status_code=status.HTTP_404_NOT_FOUND)
    except RecordRolePermissionDenied as exc:
        return error_response(
            str(exc),
            status_code=status.HTTP_403_FORBIDDEN,
        )

    return success_response(
        result.data,
        message=result.message,
        status_code=status.HTTP_201_CREATED,
    )


@api_view(["GET"])
def medicine_search(request):
    search_query = request.query_params.get("q", "").strip()
    if not search_query:
        return error_response("Missing search query", status_code=status.HTTP_400_BAD_REQUEST)

    medicine_repo = MedicineRepository()
    medicines = medicine_repo.search(search_query, limit=request.query_params.get("limit", 50))

    serializer = MedicineSerializer(medicines, many=True)
    return success_response(serializer.data, count=len(medicines))


@api_view(["GET"])
def batch_history(request, batch_number):
    medicine_repo = MedicineRepository()
    record_repo = MedicineRecordRepository()
    event_repo = BlockchainHashRepository()

    medicine = medicine_repo.find_by_batch_number(batch_number)
    if not medicine:
        return error_response("Batch not found", status_code=status.HTTP_404_NOT_FOUND)

    records = record_repo.find_by_batch_number(batch_number)
    blockchain_events = event_repo.find_by_batch_number(batch_number)
    history = [
        {**record, "source": "backend"}
        for record in records
    ] + [
        {**event, "source": "blockchain"}
        for event in blockchain_events
    ]
    history.sort(key=_history_sort_key)
    return success_response({
        "medicine": medicine,
        "history": history,
        "backend_history_count": len(records),
        "blockchain_history_count": len(blockchain_events),
    }, count=len(history))


@api_view(["GET"])
def batch_qr(request, batch_number):
    medicine = MedicineRepository().find_by_batch_number(batch_number)
    if not medicine:
        return error_response("Batch not found", status_code=status.HTTP_404_NOT_FOUND)

    return success_response({
        "medicine_code": medicine.get("medicine_code"),
        "batch_number": medicine.get("batch_number"),
        "name": medicine.get("name"),
        "generic_name": medicine.get("generic_name"),
        "dosage_form": medicine.get("dosage_form"),
        "strength": medicine.get("strength"),
        "category": medicine.get("category"),
        "manufacturer": medicine.get("manufacturer"),
        "manufacture_date": medicine.get("manufacture_date"),
        "expiration_date": medicine.get("expiration_date"),
        "storage_condition": medicine.get("storage_condition"),
        "quality_status": medicine.get("quality_status"),
        "status": medicine.get("status", DEFAULT_MEDICINE_STATUS),
        "location": medicine.get("location"),
        "temperature": medicine.get("temperature"),
        "humidity": medicine.get("humidity"),
        "blockchain_hash": medicine.get("blockchain_hash"),
        "blockchain_lot_id": medicine.get("blockchain_lot_id"),
        "blockchain_sync_status": medicine.get("blockchain_sync_status"),
        "blockchain_job_id": medicine.get("blockchain_job_id"),
        "blockchain_tx_url": _etherscan_tx_url(medicine.get("blockchain_hash")),
        "contract_url": _etherscan_address_url(settings.CONTRACT_ADDRESS),
        "blockchain_verification": _blockchain_verification_payload(medicine),
    })


@api_view(["GET"])
def blockchain_status(request):
    service = BlockchainService()
    payload = service.status()
    payload["blockchain_enabled"] = is_blockchain_enabled()
    if "admin" not in user_roles(request.user):
        payload.pop("private_key_set", None)
        payload.pop("role_private_keys_set", None)
    return success_response(payload)


@api_view(["GET"])
def blockchain_sync_audit(request):
    check_chain = request.query_params.get("check_chain", "true").lower() not in {
        "0",
        "false",
        "no",
    }
    only_problems = request.query_params.get("only_problems", "false").lower() in {
        "1",
        "true",
        "yes",
    }
    try:
        payload = SyncAuditService().audit_medicines(
            check_chain=check_chain,
            only_problems=only_problems,
        )
    except RuntimeError as exc:
        return error_response(
            "Cannot audit blockchain sync",
            errors={"detail": str(exc)},
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        )
    return success_response(payload, count=len(payload["items"]))


@api_view(["GET"])
def blockchain_lot(request, blockchain_lot_id):
    try:
        payload = BlockchainService().get_batch(blockchain_lot_id)
    except (BlockchainConfigError, BlockchainTransactionError, ValueError) as exc:
        return error_response(
            "Cannot read blockchain lot",
            errors={"detail": str(exc)},
            status_code=status.HTTP_502_BAD_GATEWAY,
        )
    return success_response(payload)


@api_view(["GET"])
def blockchain_lot_history(request, blockchain_lot_id):
    payload = BlockchainHashRepository().find_by_lot_id(blockchain_lot_id)
    return success_response(payload, count=len(payload))


@api_view(["GET"])
def blockchain_events(request):
    query = {}
    event_name = request.query_params.get("event_name")
    wallet = request.query_params.get("wallet")
    lot_id = request.query_params.get("lot_id")
    if event_name:
        query["event_name"] = event_name
    if wallet:
        query["wallet"] = wallet
    if lot_id is not None:
        try:
            parsed_lot_id = int(lot_id)
        except ValueError:
            return error_response(
                "lot_id must be an integer",
                status_code=status.HTTP_400_BAD_REQUEST,
            )
        query["$or"] = [
            {"lot_id": parsed_lot_id},
            {"blockchain_lot_id": parsed_lot_id},
        ]
    payload = BlockchainHashRepository().find_events(
        query=query,
        limit=request.query_params.get("limit", 500),
    )
    return success_response(payload, count=len(payload))


def _require_admin_role(request):
    if "admin" in user_roles(request.user):
        return None
    return error_response(
        "Only admin can manage blockchain roles",
        status_code=status.HTTP_403_FORBIDDEN,
    )


def _save_role_to_db(wallet, role_name, active=True):
    """Save/update a role in MongoDB registered_roles collection."""
    from .db import get_collection
    from django.utils import timezone as tz
    try:
        from web3 import Web3
        checksum_wallet = Web3.to_checksum_address(wallet.strip())
    except Exception:
        checksum_wallet = wallet.strip()
    col = get_collection("registered_roles")
    col.update_one(
        {"wallet": checksum_wallet.lower()},
        {"$set": {
            "wallet": checksum_wallet.lower(),
            "wallet_address": checksum_wallet,
            "role": role_name,
            "active": active,
            "updated_at": tz.now().isoformat(),
        }, "$setOnInsert": {"created_at": tz.now().isoformat()}},
        upsert=True,
    )
    return checksum_wallet


@api_view(["GET"])
@permission_classes([MedicineWritePermission])
def blockchain_roles_list(request):
    denied_response = _require_admin_role(request)
    if denied_response is not None:
        return denied_response
    try:
        from .db import get_collection
        col = get_collection("registered_roles")
        docs = list(col.find({}, {"_id": 0}))
        return success_response(docs, message="Registered roles")
    except Exception as exc:
        return error_response("Cannot list roles", errors={"detail": str(exc)}, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)


@api_view(["POST"])
@permission_classes([MedicineWritePermission])
def blockchain_role_add(request):
    denied_response = _require_admin_role(request)
    if denied_response is not None:
        return denied_response

    role_name = request.data.get("role")
    wallet = request.data.get("wallet")
    if not wallet:
        return error_response("Missing wallet", status_code=status.HTTP_400_BAD_REQUEST)
    if not role_name:
        return error_response("Missing role", status_code=status.HTTP_400_BAD_REQUEST)

    if not is_blockchain_enabled():
        try:
            checksum_wallet = _save_role_to_db(wallet, role_name, active=True)
            return success_response(
                {"role": role_name, "wallet": checksum_wallet, "source": "db"},
                message=f"Role {role_name} đã được cấp cho {checksum_wallet} (offline mode)"
            )
        except Exception as exc:
            return error_response("Không thể lưu role vào database", errors={"detail": str(exc)}, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)

    try:
        payload = BlockchainService().add_role_wallet(role_name, wallet)
    except (BlockchainConfigError, BlockchainTransactionError, ValueError) as exc:
        return error_response("Cannot add blockchain role", errors={"detail": str(exc)}, status_code=status.HTTP_502_BAD_GATEWAY)
    return success_response(payload, message="Blockchain role added")


@api_view(["POST"])
@permission_classes([MedicineWritePermission])
def blockchain_role_revoke(request):
    denied_response = _require_admin_role(request)
    if denied_response is not None:
        return denied_response

    role_name = request.data.get("role")
    wallet = request.data.get("wallet")  # preferred in offline mode
    role_id = request.data.get("id")

    if not is_blockchain_enabled():
        if not wallet:
            return error_response("Missing wallet address for offline revoke", status_code=status.HTTP_400_BAD_REQUEST)
        try:
            _save_role_to_db(wallet, role_name, active=False)
            return success_response({"role": role_name, "wallet": wallet, "active": False}, message="Role đã bị thu hồi (offline mode)")
        except Exception as exc:
            return error_response("Không thể thu hồi role", errors={"detail": str(exc)}, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)

    if role_id is None:
        return error_response("Missing id", status_code=status.HTTP_400_BAD_REQUEST)
    try:
        payload = BlockchainService().revoke_role(role_name, role_id, request.data.get("reason", ""))
    except (BlockchainConfigError, BlockchainTransactionError, ValueError) as exc:
        return error_response("Cannot revoke blockchain role", errors={"detail": str(exc)}, status_code=status.HTTP_502_BAD_GATEWAY)
    return success_response(payload, message="Blockchain role revoked")


@api_view(["POST"])
@permission_classes([MedicineWritePermission])
def blockchain_role_activate(request):
    denied_response = _require_admin_role(request)
    if denied_response is not None:
        return denied_response

    role_name = request.data.get("role")
    wallet = request.data.get("wallet")  # preferred in offline mode
    role_id = request.data.get("id")

    if not is_blockchain_enabled():
        if not wallet:
            return error_response("Missing wallet address for offline activate", status_code=status.HTTP_400_BAD_REQUEST)
        try:
            _save_role_to_db(wallet, role_name, active=True)
            return success_response({"role": role_name, "wallet": wallet, "active": True}, message="Role đã được kích hoạt lại (offline mode)")
        except Exception as exc:
            return error_response("Không thể kích hoạt role", errors={"detail": str(exc)}, status_code=status.HTTP_500_INTERNAL_SERVER_ERROR)

    if role_id is None:
        return error_response("Missing id", status_code=status.HTTP_400_BAD_REQUEST)
    try:
        payload = BlockchainService().activate_role(role_name, role_id)
    except (BlockchainConfigError, BlockchainTransactionError, ValueError) as exc:
        return error_response("Cannot activate blockchain role", errors={"detail": str(exc)}, status_code=status.HTTP_502_BAD_GATEWAY)
    return success_response(payload, message="Blockchain role activated")
