# TraceMed Frontend Integration Notes

Last verified against backend code on June 24, 2026.

This file is the FE-focused handoff for the current backend implementation in:

- `tracemed_backend/settings.py`
- `medicine/urls.py`
- `medicine/views.py`
- `medicine/auth_views.py`
- `medicine/auth_serializers.py`
- `medicine/serializers.py`
- `medicine/constants.py`
- `medicine/repository.py`
- `medicine/services/*.py`

## 1. Quick Start

- Local API base URL: `http://localhost:8000`
- Main content type: `application/json`
- Auth mode: wallet login + JWT Bearer token
- Main database: MongoDB
- Blockchain writes are optional and controlled by `BLOCKCHAIN_ENABLED`
- FE can call `GET /api/blockchain/status/` to decide whether blockchain-specific UX should be shown

Default frontend origins allowed by backend:

- `http://localhost:3000`
- `http://127.0.0.1:3000`
- `http://localhost:5173`
- `http://127.0.0.1:5173`

Suggested FE env:

```env
VITE_API_BASE_URL=http://localhost:8000
```

Never put backend private keys or other backend-only secrets in the frontend app.

## 2. Common Response Shapes

Typical success response:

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

Typical custom error response:

```json
{
  "status": "error",
  "message": "Human-readable error",
  "errors": {}
}
```

Important:

- Not every success response includes `message`, `count`, `pagination`, or `data`.
- Some auth and permission failures can still come from DRF as:

```json
{
  "detail": "Authentication credentials were not provided."
}
```

## 3. Auth Flow

The backend now uses wallet-based login. The recommended FE flow is:

1. Connect MetaMask and get the active wallet address.
2. Ask backend for a nonce message.
3. Sign the exact returned message string with MetaMask.
4. Send wallet + signature to backend login.
5. Store `access`, `refresh`, and the returned user payload.

### Request nonce message

Use either:

- `GET /api/auth/wallet/nonce/?wallet=<wallet>`
- `POST /api/auth/wallet/nonce/`

Example request body for `POST`:

```json
{
  "wallet": "0x3213D3276C2d48b53766866A65aB4073F0219E4f"
}
```

Example response:

```json
{
  "status": "success",
  "message": "Wallet login message created",
  "data": {
    "wallet": "0x3213D3276C2d48b53766866A65aB4073F0219E4f",
    "role": "manufacturer",
    "role_source": "contract",
    "message": "TraceMed Web3 login\nWallet: 0x3213D3276C2d48b53766866A65aB4073F0219E4f\nNonce: ...\nIssued At: 2026-06-24T10:20:30.000000+00:00",
    "nonce": "...",
    "expires_in": 300
  }
}
```

Notes:

- `wallet` is normalized to checksum format by backend.
- `role_source` is typically `contract` or `env`.
- `expires_in` comes from `WALLET_AUTH_NONCE_TTL_SECONDS`, default `300`.

### Login with signed message

Canonical endpoint:

- `POST /api/auth/login/`

Equivalent alias:

- `POST /api/auth/wallet-login/`

Example request:

```json
{
  "wallet": "0x3213D3276C2d48b53766866A65aB4073F0219E4f",
  "signature": "0x..."
}
```

Example response:

```json
{
  "status": "success",
  "message": "Wallet login successful",
  "data": {
    "access": "<jwt-access-token>",
    "refresh": "<jwt-refresh-token>",
    "wallet": "0x3213D3276C2d48b53766866A65aB4073F0219E4f",
    "role": "manufacturer",
    "role_source": "contract",
    "auth_method": "wallet",
    "user": {
      "id": 3,
      "username": "wallet_0x3213d3276c2d48b53766866a65ab4073f0219e4f",
      "email": "",
      "roles": ["manufacturer"],
      "is_staff": false,
      "is_superuser": false,
      "wallet_address": "0x3213D3276C2d48b53766866A65aB4073F0219E4f",
      "auth_method": "wallet"
    }
  }
}
```

FE signing note:

- Sign the exact `data.message` string from the nonce endpoint.
- Do not trim, reformat, or rebuild the message client-side.
- `ethers.js` `signer.signMessage(message)` or MetaMask `personal_sign` on the raw string should match this backend flow.

