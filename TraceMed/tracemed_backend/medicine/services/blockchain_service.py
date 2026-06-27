import json
from pathlib import Path

from django.conf import settings
from eth_abi import encode
from eth_account.messages import encode_defunct
from eth_utils import event_abi_to_log_topic
from web3 import Web3
from web3._utils.events import get_event_data


STATUS_FUNCTIONS = {
    "Produced": "Cungcaplothuoc",
    "Inspected": "kiemDinhLoThuoc",
    "InTransit": "vanChuyenLoThuoc",
    "Delivered": "nhaThuocNhanHang",
    "Sold": "banHang",
    "Recalled": "thuHoiLoThuoc",
    "Cancelled": "huyLoThuoc",
}

STAGE_TEXT = {
    0: "Created",
    1: "Produced",
    2: "Inspected",
    3: "InTransit",
    4: "Delivered",
    5: "Sold",
    6: "Recalled",
    7: "Cancelled",
}

RECALL_ROLE_BY_STAGE = {
    1: "manufacturer",
    2: "inspector",
    3: "logistics",
    4: "pharmacy",
    5: "pharmacy",
}

BLOCKCHAIN_EVENT_NAMES = (
    "CapNhatTrangThai",
    "NhaSanXuatAdded",
    "DonViKiemDinhAdded",
    "DonViVanChuyenAdded",
    "NhaThuocAdded",
    "RoleRevoked",
    "RoleActivated",
)

COUNTER_FIELDS = (
    "loThuoc",
    "nhaSanXuat",
    "donViKiemDinh",
    "donViVanChuyen",
    "nhaThuoc",
)

REQUIRED_SYSTEM_COUNTERS = (
    "nhaSanXuat",
    "donViKiemDinh",
    "donViVanChuyen",
    "nhaThuoc",
)

ROLE_ADD_FUNCTIONS = {
    "manufacturer": "themNhaSanXuat",
    "inspector": "themDonViKiemDinh",
    "logistics": "themDonViVanChuyen",
    "pharmacy": "themNhaThuoc",
}

ROLE_REVOKE_FUNCTIONS = {
    "manufacturer": "thuHoiRoleNhaSanXuat",
    "inspector": "thuHoiRoleDonViKiemDinh",
    "logistics": "thuHoiRoleDonViVanChuyen",
    "pharmacy": "thuHoiRoleNhaThuoc",
}

ROLE_ACTIVATE_FUNCTIONS = {
    "manufacturer": "kichHoatLaiRoleNhaSanXuat",
    "inspector": "kichHoatLaiRoleDonViKiemDinh",
    "logistics": "kichHoatLaiRoleDonViVanChuyen",
    "pharmacy": "kichHoatLaiRoleNhaThuoc",
}

ROLE_LOOKUP_FUNCTIONS = {
    "manufacturer": ("idNhaSanXuat", "nhaSanXuats"),
    "inspector": ("idDonViKiemDinh", "donViKiemDinhs"),
    "logistics": ("idDonViVanChuyen", "donViVanChuyens"),
    "pharmacy": ("idNhaThuoc", "nhaThuocs"),
}

FAILED_QUALITY_STATUSES = {
    "failed",
    "fail",
    "rejected",
    "khong dat",
    "khong_dat",
}

DEFAULT_RECALL_REASON = "Recalled by TraceMed"
DEFAULT_CANCEL_REASON = "Cancelled by manufacturer"
DEFAULT_ROLE_REVOKE_REASON = "Role revoked by admin"
MIN_RECALL_REASON_LENGTH = 10
MIN_CANCEL_REASON_LENGTH = 5
MIN_ROLE_REVOKE_REASON_LENGTH = 5


class BlockchainConfigError(Exception):
    """Backward-compatible name used by existing API views."""


class BlockchainNotConfigured(BlockchainConfigError):
    """Raised when backend cannot build a usable blockchain client."""


class BlockchainTransactionError(Exception):
    pass


