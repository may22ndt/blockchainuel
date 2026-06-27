from unittest.mock import MagicMock, patch

from bson import ObjectId
from django.contrib.auth.models import Group, User
from django.test import TestCase, override_settings
from eth_account import Account
from eth_account.messages import encode_defunct
from pymongo.errors import DuplicateKeyError
from rest_framework.test import APIClient

from .services.blockchain_service import (
    BlockchainNotConfigured,
    BlockchainService,
    BlockchainTransactionError,
    DEFAULT_RECALL_REASON,
    record_status_on_chain,
)
from .services.blockchain_event_sync_service import BlockchainEventSyncService
from .services.blockchain_job_service import BlockchainJobService
from .services.blockchain_reconciliation_service import BlockchainReconciliationService
from .services.sync_audit_service import SyncAuditService


MEDICINE = {
    "_id": "665f1f77bcf86cd799439011",
    "medicine_code": "MED001",
    "name": "Paracetamol 500mg",
    "generic_name": "Paracetamol",
    "dosage_form": "Tablet",
    "strength": "500mg",
    "category": "Pain reliever",
    "manufacturer": "TraceMed Pharma",
    "batch_number": "BATCH001",
    "manufacture_date": "2026-01-15",
    "expiration_date": "2027-12-31",
    "description": "Pain reliever and fever reducer.",
    "location": "Factory A",
    "storage_condition": "Store below 30C",
    "quality_status": "Passed",
    "status": "Inspected",
    "temperature": 24.5,
    "humidity": 58.0,
    "blockchain_hash": "",
    "blockchain_sync_status": "disabled",
}

RECORD = {
    "_id": "665f1f77bcf86cd799439099",
    "medicine_id": MEDICINE["_id"],
    "batch_number": "BATCH001",
    "medicine_name": "Paracetamol 500mg",
    "location": "Quality Lab 1",
    "status": "Inspected",
    "temperature": 23.8,
    "humidity": 57.0,
    "blockchain_hash": "",
    "note": "Quality inspection passed.",
}


class FakeMedicineRepository:
    created_payloads = []
    updated_payloads = []
    should_duplicate = False

    def find_all(self, query=None, limit=None, sort=None, projection=None):
        self.last_limit = limit
        return [MEDICINE]

    def find_page(self, limit=None, cursor=None, projection=None):
        return {
            "items": [dict(MEDICINE)],
            "pagination": {
                "limit": 50 if limit is None else int(limit),
                "has_more": False,
                "next_cursor": None,
            },
        }

    def find_by_batch_number(self, batch_number):
        if batch_number == MEDICINE["batch_number"]:
            return dict(MEDICINE)
        return None

    def find_by_blockchain_lot_id(self, blockchain_lot_id):
        if int(blockchain_lot_id) == 1:
            return {**MEDICINE, "blockchain_lot_id": 1}
        return None

    def search(self, search_query, limit=50):
        if search_query in {MEDICINE["batch_number"], MEDICINE["medicine_code"], "Para"}:
            return [dict(MEDICINE)]
        return []

    def create(self, data):
        if self.should_duplicate:
            raise DuplicateKeyError("duplicate batch_number")
        self.created_payloads.append(dict(data))
        return MEDICINE["_id"]

    def update_result(self, query, data):
        class Result:
            matched_count = 1
            modified_count = 0

        return Result()

    def update_by_id(self, document_id, data):
        self.updated_payloads.append({"id": document_id, "data": dict(data)})
        return self.update_result({"_id": document_id}, data)


class FakeObjectIdMedicineRepository(FakeMedicineRepository):
    def find_by_batch_number(self, batch_number):
        medicine = super().find_by_batch_number(batch_number)
        if medicine:
            medicine["_id"] = ObjectId(medicine["_id"])
        return medicine


class FakeEventHash:
    def __init__(self, value):
        self.value = value

    def hex(self):
        return self.value


class FakeMedicineRecordRepository:
    created_payloads = []
    updated_payloads = []

    def find_all(self, query=None, limit=None, sort=None, projection=None):
        return [RECORD]

    def find_page(self, limit=None, cursor=None, projection=None):
        return {
            "items": [dict(RECORD)],
            "pagination": {
                "limit": 50 if limit is None else int(limit),
                "has_more": False,
                "next_cursor": None,
            },
        }

    def find_by_medicine_id(self, medicine_id, limit=None):
        return [RECORD]

    def find_page_by_medicine_id(self, medicine_id, limit=None, cursor=None):
        return self.find_page(limit=limit, cursor=cursor)

    def find_by_batch_number(self, batch_number, limit=None):
        if batch_number == RECORD["batch_number"]:
            return [RECORD]
        return []

    def find_page_by_batch_number(self, batch_number, limit=None, cursor=None):
        return {
            "items": [dict(RECORD)] if batch_number == RECORD["batch_number"] else [],
            "pagination": {
                "limit": 50 if limit is None else int(limit),
                "has_more": False,
                "next_cursor": None,
            },
        }

    def create(self, data):
        self.created_payloads.append(dict(data))
        return RECORD["_id"]

    def update_by_id(self, document_id, data):
        self.updated_payloads.append({"id": document_id, "data": dict(data)})