### Refresh token

- `POST /api/auth/refresh/`

Request:

```json
{
  "refresh": "<jwt-refresh-token>"
}
```

Response:

```json
{
  "status": "success",
  "message": "Token refreshed",
  "data": {
    "access": "<new-access-token>"
  }
}
```

### Current user

- `GET /api/auth/me/`

Header:

```http
Authorization: Bearer <access-token>
```

For wallet users, `data` includes `wallet_address` and `auth_method: "wallet"`.

### FE auth notes

- Store both `access` and `refresh`.
- Send `Authorization: Bearer <access>` for protected write APIs.
- On `401`, refresh once and retry. If refresh fails, log the user out.
- Use `user.roles` to decide which write actions to show.
- There is no username/password login in the current backend code.

## 4. Roles and Permissions

Valid roles:

- `admin`
- `manufacturer`
- `inspector`
- `logistics`
- `pharmacy`

Access rules:

- Public read: medicines list/detail, search, QR lookup, batch history, record list, blockchain read endpoints
- Medicine create/update/delete: `admin`, `manufacturer`
- Record create: `admin`, `manufacturer`, `inspector`, `logistics`, `pharmacy`
- `GET /api/auth/me/`: authenticated user only
- Blockchain role management: backend user must have `admin`

Extra rule when blockchain is enabled:

- Creating a medicine lot on-chain is effectively restricted to `manufacturer`.
- Record status transitions are role-sensitive:
  - `Produced`: `manufacturer`
  - `Inspected`: `inspector`
  - `InTransit`: `logistics`
  - `Delivered`: `pharmacy`
  - `Sold`: `pharmacy`
  - `Cancelled`: `manufacturer`
  - `Recalled`: depends on the current lot stage owner

If blockchain is disabled, record creation does not enforce the status-specific mapping above.

## 5. Enums FE Should Reuse

### Medicine status

```ts
type MedicineStatus =
  | "Created"
  | "Produced"
  | "Inspected"
  | "InTransit"
  | "Delivered"
  | "Sold"
  | "Recalled"
  | "Cancelled";
```

### Blockchain sync status

```ts
type BlockchainSyncStatus =
  | "disabled"
  | "pending"
  | "synced"
  | "failed"
  | "skipped";
```

## 6. Useful Data Shapes

### Common envelopes

```ts
type ApiSuccess<T> = {
  status: "success";
  message?: string;
  count?: number;
  pagination?: {
    limit: number;
    has_more: boolean;
    next_cursor: string | null;
  };
  data?: T;
};

type ApiError = {
  status: "error";
  message: string;
  errors?: Record<string, unknown>;
};
```

### Auth types

```ts
type AuthUser = {
  id: number;
  username: string;
  email: string;
  roles: string[];
  is_staff: boolean;
  is_superuser: boolean;
  wallet_address?: string;
  auth_method?: "wallet";
};

type WalletNoncePayload = {
  wallet: string;
  role: "admin" | "manufacturer" | "inspector" | "logistics" | "pharmacy";
  role_source: "contract" | "env" | "unknown" | string;
  message: string;
  nonce: string;
  expires_in: number;
};

type WalletLoginPayload = {
  access: string;
  refresh: string;
  wallet: string;
  role: "admin" | "manufacturer" | "inspector" | "logistics" | "pharmacy";
  role_source: "contract" | "env" | "unknown" | string;
  auth_method: "wallet";
  user: AuthUser;
};
```

### Medicine list item

`GET /api/medicines/` and `GET /api/search/` use a lightweight projection.

```ts
type MedicineListItem = {
  _id: string;
  medicine_code?: string;
  name: string;
  generic_name?: string;
  manufacturer: string;
  batch_number: string;
  category?: string;
  expiration_date: string;
  location?: string;
  status: MedicineStatus;
  quality_status?: string;
  blockchain_sync_status?: BlockchainSyncStatus | string;
  created_at?: string;
  updated_at?: string;
};
```

### Medicine detail