class BlockchainService:
    abi_filename = "MedicineTraceabilityABI.json"
    default_error = "Blockchain not configured"

    def __init__(
        self,
        provider_url=None,
        contract_address=None,
        chain_id=None,
        private_key=None,
        abi_path=None,
        role_private_keys=None,
    ):
        self.provider_url = (
            settings.WEB3_PROVIDER_URL if provider_url is None else provider_url
        )
        self.contract_address = (
            settings.CONTRACT_ADDRESS if contract_address is None else contract_address
        )
        self.chain_id = settings.CHAIN_ID if chain_id is None else chain_id
        self.private_key = settings.PRIVATE_KEY if private_key is None else private_key
        self.role_private_keys = role_private_keys or {
            "admin": getattr(settings, "ADMIN_PRIVATE_KEY", ""),
            "manufacturer": getattr(settings, "MANUFACTURER_PRIVATE_KEY", ""),
            "inspector": getattr(settings, "INSPECTOR_PRIVATE_KEY", ""),
            "logistics": getattr(settings, "LOGISTICS_PRIVATE_KEY", ""),
            "pharmacy": getattr(settings, "PHARMACY_PRIVATE_KEY", ""),
        }
        self.abi_path = Path(abi_path) if abi_path else self._default_abi_path()
        self.web3 = None
        self.contract = None

    @classmethod
    def _default_abi_path(cls):
        return Path(__file__).resolve().parents[1] / "contracts" / cls.abi_filename

    def validate_configuration(self):
        missing = []
        if not self.provider_url:
            missing.append("WEB3_PROVIDER_URL")
        if not self.contract_address:
            missing.append("CONTRACT_ADDRESS")
        if not self.abi_path.exists():
            missing.append(self.abi_filename)

        if missing:
            raise BlockchainNotConfigured(
                f"{self.default_error}: missing {', '.join(missing)}"
            )

    def load_abi(self):
        self.validate_configuration()
        try:
            abi = json.loads(self.abi_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            raise BlockchainNotConfigured(
                f"{self.default_error}: invalid {self.abi_filename}"
            ) from exc

        if not isinstance(abi, list) or not abi:
            raise BlockchainNotConfigured(
                f"{self.default_error}: invalid {self.abi_filename}"
            )
        return abi

    def connect(self):
        abi = self.load_abi()
        try:
            checksum_address = Web3.to_checksum_address(self.contract_address)
        except ValueError as exc:
            raise BlockchainNotConfigured(
                f"{self.default_error}: invalid CONTRACT_ADDRESS"
            ) from exc

        self.web3 = Web3(Web3.HTTPProvider(self.provider_url))
        if not self.web3.is_connected():
            raise BlockchainNotConfigured(
                f"{self.default_error}: provider is not connected"
            )

        self.contract = self.web3.eth.contract(address=checksum_address, abi=abi)
        return self.contract

    def get_contract(self):
        if self.contract is None:
            return self.connect()
        return self.contract

    def get_private_key(self, role=None):
        if role:
            private_key = self.role_private_keys.get(role, "")
            if private_key:
                return private_key
        return self.private_key

    def get_account(self, role=None):
        private_key = self.get_private_key(role)
        if not private_key:
            key_name = f"{role.upper()}_PRIVATE_KEY" if role else "PRIVATE_KEY"
            raise BlockchainNotConfigured(f"{self.default_error}: missing {key_name}")
        if self.web3 is None:
            self.connect()
        return self.web3.eth.account.from_key(private_key)

    def send_transaction(self, function_call, role=None):
        private_key = self.get_private_key(role)
        account = self.get_account(role)
        try:
            tx_params = {
                "from": account.address,
                "nonce": self.web3.eth.get_transaction_count(account.address),
                "chainId": int(self.chain_id),
            }
            try:
                estimated_gas = function_call.estimate_gas({"from": account.address})
                tx_params["gas"] = int(estimated_gas * 1.2)
            except Exception:
                pass

            tx = function_call.build_transaction(tx_params)
            signed_tx = self.web3.eth.account.sign_transaction(
                tx,
                private_key=private_key,
            )
            tx_hash = self.web3.eth.send_raw_transaction(signed_tx.raw_transaction)
            receipt = self.web3.eth.wait_for_transaction_receipt(tx_hash)
        except Exception as exc:
            raise BlockchainTransactionError(str(exc)) from exc

        if receipt.status != 1:
            raise BlockchainTransactionError("Blockchain transaction reverted")
        return receipt

    def sign_inspection_message(self, contract_lothuoc_id, passed):
        account = self.get_account("inspector")
        message_hash = Web3.keccak(
            encode(["uint64", "bool"], [int(contract_lothuoc_id), bool(passed)])
        )
        signed = account.sign_message(encode_defunct(message_hash))
        return signed.signature

    def sign_recall_message(self, contract_lothuoc_id, reason, role):
        account = self.get_account(role)
        message_hash = Web3.keccak(
            encode(["uint64", "string"], [int(contract_lothuoc_id), reason])
        )
        signed = account.sign_message(encode_defunct(message_hash))
        return signed.signature

    def get_status_events_from_receipt(self, receipt):
        contract = self.get_contract()
        return contract.events.CapNhatTrangThai().process_receipt(receipt)

    def receipt_payload(self, receipt):
        events = self.get_status_events_from_receipt(receipt)
        first_event_args = events[0]["args"] if events else {}
        lot_id = first_event_args.get("idLoThuoc")
        stage = first_event_args.get("giaiDoan")
        return {
            "tx_hash": receipt.transactionHash.hex(),
            "block_number": receipt.blockNumber,
            "lot_id": lot_id,
            "stage": stage,
            "stage_text": stage_to_text(stage),
            "updated_by": first_event_args.get("nguoiCapNhat"),
            "timestamp": first_event_args.get("thoiGian"),
            "note": first_event_args.get("ghiChu"),
        }

    def create_batch(self, name, description="", batch_number="", manufacture_date=""):
        contract = self.get_contract()
        self.ensure_system_roles_ready(contract)
        lot_name = batch_number or name
        receipt = self.send_transaction(
            contract.functions.taoLoThuoc(lot_name),
            role="manufacturer",
        )
        payload = self.receipt_payload(receipt)
        payload["name"] = name
        payload["description"] = description
        payload["batch_number"] = batch_number
        payload["manufacture_date"] = manufacture_date
        return payload

    def receipt_summary(self, receipt):
        return {
            "tx_hash": receipt.transactionHash.hex(),
            "block_number": receipt.blockNumber,
            "status": receipt.status,
        }

    def add_role_wallet(self, role, wallet_address):
        contract = self.get_contract()
        function_name = _role_function_name(role, ROLE_ADD_FUNCTIONS)
        wallet = Web3.to_checksum_address(wallet_address)
        function_call = getattr(contract.functions, function_name)(wallet)
        receipt = self.send_transaction(function_call, role="admin")
        payload = self.receipt_summary(receipt)
        payload.update({"role": role, "wallet": wallet})
        return payload

    def revoke_role(self, role, role_id, reason=""):
        contract = self.get_contract()
        function_name = _role_function_name(role, ROLE_REVOKE_FUNCTIONS)
        reason = _normalize_reason(
            reason,
            DEFAULT_ROLE_REVOKE_REASON,
            MIN_ROLE_REVOKE_REASON_LENGTH,
            "role revoke reason",
        )
        function_call = getattr(contract.functions, function_name)(int(role_id), reason)
        receipt = self.send_transaction(function_call, role="admin")
        payload = self.receipt_summary(receipt)
        payload.update({"role": role, "role_id": int(role_id), "reason": reason})
        return payload

    def activate_role(self, role, role_id):
        contract = self.get_contract()
        function_name = _role_function_name(role, ROLE_ACTIVATE_FUNCTIONS)
        function_call = getattr(contract.functions, function_name)(int(role_id))
        receipt = self.send_transaction(function_call, role="admin")
        payload = self.receipt_summary(receipt)
        payload.update({"role": role, "role_id": int(role_id)})
        return payload

    def produce_batch(self, contract_lothuoc_id):
        contract = self.get_contract()
        receipt = self.send_transaction(
            contract.functions.Cungcaplothuoc(int(contract_lothuoc_id)),
            role="manufacturer",
        )
        return self.receipt_payload(receipt)

    def inspect_batch(self, contract_lothuoc_id, passed, signature=b""):
        contract = self.get_contract()
        signature_bytes = (
            self.sign_inspection_message(contract_lothuoc_id, passed)
            if not signature
            else _decode_hex_bytes(signature)
        )
        receipt = self.send_transaction(
            contract.functions.kiemDinhLoThuoc(
                int(contract_lothuoc_id),
                bool(passed),
                signature_bytes,
            ),
            role="inspector",
        )
        return self.receipt_payload(receipt)

    def update_logistics(self, contract_lothuoc_id):
        contract = self.get_contract()
        receipt = self.send_transaction(
            contract.functions.vanChuyenLoThuoc(int(contract_lothuoc_id)),
            role="logistics",
        )
        return self.receipt_payload(receipt)

    def receive_at_pharmacy(self, contract_lothuoc_id):
        contract = self.get_contract()
        receipt = self.send_transaction(
            contract.functions.nhaThuocNhanHang(int(contract_lothuoc_id)),
            role="pharmacy",
        )
        return self.receipt_payload(receipt)

    def sell_batch(self, contract_lothuoc_id):
        contract = self.get_contract()
        receipt = self.send_transaction(
            contract.functions.banHang(int(contract_lothuoc_id)),
            role="pharmacy",
        )
        return self.receipt_payload(receipt)

    def recall_batch(self, contract_lothuoc_id, reason, signature=b""):
        contract = self.get_contract()
        role = self._recall_role(contract_lothuoc_id)
        reason = _normalize_reason(
            reason,
            DEFAULT_RECALL_REASON,
            MIN_RECALL_REASON_LENGTH,
            "recall reason",
        )
        signature_bytes = (
            self.sign_recall_message(contract_lothuoc_id, reason, role)
            if not signature
            else _decode_hex_bytes(signature)
        )
        receipt = self.send_transaction(
            contract.functions.thuHoiLoThuoc(
                int(contract_lothuoc_id),
                reason,
                signature_bytes,
            ),
            role=role,
        )
        return self.receipt_payload(receipt)

    def cancel_batch(self, contract_lothuoc_id, reason=""):
        contract = self.get_contract()
        reason = _normalize_reason(
            reason,
            DEFAULT_CANCEL_REASON,
            MIN_CANCEL_REASON_LENGTH,
            "cancel reason",
        )
        receipt = self.send_transaction(
            contract.functions.huyLoThuoc(int(contract_lothuoc_id), reason),
            role="manufacturer",
        )
        return self.receipt_payload(receipt)

    def _recall_role(self, contract_lothuoc_id):
        batch = self.get_batch(contract_lothuoc_id)
        role = RECALL_ROLE_BY_STAGE.get(batch["stage"])
        if not role:
            raise BlockchainTransactionError(
                f"Lot stage {batch['stage_text']} cannot be recalled"
            )
        return role

    def flag_temperature_breach(self, contract_lothuoc_id, reason, signature=b""):
        breach_reason = reason or "Temperature breach"
        return self.recall_batch(contract_lothuoc_id, breach_reason, signature)

    def get_batch(self, contract_lothuoc_id):
        contract = self.get_contract()
        lot = contract.functions.cacLoThuoc(int(contract_lothuoc_id)).call()
        stage = int(lot[6])
        return {
            "lot_id": int(lot[0]),
            "name": lot[1],
            "manufacturer_id": int(lot[2]),
            "inspector_id": int(lot[3]),
            "logistics_id": int(lot[4]),
            "pharmacy_id": int(lot[5]),
            "stage": stage,
            "stage_text": stage_to_text(stage),
        }

    def get_counters(self, contract=None):
        contract = contract or self.get_contract()
        values = contract.functions.counter().call()
        return {
            field: int(values[index])
            for index, field in enumerate(COUNTER_FIELDS)
        }

    def role_readiness(self, contract=None):
        counters = self.get_counters(contract)
        missing_roles = [
            field for field in REQUIRED_SYSTEM_COUNTERS
            if counters.get(field, 0) <= 0
        ]
        return {
            "roles_ready": not missing_roles,
            "missing_roles": missing_roles,
            "counters": counters,
        }

    def ensure_system_roles_ready(self, contract=None):
        readiness = self.role_readiness(contract)
        if readiness["roles_ready"]:
            return readiness

        missing = ", ".join(readiness["missing_roles"])
        raise BlockchainTransactionError(
            f"Blockchain system roles are not ready: missing {missing}"
        )

    def role_for_wallet(self, wallet_address):
        contract = self.get_contract()
        wallet = Web3.to_checksum_address(wallet_address)

        owner = Web3.to_checksum_address(contract.functions.ChuSoHuu().call())
        if wallet.lower() == owner.lower():
            return {
                "role": "admin",
                "wallet_address": wallet,
                "role_id": None,
                "active": True,
                "source": "contract",
            }

        for role, (id_function_name, record_function_name) in ROLE_LOOKUP_FUNCTIONS.items():
            role_id = int(getattr(contract.functions, id_function_name)(wallet).call())
            if role_id <= 0:
                continue
            role_record = getattr(contract.functions, record_function_name)(role_id).call()
            active = bool(role_record[2])
            if active:
                return {
                    "role": role,
                    "wallet_address": wallet,
                    "role_id": role_id,
                    "active": active,
                    "source": "contract",
                }

        return None

    def get_stage_text(self, contract_lothuoc_id):
        return self.get_batch(contract_lothuoc_id)["stage_text"]

    def get_history(self, contract_lothuoc_id, from_block=0, to_block="latest"):
        events = self.get_status_events(from_block, to_block)
        history = []
        for event in events:
            if int(event.get("lot_id")) != int(contract_lothuoc_id):
                continue
            history.append(event)
        return history

    def get_status_events(self, from_block=0, to_block="latest"):
        return self.get_events(
            from_block=from_block,
            to_block=to_block,
            event_names=("CapNhatTrangThai",),
        )

    def get_events(self, from_block=0, to_block="latest", event_names=None):
        contract = self.get_contract()
        selected_names = set(event_names or BLOCKCHAIN_EVENT_NAMES)
        event_abis = {
            _topic_key(event_abi_to_log_topic(item)): item
            for item in self.load_abi()
            if item.get("type") == "event" and item.get("name") in selected_names
        }
        raw_logs = self.web3.eth.get_logs({
            "address": contract.address,
            "fromBlock": int(from_block),
            "toBlock": to_block if to_block == "latest" else int(to_block),
        })
        payloads = []
        for raw_log in raw_logs:
            topics = raw_log.get("topics") or []
            if not topics:
                continue
            topic = _topic_key(topics[0])
            event_abi = event_abis.get(topic)
            if event_abi is None:
                continue
            decoded_event = get_event_data(self.web3.codec, event_abi, raw_log)
            payloads.append(self.event_payload(decoded_event))
        payloads.sort(key=lambda item: (
            item.get("block_number") or 0,
            item.get("log_index") or 0,
        ))
        return payloads

    def event_payload(self, event):
        event_name = event.get("event") or "UnknownEvent"
        if event_name == "CapNhatTrangThai":
            return self.status_event_payload(event)

        args = dict(event.get("args", {}))
        chain_timestamp = args.get("thoiGian")
        return {
            "event_name": event_name,
            "event_args": _json_safe(args),
            "wallet": args.get("wallet"),
            "role_id": args.get("id"),
            "reason": args.get("lyDo"),
            "chain_timestamp": chain_timestamp,
            "timestamp": chain_timestamp,
            "tx_hash": _hex_value(event.get("transactionHash")),
            "block_number": event.get("blockNumber"),
            "block_hash": _hex_value(event.get("blockHash")),
            "log_index": event.get("logIndex"),
            "transaction_index": event.get("transactionIndex"),
        }

    def get_event_logs(self, event_name, from_block=0, to_block="latest"):
        contract = self.get_contract()
        events = getattr(contract.events, event_name)().get_logs(
            from_block=from_block,
            to_block=to_block,
        )
        return [self.event_payload(event) for event in events]

    def status_event_payload(self, event):
        args = event.get("args", {})
        stage = args.get("giaiDoan")
        lot_id = args.get("idLoThuoc")
        return {
            "event_name": event.get("event") or "CapNhatTrangThai",
            "lot_id": int(lot_id) if lot_id is not None else None,
            "blockchain_lot_id": int(lot_id) if lot_id is not None else None,
            "stage": int(stage) if stage is not None else None,
            "stage_text": stage_to_text(stage),
            "updated_by": args.get("nguoiCapNhat"),
            "chain_timestamp": args.get("thoiGian"),
            "timestamp": args.get("thoiGian"),
            "note": args.get("ghiChu"),
            "tx_hash": _hex_value(event.get("transactionHash")),
            "block_number": event.get("blockNumber"),
            "block_hash": _hex_value(event.get("blockHash")),
            "log_index": event.get("logIndex"),
            "transaction_index": event.get("transactionIndex"),
        }

    def status(self):
        configured = bool(
            self.provider_url and self.contract_address and self.abi_path.exists()
        )
        payload = {
            "configured": configured,
            "connected": False,
            "contract_address": self.contract_address,
            "chain_id": self.chain_id,
            "private_key_set": bool(self.private_key),
            "role_private_keys_set": {
                role: bool(key) for role, key in self.role_private_keys.items()
            },
            "abi_path": str(self.abi_path),
        }
        if not configured:
            payload["message"] = self.default_error
            return payload

        try:
            self.connect()
        except BlockchainNotConfigured as exc:
            payload["message"] = str(exc)
            return payload

        payload["connected"] = True
        try:
            payload.update(self.role_readiness())
        except Exception as exc:
            payload["roles_ready"] = False
            payload["role_readiness_error"] = str(exc)
        return payload


def stage_to_text(stage):
    if stage is None:
        return None
    return STAGE_TEXT.get(int(stage), f"Unknown({stage})")


def is_blockchain_enabled():
    return bool(getattr(settings, "BLOCKCHAIN_ENABLED", False))


def _decode_hex_bytes(value):
    if not value:
        return b""
    if isinstance(value, bytes):
        return value
    text = str(value)
    if text.startswith("0x"):
        text = text[2:]
    try:
        return bytes.fromhex(text)
    except ValueError as exc:
        raise BlockchainConfigError(
            "Blockchain not configured: blockchain_signature must be hex bytes"
        ) from exc


def _hex_value(value):
    if value is None:
        return None
    if hasattr(value, "hex"):
        return value.hex()
    return str(value)


def _topic_key(value):
    return str(_hex_value(value) or "").removeprefix("0x").lower()


def _json_safe(value):
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [_json_safe(item) for item in value]
    if isinstance(value, bytes) or hasattr(value, "hex"):
        return _hex_value(value)
    return value


def _normalize_reason(value, default, min_length, label):
    reason = str(value or "").strip() or default
    if len(reason) < min_length:
        raise BlockchainConfigError(
            f"{label} must be at least {min_length} characters"
        )
    return reason


def _role_function_name(role, mapping):
    role_key = str(role or "").strip().lower()
    function_name = mapping.get(role_key)
    if not function_name:
        valid_roles = ", ".join(sorted(mapping))
        raise BlockchainConfigError(f"Invalid role. Use one of: {valid_roles}")
    return function_name


def create_lot_on_chain(medicine, blockchain_service=None):
    service = blockchain_service or BlockchainService()
    return service.create_batch(
        name=medicine.get("name", ""),
        description=medicine.get("description", ""),
        batch_number=medicine.get("batch_number", ""),
        manufacture_date=medicine.get("manufacture_date", ""),
    )


def record_status_on_chain(medicine, record, blockchain_service=None):
    service = blockchain_service or BlockchainService()
    status = record.get("status")
    lot_id = medicine.get("blockchain_lot_id") or record.get("blockchain_lot_id")
    if lot_id is None and str(record.get("batch_number", "")).isdigit():
        lot_id = int(record["batch_number"])
    if lot_id is None:
        raise BlockchainConfigError("Missing blockchain_lot_id for this batch")

    lot_id = int(lot_id)
    if status == "Produced":
        return service.produce_batch(lot_id)
    if status == "Inspected":
        quality_status = str(record.get("quality_status") or "").lower()
        passed = quality_status.strip() not in FAILED_QUALITY_STATUSES
        return service.inspect_batch(lot_id, passed, record.get("blockchain_signature"))
    if status == "InTransit":
        return service.update_logistics(lot_id)
    if status == "Delivered":
        return service.receive_at_pharmacy(lot_id)
    if status == "Sold":
        return service.sell_batch(lot_id)
    if status == "Recalled":
        reason = record.get("note") or DEFAULT_RECALL_REASON
        return service.recall_batch(lot_id, reason, record.get("blockchain_signature"))
    if status == "Cancelled":
        reason = record.get("note") or DEFAULT_CANCEL_REASON
        return service.cancel_batch(lot_id, reason)
    return None
