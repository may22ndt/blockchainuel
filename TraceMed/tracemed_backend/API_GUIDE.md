# TraceMed Backend API Guide

Base URL for local development:

```text
http://localhost:8000
```

Frontend origins allowed by default:

```text
http://localhost:3000
http://127.0.0.1:3000
http://localhost:5173
http://127.0.0.1:5173
```

QR lookup is public and uses `batch_number`.

Write APIs require JWT authentication. QR lookup remains public read-only.

## Response Format

Success:

```json
{
  "status": "success",
  "message": "Optional message",
  "count": 1,
  "pagination": {
    "limit": 50,
    "has_more": false,
    "next_cursor": null
  },
  "data": {}
}
```

Error:

```json
{
  "status": "error",
  "message": "Human-readable error",
  "errors": {}
}
```

## Status Values

Use one of these values for medicine and history records:

```text
Created
Produced
Inspected
InTransit
Delivered
Sold
Recalled
Cancelled
```

## Blockchain Sync Values

MongoDB is the primary data store. Blockchain sync status can be:

```text
disabled
pending
synced
failed
skipped
```

- `disabled`: `BLOCKCHAIN_ENABLED=False`, data is stored only in MongoDB.
- `pending`: MongoDB data was saved and a blockchain job is waiting for worker processing.
- `synced`: MongoDB data was saved and the blockchain transaction succeeded.
- `failed`: MongoDB data was saved, but the queued blockchain transaction failed.
- `skipped`: record status has no matching smart contract action.

## MongoDB Document Contracts

The canonical document contracts are defined in `medicine/constants.py` as
`MEDICINE_DOCUMENT_SCHEMA` and `RECORD_DOCUMENT_SCHEMA`.

Medicine documents live in `medicines`. Required fields are:

```text
name
manufacturer
batch_number
expiration_date
status
```

Record documents live in `medicine_records`. Required fields are:

```text
medicine_id
batch_number
location
status
timestamp
```

`medicine_id` in records is always stored as a string version of the MongoDB
medicine `_id`.

## Public Endpoints

### Health Check

```http
GET /
```

Response:

```text
TraceMed medicine app is working
```

### QR Lookup

```http
GET /api/batches/<batch_number>/qr/
```

Example:

```bash
curl http://localhost:8000/api/batches/BATCH001/qr/
```

Response from the current local MongoDB seed:

```json
{
  "status": "success",
  "data": {
    "medicine_code": "MED001",
    "batch_number": "BATCH001",
    "name": "Paracetamol 500mg",
    "generic_name": "Paracetamol",
    "dosage_form": "Tablet",
    "strength": "500mg",
    "category": "Pain reliever",
    "manufacturer": "DHG Pharma",
    "manufacture_date": "2026-01-15",
    "expiration_date": "2028-01-15",
    "storage_condition": "Store below 30C",
    "quality_status": "Passed",
    "status": "Delivered",
    "location": "Pharmacy Warehouse A",
    "temperature": 24.0,
    "humidity": 56,
    "blockchain_hash": "",
    "blockchain_lot_id": null,
    "blockchain_sync_status": "disabled"
  }
}
```

## Auth APIs

### Login With MetaMask Wallet

Use this flow when the frontend connects MetaMask or another EVM wallet. The
wallet address is the user account. Backend still returns JWT tokens for API
authorization, but the identity proof is the wallet signature.

Step 1: request a login message.

```http
POST /api/auth/wallet/nonce/
Content-Type: application/json
```

Body:

```json
{
  "wallet": "0x3213D3276C2d48b53766866A65aB4073F0219E4f"
}
```

Response:

```json
{
  "status": "success",
  "message": "Wallet login message created",
  "data": {
    "wallet": "0x3213D3276C2d48b53766866A65aB4073F0219E4f",
    "role": "manufacturer",
    "message": "TraceMed Web3 login\nWallet: 0x...\nNonce: ...\nIssued At: ...",
    "nonce": "...",
    "expires_in": 300
  }
}
```

Step 2: frontend asks the wallet to sign `data.message`, then sends the
signature back to the main login endpoint.

```http
POST /api/auth/login/
Content-Type: application/json
```

Body:

```json
{
  "wallet": "0x3213D3276C2d48b53766866A65aB4073F0219E4f",
  "signature": "0x..."
}
```

Response:

```json
{
  "status": "success",
  "message": "Wallet login successful",
  "data": {
    "access": "<jwt-access-token>",
    "refresh": "<jwt-refresh-token>",
    "wallet": "0x3213D3276C2d48b53766866A65aB4073F0219E4f",
    "role": "manufacturer",
    "auth_method": "wallet",
    "user": {
      "username": "wallet_0x3213d3276c2d48b53766866a65ab4073f0219e4f",
      "roles": ["manufacturer"],
      "wallet_address": "0x3213D3276C2d48b53766866A65aB4073F0219E4f",
      "auth_method": "wallet"
    }
  }
}
```

Only configured role wallets can login this way. Unknown wallets return
`400 Bad Request`. `/api/auth/wallet-login/` remains available as an alias, but
frontend should use `/api/auth/login/`.

### Refresh Access Token

```http
POST /api/auth/refresh/
Content-Type: application/json
```

Body:

```json
{
  "refresh": "<jwt-refresh-token>"
}
```

### Current User

```http
GET /api/auth/me/
Authorization: Bearer <jwt-access-token>
```

## Medicine APIs

### List Medicines

```http
GET /api/medicines/
GET /api/medicines/?limit=50&cursor=<next_cursor>
```

List responses use a lightweight projection for large datasets. Use medicine
detail or QR lookup when the frontend needs the full document.

Example:

```http
GET /api/medicines/?limit=2
```

```json
{
  "status": "success",
  "count": 2,
  "pagination": {
    "limit": 2,
    "has_more": true,
    "next_cursor": "eyJfaWQiOiI2YTI3ZDg0YmRiOWQ1MDJiNTZiZTNiNGYifQ"
  },
  "data": [
    {
      "_id": "6a27d84bdb9d502b56be3b4e",
      "medicine_code": "MED001",
      "name": "Paracetamol 500mg",
      "generic_name": "Paracetamol",
      "category": "Pain reliever",
      "manufacturer": "DHG Pharma",
      "batch_number": "BATCH001",
      "expiration_date": "2028-01-15",
      "location": "Pharmacy Warehouse A",
      "quality_status": "Passed",
      "status": "Delivered",
      "temperature": null,
      "humidity": null,
      "blockchain_lot_id": null,
      "blockchain_sync_status": "disabled"
    }
  ]
}
```

### Create Medicine

```http
POST /api/medicines/
Content-Type: application/json
Authorization: Bearer <jwt-access-token>
```

Body:

```json
{
  "medicine_code": "DEMO20260618001",
  "name": "Demo Ibuprofen 400mg",
  "manufacturer": "TraceMed Demo",
  "batch_number": "DEMO-20260618-001",
  "expiration_date": "2028-01-31",
  "description": "Demo anti-inflammatory medicine.",
  "location": "Factory C",
  "status": "Created",
  "temperature": 24.0,
  "humidity": 60.0
}
```

Response:

```json
{
  "status": "success",
  "message": "Medicine added successfully",
  "data": {
    "id": "<new-medicine-object-id>"
  }
}
```

If `batch_number` or `medicine_code` already exists, backend returns `409 Conflict`.

### Medicine Detail

```http
GET /api/medicines/<medicine_id>/
PUT /api/medicines/<medicine_id>/
DELETE /api/medicines/<medicine_id>/
```

`PUT` returns success even when the submitted data matches the current document.

### Search Medicines

```http
GET /api/search/?q=<keyword>
GET /api/search/?q=<keyword>&limit=25
```

Searches by `name`, `batch_number`, and `medicine_code`. The backend first
checks exact `batch_number` / `medicine_code` matches, then falls back to an
escaped prefix search over normalized `*_search` fields with a bounded result
set.

Example:

```http
GET /api/search/?q=MED001
```

```json
{
  "status": "success",
  "count": 1,
  "data": [
    {
      "_id": "6a27d84bdb9d502b56be3b4e",
      "medicine_code": "MED001",
      "name": "Paracetamol 500mg",
      "manufacturer": "DHG Pharma",
      "batch_number": "BATCH001",
      "status": "Delivered"
    }
  ]
}
```

## Supply Chain History APIs

### List Records

```http
GET /api/records/
GET /api/records/?limit=50&cursor=<next_cursor>
```

### Create Record

```http
POST /api/records/
Content-Type: application/json
Authorization: Bearer <jwt-access-token>
```

Body:

```json
{
  "batch_number": "BATCH001",
  "location": "Pharmacy Warehouse A",
  "status": "Delivered",
  "temperature": 24.0,
  "humidity": 56.0,
  "note": "Received by pharmacy warehouse."
}
```

Backend requires `batch_number` to exist in medicines before creating a history record. If `medicine_id` is omitted, backend resolves it from `batch_number`.