```ts
type MedicineDetail = {
  _id?: string;
  medicine_code?: string;
  name: string;
  generic_name?: string;
  dosage_form?: string;
  strength?: string;
  category?: string;
  manufacturer: string;
  batch_number: string;
  manufacture_date?: string;
  expiration_date: string;
  description?: string;
  location?: string;
  storage_condition?: string;
  quality_status?: string;
  status: MedicineStatus;
  temperature?: number | null;
  humidity?: number | null;
  blockchain_hash?: string;
  blockchain_lot_id?: number | null;
  blockchain_sync_status?: BlockchainSyncStatus | string;
  blockchain_error?: string;
  blockchain_job_id?: string;
  timestamp?: string;
  created_at?: string;
  updated_at?: string;
};
```

### Record

```ts
type MedicineRecord = {
  _id?: string;
  medicine_id?: string;
  batch_number: string;
  medicine_name?: string;
  location: string;
  status: MedicineStatus;
  temperature?: number | null;
  humidity?: number | null;
  quality_status?: string;
  timestamp?: string;
  blockchain_hash?: string;
  blockchain_lot_id?: number | null;
  blockchain_sync_status?: BlockchainSyncStatus | string;
  blockchain_error?: string;
  blockchain_job_id?: string;
  note?: string;
  created_at?: string;
  updated_at?: string;
};
```

### Batch QR payload

`GET /api/batches/<batch_number>/qr/` returns a richer payload than medicine list.

```ts
type BatchQrPayload = {
  medicine_code?: string;
  batch_number: string;
  name: string;
  generic_name?: string;
  dosage_form?: string;
  strength?: string;
  category?: string;
  manufacturer: string;
  manufacture_date?: string;
  expiration_date: string;
  storage_condition?: string;
  quality_status?: string;
  status: MedicineStatus;
  location?: string;
  temperature?: number | null;
  humidity?: number | null;
  blockchain_hash?: string;
  blockchain_lot_id?: number | null;
  blockchain_sync_status?: BlockchainSyncStatus | string;
  blockchain_job_id?: string;
  blockchain_tx_url?: string | null;
  contract_url?: string | null;
  blockchain_verification?: {
    sync_status: BlockchainSyncStatus | string;
    has_tx: boolean;
    has_lot_id: boolean;
    tx_url: string | null;
    contract_url: string | null;
  };
};
```

### Batch history item

`GET /api/batches/<batch_number>/history/` returns a mixed array:

- backend records with `source: "backend"`
- persisted blockchain events with `source: "blockchain"`

```ts
type BatchHistoryItem = {
  source: "backend" | "blockchain";
  timestamp?: string | number;
  status?: MedicineStatus;
  stage?: number;
  stage_text?: string;
  location?: string;
  note?: string;
  tx_hash?: string;
  block_number?: number;
  [key: string]: unknown;
};
```

Important:

- Backend record timestamps are serialized datetimes.
- Blockchain events may use Unix timestamp numbers.
- FE should normalize timestamps before displaying or sorting mixed history items.

## 7. Endpoints FE Will Use Most

### Health check

- `GET /`
- Plain text response: `TraceMed medicine app is working`

### Medicines

#### List medicines

- `GET /api/medicines/`
- `GET /api/medicines/?limit=50&cursor=<next_cursor>`

Notes:

- Cursor-based pagination
- Default `limit=50`, max `100`
- Data uses the lightweight list projection

#### Get medicine detail

- `GET /api/medicines/<medicine_id>/`

Notes:

- `medicine_id` is the MongoDB `_id` string
- Invalid id format returns `400`
- Missing item returns `404`

#### Create medicine

- `POST /api/medicines/`
- Protected

Minimal request:

```json
{
  "name": "Ibuprofen 400mg",
  "manufacturer": "TraceMed Pharma",
  "batch_number": "BATCH-DEMO-001",
  "expiration_date": "2028-01-31"
}
```

Important:

- Required fields: `name`, `manufacturer`, `batch_number`, `expiration_date`
- `batch_number` must be unique
- `medicine_code` is optional but unique when present
- Date fields use `YYYY-MM-DD`
- Successful create returns only the new `id`, not the full document
- When blockchain is enabled, the API queues background work and returns:
  - `blockchain_sync_status: "pending"`
  - `blockchain_error: ""`
  - `blockchain_job_id`