class FakeBlockchainEventRepository:
    events = [
        {
            "_id": "665f1f77bcf86cd799439055",
            "event_name": "CapNhatTrangThai",
            "batch_number": "BATCH001",
            "lot_id": 1,
            "stage": 3,
            "stage_text": "InTransit",
            "timestamp": 1710000000,
            "tx_hash": "0xtx",
            "block_number": 123,
            "log_index": 1,
        }
    ]

    def find_by_batch_number(self, batch_number, limit=None):
        return [dict(item) for item in self.events if item.get("batch_number") == batch_number]

    def find_by_lot_id(self, lot_id, limit=None):
        return [dict(item) for item in self.events if item.get("lot_id") == int(lot_id)]

    def find_events(self, query=None, limit=500):
        return [dict(item) for item in self.events]


class FakeBlockchainJobService:
    enqueued = []

    def __init__(self, *args, **kwargs):
        pass

    def enqueue_create_lot(self, medicine_id, medicine):
        payload = {
            "job_type": "create_lot",
            "medicine_id": medicine_id,
            "medicine": dict(medicine),
        }
        self.enqueued.append(payload)
        return "job-create"

    def enqueue_record_status(self, medicine_id, record_id, medicine, record):
        payload = {
            "job_type": "record_status",
            "medicine_id": medicine_id,
            "record_id": record_id,
            "medicine": dict(medicine),
            "record": dict(record),
        }
        self.enqueued.append(payload)
        return "job-record"


class FakeBlockchainJobRepository:
    def __init__(self, jobs=None):
        self.jobs = jobs or []
        self.synced = []
        self.failed = []
        self.processing = []

    def find_pending(self, limit=20):
        return list(self.jobs)[:limit]

    def mark_processing(self, job_id):
        self.processing.append(job_id)

    def mark_synced(self, job_id, result=None):
        self.synced.append({"id": job_id, "result": dict(result or {})})

    def mark_failed(self, job_id, error, retry=False):
        self.failed.append({"id": job_id, "error": str(error), "retry": retry})