When blockchain sync is enabled, `Recalled` maps to `thuHoiLoThuoc` and
requires a reason of at least 10 characters. `Cancelled` maps to `huyLoThuoc`
and can only cancel a newly created lot before production; its reason must be
at least 5 characters. If an `Inspected` record fails quality inspection, the
contract moves the lot to `Recalled`; backend stores that chain stage after the
queued blockchain job succeeds.

When blockchain sync is enabled, write role checks follow the smart contract:
`Produced` and `Cancelled` require `manufacturer`, `Inspected` requires
`inspector`, `InTransit` requires `logistics`, and `Delivered`/`Sold` require
`pharmacy`. `Recalled` requires the role that currently owns the lot stage. If
blockchain is enabled, the request returns `pending`; the worker later marks
sync as `synced`, `failed`, or `skipped`. The medicine's current status is not
advanced until the worker confirms the chain transaction.

### Records By Medicine ID

```http
GET /api/records/<medicine_id>/
GET /api/records/<medicine_id>/?limit=50&cursor=<next_cursor>
```

### Batch History

```http
GET /api/batches/<batch_number>/history/
GET /api/batches/<batch_number>/history/?limit=50&cursor=<next_cursor>
```

History records are returned in chronological order by `timestamp`.

Example:

```http
GET /api/batches/BATCH001/history/?limit=3
```

Response:

```json
{
  "status": "success",
  "count": 3,
  "pagination": {
    "limit": 3,
    "has_more": true,
    "next_cursor": "eyJ0aW1lc3RhbXAiOiIyMDI2LTA2LTEzVDA3OjI3OjAwLjI2NDAwMCIsIl9pZCI6IjZhMmQwNjQ0NmU2NmMxZGE3MWNjZjZjOCJ9"
  },
  "data": {
    "medicine": {
      "_id": "6a27d84bdb9d502b56be3b4e",
      "medicine_code": "MED001",
      "name": "Paracetamol 500mg",
      "manufacturer": "DHG Pharma",
      "batch_number": "BATCH001",
      "expiration_date": "2028-01-15",
      "status": "Delivered",
      "location": "Pharmacy Warehouse A"
    },
    "history": [
      {
        "_id": "6a2d06446e66c1da71ccf6c6",
        "medicine_id": "6a27d84bdb9d502b56be3b4e",
        "batch_number": "BATCH001",
        "medicine_name": "Paracetamol 500mg",
        "location": "Factory A",
        "status": "Created",
        "temperature": 25.5,
        "humidity": 60
      },
      {
        "_id": "6a2d06446e66c1da71ccf6c7",
        "medicine_id": "6a27d84bdb9d502b56be3b4e",
        "batch_number": "BATCH001",
        "medicine_name": "Paracetamol 500mg",
        "location": "Factory A",
        "status": "Produced",
        "temperature": 25.2,
        "humidity": 59
      },
      {
        "_id": "6a2d06446e66c1da71ccf6c8",
        "medicine_id": "6a27d84bdb9d502b56be3b4e",
        "batch_number": "BATCH001",
        "medicine_name": "Paracetamol 500mg",
        "location": "Quality Lab 1",
        "status": "Inspected",
        "temperature": 24.8,
        "humidity": 58
      }
    ]
  }
}
```

## Blockchain Read APIs

These endpoints are read-only and useful for diagnostics/demo. They do not send transactions.

### Blockchain Status

```http
GET /api/blockchain/status/
```

Response from the current local configuration:

```json
{
  "status": "success",
  "data": {
    "configured": true,
    "connected": true,
    "contract_address": "0xf9592BDC391C778F2BE7Eb3F736784e505E0B534",
    "chain_id": 11155111,
    "private_key_set": false,
    "role_private_keys_set": {
      "admin": true,
      "manufacturer": true,
      "inspector": true,
      "logistics": true,
      "pharmacy": true
    },
    "abi_path": "<absolute-path-to-MedicineTraceabilityABI.json>",
    "blockchain_enabled": false
  }
}
```

### Blockchain Sync Audit

```http
GET /api/blockchain/sync-audit/
GET /api/blockchain/sync-audit/?check_chain=false&only_problems=true
```

The audit groups medicines by `blockchain_sync_status` and, when
`check_chain=true`, compares MongoDB `status` with the smart-contract lot stage
for synced medicines.

Response from the current local MongoDB demo state:

```json
{
  "status": "success",
  "count": 0,
  "data": {
    "summary": {
      "total": 20,
      "disabled": 20,
      "pending": 0,
      "synced": 0,
      "failed": 0,
      "skipped": 0,
      "unknown": 0,
      "ok": 0,
      "sync_failed": 0,
      "missing_lot_id": 0,
      "chain_read_failed": 0,
      "status_mismatch": 0
    },
    "items": []
  }
}
```