Typical enabled response:

```json
{
  "status": "success",
  "message": "Medicine added; blockchain sync queued",
  "data": {
    "id": "<new-medicine-id>",
    "blockchain_sync_status": "pending",
    "blockchain_error": "",
    "blockchain_job_id": "<job-id>"
  }
}
```

#### Update medicine

- `PUT /api/medicines/<medicine_id>/`
- Protected

Notes:

- Backend accepts partial updates even though the method is `PUT`
- Response usually contains only a success message
- `Medicine unchanged` is a valid successful response

#### Delete medicine

- `DELETE /api/medicines/<medicine_id>/`
- Protected

Note:

- This deletes only the medicine document.
- Related history records are not auto-deleted by current code.

### Search

- `GET /api/search/?q=<keyword>`
- `GET /api/search/?q=<keyword>&limit=25`

Notes:

- Exact match is tried first for `batch_number` and `medicine_code`
- Fallback is normalized prefix search across name, generic name, manufacturer, batch number, medicine code, and category
- Search normalization removes accents and lowercases internally, so FE can send the raw user input
- Empty `q` returns `400`

### Records

#### List all records

- `GET /api/records/`
- `GET /api/records/?limit=50&cursor=<next_cursor>`

Notes:

- Cursor-based pagination
- Sorted ascending by `timestamp`, then `_id`

#### List records by medicine id

- `GET /api/records/<medicine_id>/`
- `GET /api/records/<medicine_id>/?limit=50&cursor=<next_cursor>`

Notes:

- `medicine_id` is the medicine Mongo `_id`
- No records returns `200` with `data: []`

#### Create record

- `POST /api/records/`
- Protected

Minimal request:

```json
{
  "batch_number": "BATCH001",
  "location": "Pharmacy Warehouse A",
  "status": "Delivered"
}
```

Notes:

- FE only needs `batch_number`; backend resolves `medicine_id`
- `batch_number` must already exist in medicines
- Successful create returns only the new `id`
- Backend also updates the medicine current state from the record
- When blockchain is enabled, the API queues background work and returns:
  - `blockchain_sync_status: "pending"`
  - `blockchain_error: ""`
  - `blockchain_job_id`

Typical enabled response:

```json
{
  "status": "success",
  "message": "Record added; blockchain sync queued",
  "data": {
    "id": "<new-record-id>",
    "blockchain_sync_status": "pending",
    "blockchain_error": "",
    "blockchain_job_id": "<job-id>"
  }
}
```

Blockchain-specific behavior:

- `Recalled` uses `note` as the reason and needs at least 10 characters
- `Cancelled` uses `note` as the reason and needs at least 5 characters
- If the worker later fails, the record still exists in MongoDB and its sync status becomes `failed`

### QR and batch history

#### QR lookup

- `GET /api/batches/<batch_number>/qr/`
- Public

Use this for public QR pages. The lookup key is `batch_number`, not `medicine_id`.

FE-specific note:

- This endpoint also returns:
  - `blockchain_job_id`
  - `blockchain_tx_url`
  - `contract_url`
  - `blockchain_verification`

#### Batch history

- `GET /api/batches/<batch_number>/history/`
- Public

Notes:

- Returns:
  - `medicine`
  - `history`
  - `backend_history_count`
  - `blockchain_history_count`
- Current implementation returns the full merged history
- `limit` and `cursor` are not applied in this endpoint
- History is already sorted chronologically by backend

### Blockchain diagnostics

- `GET /api/blockchain/status/`
- `GET /api/blockchain/sync-audit/`
- `GET /api/blockchain/lots/<blockchain_lot_id>/`
- `GET /api/blockchain/lots/<blockchain_lot_id>/history/`
- `GET /api/blockchain/events/`

These are useful for admin, demo, and debug screens.

Important:

- `GET /api/blockchain/status/` is public, but the backend hides `private_key_set` and `role_private_keys_set` unless the current user has the `admin` role.

## 8. Input Rules FE Should Respect

### Medicine create and update