class BlockchainServiceTests(TestCase):
    contract_address = "0xf9592BDC391C778F2BE7Eb3F736784e505E0B534"

    def test_loads_medicine_traceability_abi_file(self):
        service = BlockchainService(
            provider_url="http://localhost:8545",
            contract_address=self.contract_address,
            chain_id=11155111,
        )

        abi = service.load_abi()
        function_names = {
            item.get("name")
            for item in abi
            if item.get("type") == "function"
        }

        self.assertIn("taoLoThuoc", function_names)
        self.assertIn("kiemDinhLoThuoc", function_names)
        self.assertIn("vanChuyenLoThuoc", function_names)
        self.assertIn("huyLoThuoc", function_names)

    def test_missing_provider_address_or_abi_raises_not_configured(self):
        service = BlockchainService(provider_url="", contract_address="", chain_id=11155111)

        with self.assertRaisesRegex(BlockchainNotConfigured, "Blockchain not configured"):
            service.validate_configuration()

    @patch("medicine.services.blockchain_service.Web3")
    def test_connect_checks_provider_and_creates_contract_instance(self, web3_class):
        web3_instance = MagicMock()
        web3_instance.is_connected.return_value = True
        web3_instance.eth.contract.return_value = "contract-instance"
        web3_class.return_value = web3_instance
        web3_class.HTTPProvider.return_value = "http-provider"
        web3_class.to_checksum_address.return_value = self.contract_address
        service = BlockchainService(
            provider_url="https://eth-sepolia.g.alchemy.com/v2/test-key",
            contract_address=self.contract_address,
            chain_id=11155111,
        )

        contract = service.connect()

        self.assertEqual(contract, "contract-instance")
        web3_class.HTTPProvider.assert_called_once_with(
            "https://eth-sepolia.g.alchemy.com/v2/test-key"
        )
        web3_instance.is_connected.assert_called_once()
        web3_instance.eth.contract.assert_called_once()

    def test_contract_write_wrappers_call_deployed_abi_functions(self):
        service = BlockchainService(
            provider_url="http://localhost:8545",
            contract_address=self.contract_address,
            chain_id=11155111,
        )
        service.contract = MagicMock()
        service.contract.functions.counter.return_value.call.return_value = (0, 1, 1, 1, 1)

        with (
            patch.object(service, "send_transaction", return_value=MagicMock()),
            patch.object(service, "receipt_payload", return_value={"tx_hash": "0x1"}),
        ):
            service.create_batch("Paracetamol", batch_number="BATCH001")
            service.produce_batch(1)
            service.inspect_batch(1, True, "0x")
            service.update_logistics(1)
            service.receive_at_pharmacy(1)
            service.sell_batch(1)
            service.recall_batch(1, "Quality issue found", "0x")
            service.cancel_batch(1, "Created by mistake")

        service.contract.functions.taoLoThuoc.assert_called_once_with("BATCH001")
        service.contract.functions.Cungcaplothuoc.assert_called_once_with(1)
        service.contract.functions.kiemDinhLoThuoc.assert_called_once_with(1, True, b"")
        service.contract.functions.vanChuyenLoThuoc.assert_called_once_with(1)
        service.contract.functions.nhaThuocNhanHang.assert_called_once_with(1)
        service.contract.functions.banHang.assert_called_once_with(1)
        service.contract.functions.thuHoiLoThuoc.assert_called_once_with(
            1,
            "Quality issue found",
            b"",
        )
        service.contract.functions.huyLoThuoc.assert_called_once_with(
            1,
            "Created by mistake",
        )

    def test_create_batch_checks_required_system_roles(self):
        service = BlockchainService(
            provider_url="http://localhost:8545",
            contract_address=self.contract_address,
            chain_id=11155111,
        )
        service.contract = MagicMock()
        service.contract.functions.counter.return_value.call.return_value = (0, 1, 0, 1, 1)

        with self.assertRaisesRegex(BlockchainTransactionError, "donViKiemDinh"):
            service.create_batch("Paracetamol", batch_number="BATCH001")

    def test_recall_uses_contract_safe_default_reason(self):
        service = BlockchainService(
            provider_url="http://localhost:8545",
            contract_address=self.contract_address,
            chain_id=11155111,
        )
        service.contract = MagicMock()

        with (
            patch.object(service, "_recall_role", return_value="pharmacy"),
            patch.object(service, "send_transaction", return_value=MagicMock()),
            patch.object(service, "receipt_payload", return_value={"tx_hash": "0x1"}),
        ):
            service.recall_batch(1, "", "0x")

        service.contract.functions.thuHoiLoThuoc.assert_called_once_with(
            1,
            DEFAULT_RECALL_REASON,
            b"",
        )

    def test_cancelled_status_maps_to_huy_lo_thuoc(self):
        service = MagicMock()
        service.cancel_batch.return_value = {"tx_hash": "0x1"}

        result = record_status_on_chain(
            {"blockchain_lot_id": 1},
            {"status": "Cancelled", "note": "Created by mistake"},
            blockchain_service=service,
        )

        self.assertEqual(result, {"tx_hash": "0x1"})
        service.cancel_batch.assert_called_once_with(1, "Created by mistake")

    def test_role_management_wrappers_call_owner_functions(self):
        service = BlockchainService(
            provider_url="http://localhost:8545",
            contract_address=self.contract_address,
            chain_id=11155111,
        )
        service.contract = MagicMock()
        receipt = MagicMock()
        receipt.transactionHash.hex.return_value = "0xrole"
        receipt.blockNumber = 12
        receipt.status = 1

        wallet = "0x0000000000000000000000000000000000000001"
        with patch.object(service, "send_transaction", return_value=receipt):
            add_payload = service.add_role_wallet("manufacturer", wallet)
            revoke_payload = service.revoke_role("inspector", 2, "Bad actor")
            activate_payload = service.activate_role("logistics", 3)

        service.contract.functions.themNhaSanXuat.assert_called_once()
        service.contract.functions.thuHoiRoleDonViKiemDinh.assert_called_once_with(
            2,
            "Bad actor",
        )
        service.contract.functions.kichHoatLaiRoleDonViVanChuyen.assert_called_once_with(3)
        self.assertEqual(add_payload["tx_hash"], "0xrole")
        self.assertEqual(revoke_payload["role_id"], 2)
        self.assertEqual(activate_payload["role"], "logistics")

    def test_get_stage_text_reads_cac_lo_thuoc_view(self):
        service = BlockchainService(
            provider_url="http://localhost:8545",
            contract_address=self.contract_address,
            chain_id=11155111,
        )
        service.contract = MagicMock()
        service.contract.functions.cacLoThuoc.return_value.call.return_value = (
            1,
            "BATCH001",
            1,
            2,
            3,
            4,
            3,
        )

        self.assertEqual(service.get_stage_text(1), "InTransit")
        service.contract.functions.cacLoThuoc.assert_called_once_with(1)

    def test_status_event_payload_normalizes_contract_event(self):
        service = BlockchainService(
            provider_url="http://localhost:8545",
            contract_address=self.contract_address,
            chain_id=11155111,
        )
        payload = service.status_event_payload({
            "event": "CapNhatTrangThai",
            "args": {
                "idLoThuoc": 1,
                "giaiDoan": 3,
                "nguoiCapNhat": "0xabc",
                "thoiGian": 1710000000,
                "ghiChu": "Moved to logistics",
            },
            "transactionHash": FakeEventHash("0xtx"),
            "blockHash": FakeEventHash("0xblock"),
            "blockNumber": 123,
            "logIndex": 4,
            "transactionIndex": 2,
        })

        self.assertEqual(payload["event_name"], "CapNhatTrangThai")
        self.assertEqual(payload["lot_id"], 1)
        self.assertEqual(payload["stage_text"], "InTransit")
        self.assertEqual(payload["tx_hash"], "0xtx")
        self.assertEqual(payload["block_number"], 123)