### Blockchain Lot

```http
GET /api/blockchain/lots/<blockchain_lot_id>/
```

### Blockchain Lot Event History

```http
GET /api/blockchain/lots/<blockchain_lot_id>/history/
GET /api/blockchain/lots/<blockchain_lot_id>/history/?from_block=0&to_block=latest
```

### Blockchain Role Management

These endpoints require an authenticated backend `admin` role. The configured
`ADMIN_PRIVATE_KEY` must belong to the smart-contract owner.

```http
POST /api/blockchain/roles/add/
```

```json
{
  "role": "manufacturer",
  "wallet": "0x0000000000000000000000000000000000000001"
}
```

```http
POST /api/blockchain/roles/revoke/
```

```json
{
  "role": "inspector",
  "id": 2,
  "reason": "Role revoked by admin"
}
```

```http
POST /api/blockchain/roles/activate/
```

```json
{
  "role": "logistics",
  "id": 3
}
```

## Demo Data

Create auth role groups for wallet authorization:

```bash
python manage.py seed_auth_roles
```

Accounts are EVM wallets. Configure role wallets with these environment
variables:

```text
ADMIN_WALLET_ADDRESS
MANUFACTURER_WALLET_ADDRESS
INSPECTOR_WALLET_ADDRESS
LOGISTICS_WALLET_ADDRESS
PHARMACY_WALLET_ADDRESS
```

If role private keys are configured for blockchain transactions, backend can
derive the same wallet addresses from `*_PRIVATE_KEY`.

Start MongoDB local before seeding medicine data, then run:

```bash
python manage.py ensure_mongo_indexes
python manage.py seed_medicines
python manage.py backfill_medicine_search_fields
```

Run `backfill_medicine_search_fields` after adding existing medicine data or
after introducing normalized search fields to an existing MongoDB database.

The seed command skips existing `batch_number` values, creates the 20-medicine
dataset from the team, creates sample history records for
`BATCH001`, `BATCH002`, and `BATCH003` when missing, and updates the current medicine
state from the latest sample record.

`seed_demo_data` remains available as a deprecated alias for `seed_medicines`.

Audit MongoDB/off-chain state against blockchain lot status:

```bash
python manage.py audit_blockchain_sync
python manage.py audit_blockchain_sync --no-chain --only-problems
```

Sync all supported smart-contract events into MongoDB:

```bash
python manage.py sync_blockchain_events --max-chunks 100
python manage.py sync_blockchain_events --dry-run --max-chunks 10
python manage.py listen_blockchain_events --poll-interval 15 --max-chunks 100
python manage.py reconcile_blockchain_events --limit 1000
```

Process queued blockchain write jobs:

```bash
python manage.py process_blockchain_jobs --once --limit 20
python manage.py process_blockchain_jobs --poll-interval 10 --limit 20
```

When `BLOCKCHAIN_ENABLED=True`, write APIs return quickly with
`blockchain_sync_status: "pending"`. The worker sends the real transaction and
updates MongoDB after the transaction receipt succeeds.

The sync starts at `BLOCKCHAIN_DEPLOYMENT_BLOCK`, scans in ranges controlled by
`BLOCKCHAIN_EVENT_CHUNK_SIZE`, and saves its checkpoint in
`blockchain_sync_state`. Events are stored in `blockchain_hashes` with
`event_uid = tx_hash:log_index`, so reruns are idempotent. The listener command
keeps polling for new confirmed blocks until stopped with `Ctrl+C`.
`reconcile_blockchain_events` reads already persisted `CapNhatTrangThai` events
and updates the current medicine state. It does not change the stored emit
history.

Supported events:

```text
CapNhatTrangThai
NhaSanXuatAdded
DonViKiemDinhAdded
DonViVanChuyenAdded
NhaThuocAdded
RoleRevoked
RoleActivated
```

Read persisted events:

```http
GET /api/blockchain/events/
GET /api/blockchain/events/?event_name=RoleRevoked
GET /api/blockchain/events/?lot_id=1
GET /api/blockchain/lots/1/history/
```

`GET /api/batches/<batch_number>/history/` merges backend records and persisted
blockchain events. Each history item includes `source: backend` or
`source: blockchain`.

## Frontend Notes

- Use `batch_number` for QR routes, for example `/qr/BATCH001`.
- The frontend should call `GET /api/batches/BATCH001/qr/` for public QR display.
- Send `Authorization: Bearer <access_token>` for write APIs.
- `manufacturer` and `admin` can create/update/delete medicines.
- All configured roles can create medicine history records.
- Do not call MongoDB directly from frontend.