- `name`: required on create
- `manufacturer`: required on create
- `batch_number`: required on create, unique
- `expiration_date`: required on create, format `YYYY-MM-DD`
- `manufacture_date`: optional, format `YYYY-MM-DD`
- `status`: optional on create, defaults to `Created`

Do not send these as user-editable fields:

- `blockchain_hash`
- `blockchain_lot_id`
- `blockchain_sync_status`
- `blockchain_error`
- `blockchain_job_id`

### Record create

- `batch_number`: required
- `location`: required
- `status`: required
- `temperature`: optional number or `null`
- `humidity`: optional number or `null`
- `quality_status`: optional string
- `note`: optional string, but required in practice for some blockchain actions

Advanced field:

- `blockchain_signature`: optional write-only field; FE normally does not need to send it unless the backend flow explicitly asks for it

## 9. FE Edge Cases to Handle

- Create responses return `data.id`, while normal documents use `_id`.
- Search and medicine list do not include every medicine field.
- `PUT /api/medicines/<id>/` can return `Medicine unchanged`.
- Duplicate `batch_number` or `medicine_code` returns `409`.
- `GET /api/records/<medicine_id>/` can succeed with `data: []`.
- `GET /api/batches/<batch_number>/history/` mixes backend records and blockchain events with different field shapes.
- A successful write can return `blockchain_sync_status: "pending"` before the worker finishes.
- There is no public API endpoint for querying a blockchain job directly by `blockchain_job_id`.
- When blockchain is enabled, some writes can return `403` even if the user is authenticated, because the role does not match the requested status transition.

## 10. Recommended FE Behavior for Pending Blockchain Writes

When a create API returns `blockchain_sync_status: "pending"`:

1. Treat the main create action as accepted, not failed.
2. Show a "Queued for blockchain sync" state in UI.
3. Navigate to detail or refresh the related detail page.
4. Poll the document you already have access to:
   - medicine detail
   - records list
   - QR lookup
   - batch history
5. Stop polling when the status changes from `pending` to `synced`, `failed`, or `skipped`.

## 11. Recommended FE Screens

- Login page: request nonce, sign message, then call wallet login
- Session bootstrap: `GET /api/auth/me/`
- Medicine list page: `GET /api/medicines/`
- Medicine detail page: `GET /api/medicines/<id>/`
- Medicine create and edit page: `POST` and `PUT /api/medicines/...`
- Search bar or quick lookup: `GET /api/search/?q=...`
- Supply chain history page: `GET /api/records/<medicine_id>/`
- Public QR page: `GET /api/batches/<batch_number>/qr/`
- Public trace page: `GET /api/batches/<batch_number>/history/`
- Admin diagnostics page: blockchain read endpoints

## 12. Demo Wallet Roles for Local FE Testing

`python manage.py seed_auth_roles` creates Django groups only.

Wallet identities are configured from backend environment variables:

| Role | Wallet env |
| --- | --- |
| admin | `ADMIN_WALLET_ADDRESS` |
| manufacturer | `MANUFACTURER_WALLET_ADDRESS` |
| inspector | `INSPECTOR_WALLET_ADDRESS` |
| logistics | `LOGISTICS_WALLET_ADDRESS` |
| pharmacy | `PHARMACY_WALLET_ADDRESS` |

Role resolution behavior is controlled by:

- `WALLET_AUTH_ROLE_SOURCE=contract`
- `WALLET_AUTH_ROLE_SOURCE=env`
- `WALLET_AUTH_ROLE_SOURCE=hybrid`

If private keys are configured server-side, backend can also derive the matching role wallets from `*_PRIVATE_KEY`.

## 13. Suggested FE Integration Checklist

- Save `access`, `refresh`, `user.roles`, and `wallet_address` after login
- Build one shared API client that injects the bearer token
- Add one refresh-token retry path for `401`
- Reuse shared enums for `status` and `blockchain_sync_status`
- Normalize `_id` and `id` handling in client models
- Normalize timestamps before rendering mixed history items
- Treat `pending` as an accepted async state, not as a failed create
- Use `batch_number` as the public QR and trace lookup key
- Use QR endpoint verification URLs for public blockchain proof links