@override_settings(
    ALLOWED_HOSTS=["testserver", "localhost", "127.0.0.1"],
    PASSWORD_HASHERS=["django.contrib.auth.hashers.MD5PasswordHasher"],
    BLOCKCHAIN_ENABLED=False,
    WALLET_AUTH_ROLE_SOURCE="env",
)
class MedicineApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        FakeMedicineRepository.created_payloads = []
        FakeMedicineRepository.updated_payloads = []
        FakeMedicineRepository.should_duplicate = False
        FakeMedicineRecordRepository.created_payloads = []
        FakeMedicineRecordRepository.updated_payloads = []
        FakeBlockchainJobService.enqueued = []
        self.manufacturer_group, _ = Group.objects.get_or_create(name="manufacturer")
        self.inspector_group, _ = Group.objects.get_or_create(name="inspector")
        self.pharmacy_group, _ = Group.objects.get_or_create(name="pharmacy")
        self.user = User.objects.create_user(username="manufacturer", password="pass123")
        self.user.groups.add(self.manufacturer_group)
        self.inspector_user = User.objects.create_user(username="inspector", password="pass123")
        self.inspector_user.groups.add(self.inspector_group)
        self.pharmacy_user = User.objects.create_user(username="pharmacy", password="pass123")
        self.pharmacy_user.groups.add(self.pharmacy_group)
        self.admin_user = User.objects.create_user(username="admin", password="pass123")
        self.admin_user.groups.add(Group.objects.get_or_create(name="admin")[0])

    @override_settings(MANUFACTURER_PRIVATE_KEY="0x" + "11" * 32, WALLET_AUTH_ROLE_SOURCE="env")
    def test_login_refresh_and_me_endpoints(self):
        private_key = "0x" + "11" * 32
        account = Account.from_key(private_key)

        nonce_response = self.client.post(
            "/api/auth/wallet/nonce/",
            {"wallet": account.address},
            format="json",
        )
        message = nonce_response.data["data"]["message"]
        signature = Account.sign_message(
            encode_defunct(text=message),
            private_key=private_key,
        ).signature.hex()
        login_response = self.client.post(
            "/api/auth/login/",
            {"wallet": account.address, "signature": signature},
            format="json",
        )

        self.assertEqual(login_response.status_code, 200)
        self.assertEqual(login_response.data["status"], "success")
        self.assertIn("access", login_response.data["data"])
        self.assertIn("refresh", login_response.data["data"])
        self.assertEqual(login_response.data["data"]["user"]["roles"], ["manufacturer"])
        self.assertEqual(login_response.data["data"]["auth_method"], "wallet")

        access = login_response.data["data"]["access"]
        refresh = login_response.data["data"]["refresh"]
        me_response = self.client.get(
            "/api/auth/me/",
            HTTP_AUTHORIZATION=f"Bearer {access}",
        )

        self.assertEqual(me_response.status_code, 200)
        self.assertEqual(me_response.data["data"]["roles"], ["manufacturer"])
        self.assertEqual(
            me_response.data["data"]["wallet_address"].lower(),
            account.address.lower(),
        )

        refresh_response = self.client.post(
            "/api/auth/refresh/",
            {"refresh": refresh},
            format="json",
        )

        self.assertEqual(refresh_response.status_code, 200)
        self.assertIn("access", refresh_response.data["data"])

    @override_settings(MANUFACTURER_PRIVATE_KEY="0x" + "11" * 32, WALLET_AUTH_ROLE_SOURCE="env")
    def test_wallet_login_issues_jwt_for_configured_role_wallet(self):
        private_key = "0x" + "11" * 32
        account = Account.from_key(private_key)

        nonce_response = self.client.post(
            "/api/auth/wallet/nonce/",
            {"wallet": account.address},
            format="json",
        )

        self.assertEqual(nonce_response.status_code, 200)
        self.assertEqual(nonce_response.data["data"]["role"], "manufacturer")

        message = nonce_response.data["data"]["message"]
        signature = Account.sign_message(
            encode_defunct(text=message),
            private_key=private_key,
        ).signature.hex()
        login_response = self.client.post(
            "/api/auth/wallet-login/",
            {"wallet": account.address, "signature": signature},
            format="json",
        )

        self.assertEqual(login_response.status_code, 200)
        self.assertEqual(login_response.data["data"]["role"], "manufacturer")
        self.assertEqual(login_response.data["data"]["auth_method"], "wallet")
        self.assertIn("access", login_response.data["data"])

        access = login_response.data["data"]["access"]
        me_response = self.client.get(
            "/api/auth/me/",
            HTTP_AUTHORIZATION=f"Bearer {access}",
        )

        self.assertEqual(me_response.status_code, 200)
        self.assertEqual(me_response.data["data"]["roles"], ["manufacturer"])
        self.assertEqual(
            me_response.data["data"]["wallet_address"].lower(),
            account.address.lower(),
        )

    def test_wallet_nonce_rejects_unconfigured_wallet(self):
        account = Account.from_key("0x" + "22" * 32)

        response = self.client.post(
            "/api/auth/wallet/nonce/",
            {"wallet": account.address},
            format="json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["status"], "error")

    @patch("medicine.views.MedicineRepository", FakeMedicineRepository)
    def test_get_medicines_returns_consistent_response(self):
        response = self.client.get("/api/medicines/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "success")
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["data"][0]["batch_number"], "BATCH001")
        self.assertEqual(response.data["pagination"]["limit"], 50)
        self.assertFalse(response.data["pagination"]["has_more"])

    @patch("medicine.views.MedicineRepository", FakeMedicineRepository)
    def test_get_medicines_does_not_apply_hidden_limit(self):
        repo = FakeMedicineRepository()
        medicines = repo.find_all()

        self.assertEqual(len(medicines), 1)
        self.assertIsNone(repo.last_limit)

    @patch("medicine.views.MedicineRepository", FakeMedicineRepository)
    def test_search_medicines_uses_repository_search(self):
        response = self.client.get("/api/search/?q=MED001")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["data"][0]["medicine_code"], "MED001")

    @patch("medicine.services.medicine_service.MedicineRepository", FakeMedicineRepository)
    def test_post_medicine_uses_standard_status(self):
        self.client.force_authenticate(user=self.user)
        response = self.client.post(
            "/api/medicines/",
            {
                "name": "Ibuprofen 400mg",
                "manufacturer": "TraceMed Pharma",
                "batch_number": "BATCH003",
                "expiration_date": "2028-01-31",
                "location": "Factory C",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], "success")
        self.assertEqual(FakeMedicineRepository.created_payloads[0]["status"], "Created")
        self.assertEqual(
            FakeMedicineRepository.created_payloads[0]["blockchain_sync_status"],
            "disabled",
        )

    @override_settings(BLOCKCHAIN_ENABLED=True)
    @patch("medicine.services.medicine_service.BlockchainJobService", FakeBlockchainJobService)
    @patch("medicine.services.medicine_service.MedicineRepository", FakeMedicineRepository)
    def test_post_medicine_queues_blockchain_job_when_enabled(self):
        self.client.force_authenticate(user=self.user)

        response = self.client.post(
            "/api/medicines/",
            {
                "name": "Ibuprofen 400mg",
                "manufacturer": "TraceMed Pharma",
                "batch_number": "BATCH003",
                "expiration_date": "2028-01-31",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["message"], "Medicine added; blockchain sync queued")
        self.assertEqual(len(FakeMedicineRepository.created_payloads), 1)
        self.assertEqual(FakeBlockchainJobService.enqueued[0]["job_type"], "create_lot")
        self.assertEqual(
            FakeMedicineRepository.updated_payloads[0]["data"]["blockchain_sync_status"],
            "pending",
        )
        self.assertEqual(
            FakeMedicineRepository.updated_payloads[0]["data"]["blockchain_job_id"],
            "job-create",
        )

    @patch("medicine.services.medicine_service.MedicineRepository", FakeMedicineRepository)
    def test_post_medicine_duplicate_batch_returns_409(self):
        self.client.force_authenticate(user=self.user)
        FakeMedicineRepository.should_duplicate = True

        response = self.client.post(
            "/api/medicines/",
            {
                "name": "Ibuprofen 400mg",
                "manufacturer": "TraceMed Pharma",
                "batch_number": "BATCH001",
                "expiration_date": "2028-01-31",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 409)
        self.assertEqual(response.data["message"], "Medicine batch_number already exists")

    @patch("medicine.views.MedicineRepository", FakeMedicineRepository)
    def test_put_medicine_unchanged_returns_success_not_404(self):
        self.client.force_authenticate(user=self.user)

        response = self.client.put(
            f"/api/medicines/{MEDICINE['_id']}/",
            {
                "name": "Paracetamol 500mg",
                "manufacturer": "TraceMed Pharma",
                "batch_number": "BATCH001",
                "expiration_date": "2027-12-31",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["message"], "Medicine unchanged")

    @patch("medicine.views.MedicineRepository", FakeMedicineRepository)
    def test_post_medicine_requires_authenticated_role(self):
        response = self.client.post(
            "/api/medicines/",
            {
                "name": "Ibuprofen 400mg",
                "manufacturer": "TraceMed Pharma",
                "batch_number": "BATCH003",
                "expiration_date": "2028-01-31",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 401)

    @patch("medicine.views.MedicineRepository", FakeMedicineRepository)
    def test_post_medicine_rejects_wrong_role(self):
        self.client.force_authenticate(user=self.pharmacy_user)
        response = self.client.post(
            "/api/medicines/",
            {
                "name": "Ibuprofen 400mg",
                "manufacturer": "TraceMed Pharma",
                "batch_number": "BATCH003",
                "expiration_date": "2028-01-31",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 403)

    @patch("medicine.views.MedicineRepository", FakeMedicineRepository)
    def test_batch_qr_is_public_read_response(self):
        response = self.client.get(
            "/api/batches/BATCH001/qr/",
            HTTP_ORIGIN="http://localhost:3000",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["access-control-allow-origin"], "http://localhost:3000")
        self.assertEqual(response.data["status"], "success")
        self.assertEqual(response.data["data"]["batch_number"], "BATCH001")
        self.assertEqual(response.data["data"]["status"], "Inspected")
        self.assertEqual(response.data["data"]["medicine_code"], "MED001")
        self.assertEqual(response.data["data"]["generic_name"], "Paracetamol")
        self.assertEqual(response.data["data"]["dosage_form"], "Tablet")
        self.assertEqual(response.data["data"]["strength"], "500mg")
        self.assertEqual(response.data["data"]["manufacture_date"], "2026-01-15")
        self.assertEqual(response.data["data"]["storage_condition"], "Store below 30C")
        self.assertEqual(response.data["data"]["quality_status"], "Passed")
        self.assertEqual(response.data["data"]["blockchain_sync_status"], "disabled")

    @patch("medicine.views.BlockchainHashRepository", FakeBlockchainEventRepository)
    @patch("medicine.views.MedicineRecordRepository", FakeMedicineRecordRepository)
    @patch("medicine.views.MedicineRepository", FakeMedicineRepository)
    def test_batch_history_returns_medicine_and_records(self):
        response = self.client.get("/api/batches/BATCH001/history/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "success")
        self.assertEqual(response.data["data"]["medicine"]["batch_number"], "BATCH001")
        self.assertEqual(response.data["data"]["history"][0]["batch_number"], "BATCH001")
        self.assertEqual(response.data["data"]["backend_history_count"], 1)
        self.assertEqual(response.data["data"]["blockchain_history_count"], 1)
        self.assertEqual(
            {item["source"] for item in response.data["data"]["history"]},
            {"backend", "blockchain"},
        )

    @patch("medicine.views.MedicineRecordRepository", FakeMedicineRecordRepository)
    @patch("medicine.views.MedicineRepository", FakeMedicineRepository)
    def test_batch_history_returns_404_when_batch_missing(self):
        response = self.client.get("/api/batches/UNKNOWN/history/")

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data["status"], "error")
        self.assertEqual(response.data["message"], "Batch not found")

    @patch("medicine.views.BlockchainService")
    def test_blockchain_status_endpoint_is_public_read_response(self, service_class):
        service = MagicMock()
        service.status.return_value = {
            "configured": True,
            "connected": True,
            "contract_address": "0xf9592BDC391C778F2BE7Eb3F736784e505E0B534",
            "chain_id": 11155111,
        }
        service_class.return_value = service

        response = self.client.get("/api/blockchain/status/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["status"], "success")
        self.assertTrue(response.data["data"]["connected"])
        self.assertFalse(response.data["data"]["blockchain_enabled"])

    @patch("medicine.views.SyncAuditService")
    def test_blockchain_sync_audit_endpoint_returns_summary(self, service_class):
        service = MagicMock()
        service.audit_medicines.return_value = {
            "summary": {
                "total": 1,
                "synced": 1,
                "failed": 0,
                "disabled": 0,
                "skipped": 0,
                "ok": 0,
                "status_mismatch": 1,
            },
            "items": [
                {
                    "batch_number": "BATCH001",
                    "mongo_status": "Delivered",
                    "blockchain_status": "InTransit",
                    "audit_status": "status_mismatch",
                }
            ],
        }
        service_class.return_value = service

        response = self.client.get(
            "/api/blockchain/sync-audit/?check_chain=false&only_problems=true"
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        service.audit_medicines.assert_called_once_with(
            check_chain=False,
            only_problems=True,
        )

    @patch("medicine.views.BlockchainService")
    def test_blockchain_lot_endpoint_reads_contract_lot(self, service_class):
        service = MagicMock()
        service.get_batch.return_value = {
            "lot_id": 1,
            "name": "BATCH001",
            "stage": 3,
            "stage_text": "InTransit",
        }
        service_class.return_value = service

        response = self.client.get("/api/blockchain/lots/1/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["data"]["stage_text"], "InTransit")
        service.get_batch.assert_called_once_with(1)

    @patch("medicine.views.BlockchainHashRepository", FakeBlockchainEventRepository)
    def test_blockchain_lot_history_reads_persisted_events(self):
        response = self.client.get("/api/blockchain/lots/1/history/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["data"][0]["tx_hash"], "0xtx")

    @patch("medicine.views.BlockchainHashRepository", FakeBlockchainEventRepository)
    def test_blockchain_events_endpoint_lists_persisted_events(self):
        response = self.client.get("/api/blockchain/events/")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["count"], 1)
        self.assertEqual(response.data["data"][0]["event_name"], "CapNhatTrangThai")

    @patch("medicine.views.BlockchainService")
    def test_blockchain_role_add_requires_admin_role(self, service_class):
        service = MagicMock()
        service.add_role_wallet.return_value = {"tx_hash": "0xrole"}
        service_class.return_value = service
        self.client.force_authenticate(user=self.pharmacy_user)

        denied = self.client.post(
            "/api/blockchain/roles/add/",
            {
                "role": "manufacturer",
                "wallet": "0x0000000000000000000000000000000000000001",
            },
            format="json",
        )

        self.assertEqual(denied.status_code, 403)
        service.add_role_wallet.assert_not_called()

        self.client.force_authenticate(user=self.admin_user)
        response = self.client.post(
            "/api/blockchain/roles/add/",
            {
                "role": "manufacturer",
                "wallet": "0x0000000000000000000000000000000000000001",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 200)
        service.add_role_wallet.assert_called_once_with(
            "manufacturer",
            "0x0000000000000000000000000000000000000001",
        )

    @patch("medicine.services.record_service.MedicineRecordRepository", FakeMedicineRecordRepository)
    @patch("medicine.services.record_service.MedicineRepository", FakeMedicineRepository)
    def test_post_record_saves_to_record_repository(self):
        self.client.force_authenticate(user=self.pharmacy_user)
        response = self.client.post(
            "/api/records/",
            {
                "batch_number": "BATCH001",
                "location": "Warehouse A",
                "status": "Delivered",
                "temperature": 24.0,
                "humidity": 60.0,
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["status"], "success")
        self.assertEqual(len(FakeMedicineRecordRepository.created_payloads), 1)
        saved = FakeMedicineRecordRepository.created_payloads[0]
        self.assertEqual(saved["batch_number"], "BATCH001")
        self.assertEqual(saved["medicine_id"], MEDICINE["_id"])
        self.assertEqual(saved["medicine_name"], MEDICINE["name"])
        self.assertEqual(saved["blockchain_sync_status"], "disabled")
        medicine_update = FakeMedicineRepository.updated_payloads[0]["data"]
        self.assertEqual(medicine_update["status"], "Delivered")
        self.assertEqual(medicine_update["location"], "Warehouse A")
        self.assertEqual(medicine_update["temperature"], 24.0)
        self.assertEqual(medicine_update["humidity"], 60.0)

    @patch("medicine.services.record_service.MedicineRecordRepository", FakeMedicineRecordRepository)
    @patch("medicine.services.record_service.MedicineRepository", FakeObjectIdMedicineRepository)
    def test_post_record_normalizes_object_id_medicine_id_to_string(self):
        self.client.force_authenticate(user=self.pharmacy_user)
        response = self.client.post(
            "/api/records/",
            {
                "batch_number": "BATCH001",
                "location": "Warehouse A",
                "status": "Delivered",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        saved = FakeMedicineRecordRepository.created_payloads[0]
        self.assertEqual(saved["medicine_id"], MEDICINE["_id"])

    @override_settings(BLOCKCHAIN_ENABLED=True)
    @patch("medicine.services.record_service.BlockchainJobService", FakeBlockchainJobService)
    @patch("medicine.services.record_service.MedicineRecordRepository", FakeMedicineRecordRepository)
    @patch("medicine.services.record_service.MedicineRepository", FakeMedicineRepository)
    def test_post_record_queues_blockchain_job_when_enabled(self, *_mocks):
        self.client.force_authenticate(user=self.pharmacy_user)

        response = self.client.post(
            "/api/records/",
            {
                "batch_number": "BATCH001",
                "location": "Warehouse A",
                "status": "Delivered",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["message"], "Record added; blockchain sync queued")
        self.assertEqual(len(FakeMedicineRecordRepository.created_payloads), 1)
        self.assertEqual(FakeBlockchainJobService.enqueued[0]["job_type"], "record_status")
        self.assertEqual(
            FakeMedicineRecordRepository.updated_payloads[0]["data"]["blockchain_sync_status"],
            "pending",
        )
        self.assertEqual(
            FakeMedicineRecordRepository.updated_payloads[0]["data"]["blockchain_job_id"],
            "job-record",
        )
        self.assertNotIn("status", FakeMedicineRepository.updated_payloads[0]["data"])
        self.assertNotIn("location", FakeMedicineRepository.updated_payloads[0]["data"])

    @override_settings(BLOCKCHAIN_ENABLED=True)
    @patch("medicine.services.record_service.BlockchainJobService", FakeBlockchainJobService)
    @patch("medicine.services.record_service.MedicineRecordRepository", FakeMedicineRecordRepository)
    @patch("medicine.services.record_service.MedicineRepository", FakeMedicineRepository)
    def test_post_record_does_not_advance_current_status_until_job_confirms(self, *_mocks):
        self.client.force_authenticate(user=self.inspector_user)

        response = self.client.post(
            "/api/records/",
            {
                "batch_number": "BATCH001",
                "location": "Quality Lab 1",
                "status": "Inspected",
                "quality_status": "Failed",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 201)
        self.assertEqual(response.data["data"]["blockchain_sync_status"], "pending")
        self.assertNotIn("status", FakeMedicineRepository.updated_payloads[0]["data"])
        self.assertNotIn("quality_status", FakeMedicineRepository.updated_payloads[0]["data"])

    @override_settings(BLOCKCHAIN_ENABLED=True)
    @patch("medicine.services.record_service.MedicineRecordRepository", FakeMedicineRecordRepository)
    @patch("medicine.services.record_service.MedicineRepository", FakeMedicineRepository)
    def test_post_record_rejects_wrong_blockchain_actor_role(self):
        self.client.force_authenticate(user=self.pharmacy_user)

        response = self.client.post(
            "/api/records/",
            {
                "batch_number": "BATCH001",
                "location": "Quality Lab 1",
                "status": "Inspected",
                "quality_status": "Passed",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 403)
        self.assertEqual(FakeMedicineRecordRepository.created_payloads, [])

    @patch("medicine.services.record_service.MedicineRecordRepository", FakeMedicineRecordRepository)
    @patch("medicine.services.record_service.MedicineRepository", FakeMedicineRepository)
    def test_post_record_rejects_missing_batch(self):
        self.client.force_authenticate(user=self.pharmacy_user)

        response = self.client.post(
            "/api/records/",
            {
                "batch_number": "UNKNOWN",
                "location": "Warehouse A",
                "status": "Delivered",
            },
            format="json",
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(response.data["message"], "Batch not found")
        self.assertEqual(FakeMedicineRecordRepository.created_payloads, [])


class BlockchainJobServiceTests(TestCase):
    def test_record_status_job_updates_record_and_medicine_after_chain_success(self):
        job_repository = FakeBlockchainJobRepository([
            {
                "_id": "job-record",
                "job_type": "record_status",
                "medicine_id": MEDICINE["_id"],
                "record_id": RECORD["_id"],
                "payload": {
                    "medicine": {**MEDICINE, "blockchain_lot_id": 1},
                    "record": {**RECORD, "status": "Delivered", "batch_number": "BATCH001"},
                },
            }
        ])
        medicine_repository = MagicMock()
        medicine_repository.find_by_batch_number.return_value = {
            **MEDICINE,
            "blockchain_lot_id": 1,
        }
        record_repository = MagicMock()
        blockchain_service = MagicMock()
        blockchain_service.receive_at_pharmacy.return_value = {
            "tx_hash": "0xdelivered",
            "lot_id": 1,
            "stage_text": "Delivered",
        }

        payload = BlockchainJobService(
            job_repository=job_repository,
            medicine_repository=medicine_repository,
            record_repository=record_repository,
            blockchain_service=blockchain_service,
        ).process_pending()

        self.assertEqual(payload["synced"], 1)
        record_repository.update_by_id.assert_called_once()
        medicine_repository.update_by_id.assert_called_once()
        medicine_update = medicine_repository.update_by_id.call_args.args[1]
        self.assertEqual(medicine_update["status"], "Delivered")
        self.assertEqual(medicine_update["blockchain_sync_status"], "synced")
        self.assertEqual(job_repository.synced[0]["id"], "job-record")


class BlockchainReconciliationServiceTests(TestCase):
    def test_reconcile_status_events_updates_current_medicine_state(self):
        event_repository = MagicMock()
        event_repository.find_events.return_value = [
            {
                "event_name": "CapNhatTrangThai",
                "medicine_id": MEDICINE["_id"],
                "batch_number": "BATCH001",
                "blockchain_lot_id": 1,
                "stage_text": "Delivered",
                "tx_hash": "0xdelivered",
            }
        ]
        medicine_repository = MagicMock()

        payload = BlockchainReconciliationService(
            event_repository=event_repository,
            medicine_repository=medicine_repository,
        ).reconcile_status_events()

        self.assertEqual(payload["updated"], 1)
        medicine_repository.update_by_id.assert_called_once()
        update = medicine_repository.update_by_id.call_args.args[1]
        self.assertEqual(update["status"], "Delivered")
        self.assertEqual(update["blockchain_hash"], "0xdelivered")
        self.assertEqual(update["blockchain_sync_status"], "synced")


class SyncAuditServiceTests(TestCase):
    def test_audit_marks_status_mismatch_between_mongo_and_blockchain(self):
        medicine_repository = MagicMock()
        medicine_repository.find_all.return_value = [
            {
                **MEDICINE,
                "status": "Delivered",
                "blockchain_sync_status": "synced",
                "blockchain_lot_id": 1,
            }
        ]
        blockchain_service = MagicMock()
        blockchain_service.get_batch.return_value = {"stage_text": "InTransit"}

        payload = SyncAuditService(
            medicine_repository=medicine_repository,
            blockchain_service=blockchain_service,
        ).audit_medicines()

        self.assertEqual(payload["summary"]["synced"], 1)
        self.assertEqual(payload["summary"]["status_mismatch"], 1)
        self.assertEqual(payload["items"][0]["audit_status"], "status_mismatch")


class BlockchainEventSyncServiceTests(TestCase):
    def test_sync_events_chunks_upserts_and_checkpoints_with_medicine_mapping(self):
        blockchain_service = MagicMock()
        blockchain_service.get_events.return_value = [
            {
                "event_name": "CapNhatTrangThai",
                "lot_id": 1,
                "blockchain_lot_id": 1,
                "stage": 3,
                "stage_text": "InTransit",
                "tx_hash": "0xtx",
                "block_number": 123,
                "log_index": 4,
            }
        ]
        event_repository = MagicMock()
        event_repository.find_latest_event.return_value = None
        event_repository.upsert_event.return_value = True
        medicine_repository = MagicMock()
        medicine_repository.find_by_blockchain_lot_id.return_value = {
            **MEDICINE,
            "blockchain_lot_id": 1,
        }
        state_repository = MagicMock()
        state_repository.get_state.return_value = {"last_scanned_block": 120}

        payload = BlockchainEventSyncService(
            blockchain_service=blockchain_service,
            event_repository=event_repository,
            medicine_repository=medicine_repository,
            state_repository=state_repository,
            chunk_size=10,
            deployment_block=100,
        ).sync_events(to_block=130)

        blockchain_service.get_events.assert_called_once_with(
            from_block=121,
            to_block=130,
            event_names=(
                "CapNhatTrangThai",
                "NhaSanXuatAdded",
                "DonViKiemDinhAdded",
                "DonViVanChuyenAdded",
                "NhaThuocAdded",
                "RoleRevoked",
                "RoleActivated",
            ),
        )
        self.assertEqual(payload["fetched"], 1)
        self.assertEqual(payload["created"], 1)
        self.assertEqual(payload["last_scanned_block"], 130)
        state_repository.save_checkpoint.assert_called_once_with(
            "all_contract_events",
            130,
        )
        saved_event = event_repository.upsert_event.call_args.args[0]
        self.assertEqual(saved_event["event_uid"], "0xtx:4")
        self.assertEqual(saved_event["batch_number"], "BATCH001")
        self.assertEqual(saved_event["medicine_id"], MEDICINE["_id"])

    def test_sync_events_checkpoints_empty_chunks(self):
        blockchain_service = MagicMock()
        blockchain_service.get_events.return_value = []
        event_repository = MagicMock()
        event_repository.find_latest_event.return_value = None
        state_repository = MagicMock()
        state_repository.get_state.return_value = None

        payload = BlockchainEventSyncService(
            blockchain_service=blockchain_service,
            event_repository=event_repository,
            medicine_repository=MagicMock(),
            state_repository=state_repository,
            chunk_size=10,
            deployment_block=100,
        ).sync_events(to_block=119)

        self.assertEqual(payload["chunks"], 2)
        self.assertEqual(payload["fetched"], 0)
        self.assertEqual(payload["last_scanned_block"], 119)
        self.assertEqual(state_repository.save_checkpoint.call_count, 2)
