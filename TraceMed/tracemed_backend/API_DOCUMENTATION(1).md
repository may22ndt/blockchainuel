# TÀI LIỆU API TRACEMED BACKEND

> Phiên bản tài liệu: 24/06/2026
> Nguồn đối chiếu: `medicine/urls.py`, `views.py`, `auth_views.py`, serializers, permissions, repositories, blockchain services, management commands, `.env.example`, Postman Collection và các script worker hiện tại.

## 1. Thông tin chung

| Nội dung | Giá trị |
|---|---|
| Base URL local | `http://localhost:8000` |
| Kiểu dữ liệu chính | `application/json` |
| Cơ chế xác thực | JWT Bearer Token |
| Cách đăng nhập hiện tại | Ký message bằng ví EVM/MetaMask |
| Cơ sở dữ liệu chính | MongoDB |
| Blockchain | Ethereum Sepolia, bật/tắt bằng `BLOCKCHAIN_ENABLED` |
| Smart contract mặc định | `CONTRACT_ADDRESS` trong `.env` |
| Etherscan mặc định | `https://sepolia.etherscan.io` |

Origin Front-end được cho phép mặc định:

- `http://localhost:3000`
- `http://127.0.0.1:3000`
- `http://localhost:5173`
- `http://127.0.0.1:5173`

Header dùng cho request có JSON body:

```http
Content-Type: application/json
```

Header dùng cho API cần đăng nhập:

```http
Authorization: Bearer <access_token>
```

### Cấu trúc response chung

Response thành công:

```json
{
  "status": "success",
  "message": "Thông báo nếu có",
  "count": 1,
  "pagination": {
    "limit": 50,
    "has_more": false,
    "next_cursor": null
  },
  "data": {}
}
```

Không phải API nào cũng có đủ `message`, `count`, `pagination` và `data`.

Response lỗi nghiệp vụ/validation:

```json
{
  "status": "error",
  "message": "Mô tả lỗi",
  "errors": {}
}
```

Một số lỗi xác thực/phân quyền do Django REST Framework trả về có dạng:

```json
{
  "detail": "Authentication credentials were not provided."
}
```

### Mã HTTP thường gặp

| Mã | Ý nghĩa |
|---:|---|
| `200 OK` | Lấy/cập nhật/xóa dữ liệu thành công |
| `201 Created` | Tạo dữ liệu thành công |
| `400 Bad Request` | Dữ liệu đầu vào không hợp lệ hoặc thiếu tham số |
| `401 Unauthorized` | Token thiếu, sai hoặc hết hạn |
| `403 Forbidden` | Đăng nhập rồi nhưng không đúng vai trò |
| `404 Not Found` | Không tìm thấy thuốc, batch hoặc lot |
| `409 Conflict` | Trùng `batch_number` hoặc `medicine_code` |
| `502 Bad Gateway` | Không đọc/ghi được blockchain |
| `503 Service Unavailable` | Không audit được blockchain sync |

## 2. Vai trò, trạng thái và phân quyền

Vai trò hợp lệ hiện tại:

```text
admin
manufacturer
inspector
logistics
pharmacy
```

> `regulator` không còn nằm trong `USER_ROLES` hiện tại.

| Nhóm chức năng | Quyền truy cập |
|---|---|
| Đọc thuốc, record, QR, lịch sử, search | Công khai |
| Tạo/sửa/xóa thuốc | JWT role `admin` hoặc `manufacturer` |
| Tạo record hành trình | JWT một trong 5 role hợp lệ |
| Xem user hiện tại | JWT |
| Quản lý role trên blockchain | JWT role `admin` |
| API đọc/chẩn đoán blockchain | Công khai; nếu gửi JWT admin thì thấy thêm flag private key |

Khi `BLOCKCHAIN_ENABLED=True`, ghi trạng thái record còn bị ràng buộc theo vai trò:

| Trạng thái record | Role được phép |
|---|---|
| `Produced` | `manufacturer` |
| `Inspected` | `inspector` |
| `InTransit` | `logistics` |
| `Delivered` | `pharmacy` |
| `Sold` | `pharmacy` |
| `Cancelled` | `manufacturer` |
| `Recalled` | Role tương ứng với giai đoạn hiện tại của lot |

Trạng thái medicine/record hợp lệ:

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

Trạng thái đồng bộ blockchain:

| Giá trị | Ý nghĩa |
|---|---|
| `disabled` | `BLOCKCHAIN_ENABLED=False`; dữ liệu chỉ lưu MongoDB |
| `pending` | MongoDB đã lưu, job blockchain đang chờ worker xử lý |
| `synced` | Transaction blockchain thành công và MongoDB đã được cập nhật |
| `failed` | MongoDB đã lưu nhưng job/transaction blockchain thất bại |
| `skipped` | Status không có action tương ứng trên smart contract |

Điểm rất quan trọng ở BE hiện tại: khi blockchain bật, API ghi dữ liệu không gửi transaction trực tiếp trong HTTP request nữa. API chỉ enqueue job vào `blockchain_jobs` rồi trả về nhanh với `blockchain_sync_status: "pending"` và `blockchain_job_id`. Worker chạy nền mới gửi transaction thật lên Sepolia.

## 3. Danh sách nhanh API

| # | Method | Endpoint | Xác thực | Chức năng |
|---:|---|---|---|---|
| 1 | `GET` | `/` | Không | Health check |
| 2 | `GET` | `/api/auth/wallet/nonce/` | Không | Tạo message login bằng query `wallet` |
| 3 | `POST` | `/api/auth/wallet/nonce/` | Không | Tạo message login bằng JSON body |
| 4 | `POST` | `/api/auth/login/` | Không | Login bằng ví/signature |
| 5 | `POST` | `/api/auth/wallet-login/` | Không | Alias của wallet login |
| 6 | `POST` | `/api/auth/refresh/` | Không | Refresh access token |
| 7 | `GET` | `/api/auth/me/` | JWT | Lấy user hiện tại |
| 8 | `GET` | `/api/medicines/` | Không | Danh sách thuốc |
| 9 | `POST` | `/api/medicines/` | JWT role | Tạo thuốc/lô thuốc |
| 10 | `GET` | `/api/medicines/{medicine_id}/` | Không | Chi tiết thuốc |
| 11 | `PUT` | `/api/medicines/{medicine_id}/` | JWT role | Cập nhật thuốc |
| 12 | `DELETE` | `/api/medicines/{medicine_id}/` | JWT role | Xóa thuốc |
| 13 | `GET` | `/api/records/` | Không | Danh sách record |
| 14 | `POST` | `/api/records/` | JWT role | Tạo record hành trình |
| 15 | `GET` | `/api/records/{medicine_id}/` | Không | Record theo thuốc |
| 16 | `GET` | `/api/search/` | Không | Tìm thuốc |
| 17 | `GET` | `/api/batches/{batch_number}/history/` | Không | Lịch sử batch |
| 18 | `GET` | `/api/batches/{batch_number}/qr/` | Không | Dữ liệu QR public |
| 19 | `GET` | `/api/blockchain/status/` | Không/JWT admin tùy nhu cầu | Trạng thái blockchain |
| 20 | `GET` | `/api/blockchain/sync-audit/` | Không | Audit MongoDB với blockchain |
| 21 | `GET` | `/api/blockchain/lots/{blockchain_lot_id}/` | Không | Chi tiết lot on-chain |
| 22 | `GET` | `/api/blockchain/lots/{blockchain_lot_id}/history/` | Không | Event đã sync theo lot |
| 23 | `GET` | `/api/blockchain/events/` | Không | Event blockchain đã sync |
| 24 | `POST` | `/api/blockchain/roles/add/` | JWT admin | Thêm ví vào role on-chain |
| 25 | `POST` | `/api/blockchain/roles/revoke/` | JWT admin | Thu hồi role on-chain |
| 26 | `POST` | `/api/blockchain/roles/activate/` | JWT admin | Kích hoạt lại role on-chain |

## 4. Health Check

```http
GET /
```

Response `200 OK` là text thuần:

```text
TraceMed medicine app is working
```

## 5. Authentication API

Backend hiện dùng wallet-based login. Không còn flow username/password trong `login_view`.

### 5.1 Tạo message/nonce để ký ví

```http
GET /api/auth/wallet/nonce/?wallet=0x3213D3276C2d48b53766866A65aB4073F0219E4f
```

Hoặc:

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

Response `200 OK`:

```json
{
  "status": "success",
  "message": "Wallet login message created",
  "data": {
    "wallet": "0x3213D3276C2d48b53766866A65aB4073F0219E4f",
    "role": "manufacturer",
    "role_source": "contract",
    "message": "TraceMed Web3 login\nWallet: 0x...\nNonce: ...\nIssued At: ...",
    "nonce": "nonce-ngau-nhien",
    "expires_in": 300
  }
}
```

Frontend phải đưa `data.message` cho MetaMask/EVM wallet ký. Nonce được cache theo wallet và hết hạn theo `WALLET_AUTH_NONCE_TTL_SECONDS`, mặc định `300` giây.

Lỗi thường gặp:

- `400 Invalid wallet address`
- `400 Wallet is not configured for a TraceMed role`
- `400 Cannot verify wallet role on smart contract`

### 5.2 Login bằng chữ ký ví

Endpoint chính:

```http
POST /api/auth/login/
Content-Type: application/json
```

Alias tương đương:

```http
POST /api/auth/wallet-login/
Content-Type: application/json
```

Body:

```json
{
  "wallet": "0x3213D3276C2d48b53766866A65aB4073F0219E4f",
  "signature": "0x..."
}
```

Response `200 OK`:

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
      "id": 1,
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

Sau khi login thành công, nonce bị xóa khỏi cache và không thể dùng lại.

Lỗi thường gặp:

- `400 Wallet login nonce is missing or expired`
- `400 Invalid wallet signature`
- `400 Signature does not match wallet`
- `400 Wallet is not configured for a TraceMed role`

### 5.3 Refresh token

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

Response `200 OK`:

```json
{
  "status": "success",
  "message": "Token refreshed",
  "data": {
    "access": "<new-access-token>"
  }
}
```

Refresh token sai/hết hạn trả `401 Token refresh failed`.

### 5.4 Lấy user hiện tại

```http
GET /api/auth/me/
Authorization: Bearer <access_token>
```

Response `200 OK`:

```json
{
  "status": "success",
  "data": {
    "id": 1,
    "username": "wallet_0x3213d3276c2d48b53766866a65ab4073f0219e4f",
    "email": "",
    "roles": ["manufacturer"],
    "is_staff": false,
    "is_superuser": false,
    "wallet_address": "0x3213D3276C2d48b53766866A65aB4073F0219E4f",
    "auth_method": "wallet"
  }
}
```

## 6. Medicine API

### 6.1 Danh sách thuốc

```http
GET /api/medicines/
GET /api/medicines/?limit=20&cursor=<next_cursor>
```

Query params:

| Tham số | Bắt buộc | Mặc định | Ghi chú |
|---|:---:|---:|---|
| `limit` | Không | `50` | Tối đa `100`; giá trị sai/nhỏ hơn 1 quay về mặc định |
| `cursor` | Không | — | Lấy từ `pagination.next_cursor` |

Response `200 OK`:

```json
{
  "status": "success",
  "count": 1,
  "pagination": {
    "limit": 20,
    "has_more": false,
    "next_cursor": null
  },
  "data": [
    {
      "_id": "6a27d84bdb9d502b56be3b4e",
      "medicine_code": "MED001",
      "name": "Paracetamol 500mg",
      "generic_name": "Paracetamol",
      "manufacturer": "DHG Pharma",
      "batch_number": "BATCH001",
      "category": "Pain reliever",
      "expiration_date": "2028-01-15",
      "location": "Pharmacy Warehouse A",
      "status": "Delivered",
      "quality_status": "Passed",
      "blockchain_sync_status": "disabled"
    }
  ]
}
```

### 6.2 Tạo thuốc/lô thuốc

Yêu cầu JWT role `admin` hoặc `manufacturer`. Nếu `BLOCKCHAIN_ENABLED=True`, service yêu cầu user có role `manufacturer` để tạo lot on-chain.

```http
POST /api/medicines/
Authorization: Bearer <access_token>
Content-Type: application/json
```

Body tối thiểu:

```json
{
  "name": "Ibuprofen 400mg",
  "manufacturer": "TraceMed Pharma",
  "batch_number": "BATCH-DEMO-001",
  "expiration_date": "2028-12-31"
}
```

Body đầy đủ mẫu:

```json
{
  "medicine_code": "MED-DEMO-001",
  "name": "Ibuprofen 400mg",
  "generic_name": "Ibuprofen",
  "dosage_form": "Tablet",
  "strength": "400mg",
  "category": "Anti-inflammatory",
  "manufacturer": "TraceMed Pharma",
  "batch_number": "BATCH-DEMO-001",
  "manufacture_date": "2026-06-24",
  "expiration_date": "2028-12-31",
  "description": "Demo medicine batch",
  "location": "Factory A",
  "storage_condition": "Store below 30C",
  "quality_status": "Pending",
  "temperature": 25.0,
  "humidity": 60.0
}
```

Các field blockchain sau là read-only, client không cần gửi và nếu gửi cũng không nên phụ thuộc vào chúng:

- `blockchain_hash`
- `blockchain_lot_id`
- `blockchain_sync_status`
- `blockchain_error`
- `blockchain_job_id`

Response khi blockchain tắt:

```json
{
  "status": "success",
  "message": "Medicine added successfully",
  "data": {
    "id": "<new-medicine-object-id>"
  }
}
```

Response khi blockchain bật:

```json
{
  "status": "success",
  "message": "Medicine added; blockchain sync queued",
  "data": {
    "id": "<new-medicine-object-id>",
    "blockchain_sync_status": "pending",
    "blockchain_error": "",
    "blockchain_job_id": "<blockchain-job-object-id>"
  }
}
```

Lỗi thường gặp:

- `400 Invalid medicine data`
- `403 Only a manufacturer can create a blockchain lot`
- `409 Medicine batch_number already exists`
- `409 Medicine medicine_code already exists`

### 6.3 Chi tiết thuốc

```http
GET /api/medicines/{medicine_id}/
```

Ví dụ:

```http
GET /api/medicines/6a27d84bdb9d502b56be3b4e/
```

Lỗi:

- `400 Invalid medicine id`
- `404 Medicine not found`

### 6.4 Cập nhật thuốc

```http
PUT /api/medicines/{medicine_id}/
Authorization: Bearer <access_token>
Content-Type: application/json
```

Body là partial update, ví dụ:

```json
{
  "location": "Warehouse B",
  "temperature": 24.5,
  "humidity": 58.0,
  "quality_status": "Passed"
}
```

Response:

```json
{
  "status": "success",
  "message": "Medicine updated successfully"
}
```

Nếu dữ liệu không làm thay đổi document:

```json
{
  "status": "success",
  "message": "Medicine unchanged"
}
```

### 6.5 Xóa thuốc

```http
DELETE /api/medicines/{medicine_id}/
Authorization: Bearer <access_token>
```

Response:

```json
{
  "status": "success",
  "message": "Medicine deleted successfully"
}
```

## 7. Search, QR và lịch sử batch

### 7.1 Tìm kiếm thuốc

```http
GET /api/search/?q=MED001&limit=25
```

| Tham số | Bắt buộc | Mặc định | Ghi chú |
|---|:---:|---:|---|
| `q` | Có | — | Từ khóa tìm kiếm |
| `limit` | Không | `50` | Tối đa `100` |

Search ưu tiên match chính xác `batch_number`/`medicine_code`, sau đó tìm prefix trên các field search đã normalize.

Thiếu `q` trả:

```json
{
  "status": "error",
  "message": "Missing search query"
}
```

### 7.2 Tra cứu QR theo batch

```http
GET /api/batches/{batch_number}/qr/
```

Response `200 OK`:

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
    "humidity": 56.0,
    "blockchain_hash": "0x...",
    "blockchain_lot_id": 1,
    "blockchain_sync_status": "synced",
    "blockchain_job_id": "<blockchain-job-object-id>",
    "blockchain_tx_url": "https://sepolia.etherscan.io/tx/0x...",
    "contract_url": "https://sepolia.etherscan.io/address/0xf9592BDC391C778F2BE7Eb3F736784e505E0B534",
    "blockchain_verification": {
      "sync_status": "synced",
      "has_tx": true,
      "has_lot_id": true,
      "tx_url": "https://sepolia.etherscan.io/tx/0x...",
      "contract_url": "https://sepolia.etherscan.io/address/0xf9592BDC391C778F2BE7Eb3F736784e505E0B534"
    }
  }
}
```

Không tìm thấy batch trả `404 Batch not found`.

### 7.3 Lịch sử batch

```http
GET /api/batches/{batch_number}/history/
```

API gộp 2 nguồn đã lưu trong MongoDB:

- Record backend từ `medicine_records`, có `source: "backend"`.
- Event blockchain đã sync từ `blockchain_hashes`, có `source: "blockchain"`.

Endpoint này không phân trang; `limit` và `cursor` không được xử lý tại đây.

Response `200 OK`:

```json
{
  "status": "success",
  "count": 3,
  "data": {
    "medicine": {
      "_id": "6a27d84bdb9d502b56be3b4e",
      "name": "Paracetamol 500mg",
      "batch_number": "BATCH001",
      "status": "Produced"
    },
    "history": [
      {
        "_id": "<record-id>",
        "medicine_id": "6a27d84bdb9d502b56be3b4e",
        "batch_number": "BATCH001",
        "location": "Factory A",
        "status": "Created",
        "timestamp": "2026-06-24T08:00:00.000000",
        "source": "backend"
      },
      {
        "event_name": "CapNhatTrangThai",
        "event_uid": "0xabc:2",
        "lot_id": 1,
        "blockchain_lot_id": 1,
        "batch_number": "BATCH001",
        "stage": 2,
        "stage_text": "Produced",
        "tx_hash": "0xabc",
        "block_number": 10974810,
        "log_index": 2,
        "timestamp": 1781312400,
        "source": "blockchain"
      }
    ],
    "backend_history_count": 2,
    "blockchain_history_count": 1
  }
}
```

## 8. Supply Chain Record API

### 8.1 Danh sách record

```http
GET /api/records/?limit=50&cursor=<next_cursor>
```

Response dùng pagination chung, sắp tăng dần theo `timestamp`, sau đó `_id`.

### 8.2 Danh sách record theo medicine

```http
GET /api/records/{medicine_id}/?limit=50&cursor=<next_cursor>
```

Không có record phù hợp vẫn trả `200 OK` với `data: []`.

### 8.3 Tạo record hành trình

Yêu cầu JWT một trong 5 role hợp lệ.

```http
POST /api/records/
Authorization: Bearer <access_token>
Content-Type: application/json
```

Body tối thiểu:

```json
{
  "batch_number": "BATCH001",
  "location": "Pharmacy Warehouse A",
  "status": "Delivered"
}
```

Body đầy đủ mẫu:

```json
{
  "batch_number": "BATCH001",
  "location": "Pharmacy Warehouse A",
  "status": "Delivered",
  "temperature": 24.0,
  "humidity": 56.0,
  "quality_status": "Passed",
  "note": "Received by pharmacy warehouse"
}
```

| Trường | Kiểu | Bắt buộc | Ghi chú |
|---|---|:---:|---|
| `batch_number` | string | Có | Phải tồn tại trong `medicines` |
| `location` | string | Có | Tối đa 255 ký tự |
| `status` | enum | Có | Một trong các trạng thái hợp lệ |
| `temperature`, `humidity` | number/null | Không | Điều kiện vận chuyển/bảo quản |
| `quality_status` | string | Không | Ví dụ `Passed`, `Failed` |
| `note` | string | Không | Ghi chú nghiệp vụ; dùng làm lý do recall/cancel nếu có |
| `medicine_id` | string | Không | Backend tự xác định lại từ `batch_number` |
| `timestamp` | datetime | Không | Backend ghi đè bằng thời điểm hiện tại |
| `blockchain_signature` | hex string | Không | Signature custom cho inspect/recall nếu cần; thường không gửi |

Response khi blockchain tắt:

```json
{
  "status": "success",
  "message": "Record added successfully",
  "data": {
    "id": "<new-record-object-id>"
  }
}
```

Response khi blockchain bật:

```json
{
  "status": "success",
  "message": "Record added; blockchain sync queued",
  "data": {
    "id": "<new-record-object-id>",
    "blockchain_sync_status": "pending",
    "blockchain_error": "",
    "blockchain_job_id": "<blockchain-job-object-id>"
  }
}
```

Lưu ý:

- Nếu blockchain bật, medicine current state không nhất thiết đổi ngay trong response; worker xử lý job xong mới cập nhật `synced`, `failed` hoặc `skipped`.
- `Inspected` với `quality_status` thuộc nhóm fail/rejected/không đạt có thể làm smart contract chuyển sang `Recalled`.
- `Recalled` yêu cầu lý do tối thiểu 10 ký tự.
- `Cancelled` dùng role `manufacturer` và lý do tối thiểu 5 ký tự.

Lỗi thường gặp:

- `400 Invalid medicine record data`
- `404 Batch not found`
- `403 Status Produced requires role: manufacturer`
- `403 Lot status Created cannot be recalled`

## 9. Blockchain Read API

### 9.1 Trạng thái blockchain

```http
GET /api/blockchain/status/
```

Nếu gọi công khai/không phải admin, response sẽ ẩn `private_key_set` và `role_private_keys_set`.

Response mẫu:

```json
{
  "status": "success",
  "data": {
    "configured": true,
    "connected": true,
    "contract_address": "0xf9592BDC391C778F2BE7Eb3F736784e505E0B534",
    "chain_id": 11155111,
    "abi_path": ".../medicine/contracts/MedicineTraceabilityABI.json",
    "roles_ready": true,
    "missing_roles": [],
    "counters": {
      "loThuoc": 1,
      "nhaSanXuat": 1,
      "donViKiemDinh": 1,
      "donViVanChuyen": 1,
      "nhaThuoc": 1
    },
    "blockchain_enabled": true
  }
}
```

Nếu gửi JWT của `admin`, response có thể có thêm:

```json
{
  "private_key_set": true,
  "role_private_keys_set": {
    "admin": true,
    "manufacturer": true,
    "inspector": true,
    "logistics": true,
    "pharmacy": true
  }
}
```

### 9.2 Audit đồng bộ MongoDB và blockchain

```http
GET /api/blockchain/sync-audit/
GET /api/blockchain/sync-audit/?check_chain=false&only_problems=true
```

| Tham số | Mặc định | Ghi chú |
|---|---|---|
| `check_chain` | `true` | `0`, `false`, `no` nghĩa là không đọc chain |
| `only_problems` | `false` | `1`, `true`, `yes` nghĩa là chỉ trả item có vấn đề |

Response mẫu:

```json
{
  "status": "success",
  "count": 1,
  "data": {
    "summary": {
      "total": 20,
      "disabled": 0,
      "pending": 1,
      "synced": 18,
      "failed": 1,
      "skipped": 0,
      "unknown": 0,
      "ok": 18,
      "sync_failed": 1,
      "missing_lot_id": 0,
      "chain_read_failed": 0,
      "status_mismatch": 0
    },
    "items": [
      {
        "medicine_id": "6a27d84bdb9d502b56be3b4e",
        "batch_number": "BATCH001",
        "medicine_code": "MED001",
        "name": "Paracetamol 500mg",
        "mongo_status": "Delivered",
        "blockchain_sync_status": "synced",
        "blockchain_lot_id": 1,
        "blockchain_hash": "0x...",
        "blockchain_error": "",
        "blockchain_status": "Delivered",
        "audit_status": "ok"
      }
    ]
  }
}
```

Audit status đáng chú ý: `ok`, `pending`, `sync_failed`, `missing_lot_id`, `chain_read_failed`, `status_mismatch`, `chain_check_skipped`.

### 9.3 Chi tiết lot on-chain

```http
GET /api/blockchain/lots/{blockchain_lot_id}/
```

Response:

```json
{
  "status": "success",
  "data": {
    "lot_id": 1,
    "name": "BATCH001",
    "manufacturer_id": 1,
    "inspector_id": 1,
    "logistics_id": 1,
    "pharmacy_id": 1,
    "stage": 4,
    "stage_text": "Delivered"
  }
}
```

Lỗi cấu hình/kết nối/đọc contract trả `502 Cannot read blockchain lot`.

### 9.4 Lịch sử event theo lot

```http
GET /api/blockchain/lots/{blockchain_lot_id}/history/
```

Endpoint này đọc event đã được sync trong MongoDB collection `blockchain_hashes`, không đọc chain trực tiếp.

Response:

```json
{
  "status": "success",
  "count": 1,
  "data": [
    {
      "_id": "<mongodb-event-id>",
      "event_uid": "0xabc:2",
      "event_name": "CapNhatTrangThai",
      "lot_id": 1,
      "blockchain_lot_id": 1,
      "stage": 2,
      "stage_text": "Produced",
      "updated_by": "0x1234...",
      "timestamp": 1781312400,
      "tx_hash": "0xabc",
      "block_number": 10974810,
      "log_index": 2
    }
  ]
}
```

Chưa sync hoặc không có event thì trả `200 OK`, `count: 0`, `data: []`.

### 9.5 Danh sách event blockchain đã sync

```http
GET /api/blockchain/events/
GET /api/blockchain/events/?event_name=RoleRevoked
GET /api/blockchain/events/?lot_id=1
GET /api/blockchain/events/?wallet=0x1234...&limit=100
```

| Tham số | Bắt buộc | Mặc định | Ghi chú |
|---|:---:|---:|---|
| `event_name` | Không | — | Lọc chính xác theo tên event |
| `wallet` | Không | — | Lọc chính xác theo địa chỉ ví lưu trong event role |
| `lot_id` | Không | — | Lọc theo `lot_id` hoặc `blockchain_lot_id`; phải là số nguyên |
| `limit` | Không | `500` | Tối đa `1000`; nếu sai/nhỏ hơn 1 fallback về `100` |

Event được hỗ trợ:

- `CapNhatTrangThai`
- `NhaSanXuatAdded`
- `DonViKiemDinhAdded`
- `DonViVanChuyenAdded`
- `NhaThuocAdded`
- `RoleRevoked`
- `RoleActivated`

Nếu `lot_id` không phải số nguyên:

```json
{
  "status": "error",
  "message": "lot_id must be an integer"
}
```

## 10. Blockchain Role Management API

Các endpoint này gửi transaction trực tiếp trong HTTP request, không đi qua `blockchain_jobs`.

Yêu cầu:

- JWT user có role `admin`.
- `ADMIN_PRIVATE_KEY` phải là owner hoặc ví đủ quyền trên smart contract.
- `role` chỉ nhận: `manufacturer`, `inspector`, `logistics`, `pharmacy`.

### 10.1 Thêm ví vào role

```http
POST /api/blockchain/roles/add/
Authorization: Bearer <admin_access_token>
Content-Type: application/json
```

Body:

```json
{
  "role": "manufacturer",
  "wallet": "0x0000000000000000000000000000000000000001"
}
```

Response:

```json
{
  "status": "success",
  "message": "Blockchain role added",
  "data": {
    "tx_hash": "0x...",
    "block_number": 10974820,
    "status": 1,
    "role": "manufacturer",
    "wallet": "0x0000000000000000000000000000000000000001"
  }
}
```

### 10.2 Thu hồi role

```http
POST /api/blockchain/roles/revoke/
Authorization: Bearer <admin_access_token>
Content-Type: application/json
```

Body:

```json
{
  "role": "inspector",
  "id": 2,
  "reason": "Role revoked by admin"
}
```

`id` là role ID trên smart contract, không phải Django user ID. `reason` nếu gửi thì tối thiểu 5 ký tự; nếu rỗng backend dùng default.

### 10.3 Kích hoạt lại role

```http
POST /api/blockchain/roles/activate/
Authorization: Bearer <admin_access_token>
Content-Type: application/json
```

Body:

```json
{
  "role": "logistics",
  "id": 3
}
```

Response chứa `tx_hash`, `block_number`, `status`, `role`, `role_id` và message `Blockchain role activated`.

## 11. Cấu hình môi trường liên quan API

Các biến chính trong `.env.example`:

```env
MONGO_URI=mongodb://localhost:27017/tracemed
MONGO_DB_NAME=tracemed

BLOCKCHAIN_ENABLED=False
WEB3_PROVIDER_URL=https://eth-sepolia.g.alchemy.com/v2/YOUR_ALCHEMY_API_KEY
CONTRACT_ADDRESS=0xf9592BDC391C778F2BE7Eb3F736784e505E0B534
CHAIN_ID=11155111
BLOCKCHAIN_DEPLOYMENT_BLOCK=10974796
BLOCKCHAIN_EVENT_CHUNK_SIZE=10
BLOCKCHAIN_EVENT_CONFIRMATIONS=2

PRIVATE_KEY=
ADMIN_PRIVATE_KEY=
MANUFACTURER_PRIVATE_KEY=
INSPECTOR_PRIVATE_KEY=
LOGISTICS_PRIVATE_KEY=
PHARMACY_PRIVATE_KEY=

ADMIN_WALLET_ADDRESS=
MANUFACTURER_WALLET_ADDRESS=
INSPECTOR_WALLET_ADDRESS=
LOGISTICS_WALLET_ADDRESS=
PHARMACY_WALLET_ADDRESS=
WALLET_AUTH_NONCE_TTL_SECONDS=300
WALLET_AUTH_ROLE_SOURCE=contract
ETHERSCAN_BASE_URL=https://sepolia.etherscan.io
```

`WALLET_AUTH_ROLE_SOURCE`:

| Giá trị | Ý nghĩa |
|---|---|
| `contract` | Xác định role bằng smart contract; lỗi nếu không đọc được contract |
| `env` | Xác định role bằng `*_WALLET_ADDRESS` hoặc derive từ `*_PRIVATE_KEY` |
| `hybrid` | Ưu tiên contract, fallback sang env |

## 12. Setup dữ liệu và index cho tester

Tạo group role Django cho wallet authorization:

```powershell
python manage.py seed_auth_roles
```

Lệnh này chỉ tạo group role, không còn tạo user/password demo. Tài khoản đăng nhập hiện là ví EVM được cấu hình trong `.env` hoặc smart contract.

Tạo index MongoDB và seed dữ liệu thuốc:

```powershell
python manage.py ensure_mongo_indexes
python manage.py seed_medicines
python manage.py backfill_medicine_search_fields
```

`ensure_mongo_indexes` hiện tạo index cho:

- `medicines`
- `medicine_records`
- `blockchain_hashes`
- `blockchain_sync_state`
- `blockchain_jobs`

`seed_medicines` tạo dataset 20 batch `BATCH001` đến `BATCH020`, đồng thời tạo lịch sử mẫu cho `BATCH001`, `BATCH002`, `BATCH003` nếu chưa có.

## 13. Worker blockchain và lệnh vận hành

Khi `BLOCKCHAIN_ENABLED=True`, để job `pending` thật sự lên chain và được cập nhật ngược về MongoDB, cần chạy worker.

Luồng worker chuẩn:

1. `process_blockchain_jobs`: lấy job `pending` trong `blockchain_jobs`, gửi transaction lên Sepolia, cập nhật medicine/record thành `synced`, `failed` hoặc `skipped`.
2. `sync_blockchain_events`: đọc event smart contract từ chain, lưu vào `blockchain_hashes`.
3. `reconcile_blockchain_events`: đọc event `CapNhatTrangThai` đã lưu, cập nhật current state của medicine.

### 13.1 Chạy tất cả trong một cửa sổ

Ở thư mục root repo:

```powershell
.\blockchain_all_worker_loop.ps1
```

Script này lặp liên tục:

```powershell
python manage.py process_blockchain_jobs --once --limit 20 --quiet-if-idle
python manage.py sync_blockchain_events --max-chunks 100 --quiet-if-idle
python manage.py reconcile_blockchain_events --limit 1000 --quiet-if-idle
```

Log ghi vào:

```text
blockchain_worker_logs/blockchain_all_worker.log
```

### 13.2 Chạy background workers

```powershell
.\start_blockchain_workers.ps1
```

Hoặc:

```bat
START_BLOCKCHAIN_WORKERS.bat
```

Dừng worker:

```powershell
.\stop_blockchain_workers.ps1
```

Hoặc:

```bat
STOP_BLOCKCHAIN_WORKERS.bat
```

### 13.3 Chạy từng command thủ công

Process queued write jobs:

```powershell
python manage.py process_blockchain_jobs --once --limit 20
python manage.py process_blockchain_jobs --poll-interval 10 --limit 20
```

Sync event blockchain:

```powershell
python manage.py sync_blockchain_events --max-chunks 100
python manage.py sync_blockchain_events --dry-run --max-chunks 10
python manage.py listen_blockchain_events --poll-interval 15 --max-chunks 100
```

Reconcile current medicine state từ event đã sync:

```powershell
python manage.py reconcile_blockchain_events --limit 1000
python manage.py reconcile_blockchain_events --limit 1000 --dry-run
```

Audit:

```powershell
python manage.py audit_blockchain_sync
python manage.py audit_blockchain_sync --no-chain --only-problems
```

`sync_blockchain_events` dùng checkpoint `blockchain_sync_state.sync_key = "all_contract_events"`. Event lưu trong `blockchain_hashes` bằng `event_uid = tx_hash:log_index`, nên chạy lại cùng khoảng block không tạo event trùng.

## 14. Hướng dẫn Postman

1. Import `postman_collection.json`.
2. Kiểm tra collection variable `base_url = http://localhost:8000`.
3. Set `wallet_address` bằng ví có role trên contract hoặc trong `.env`.
4. Chạy **Wallet Login - Get Nonce** để lấy `wallet_login_message`.
5. Dùng MetaMask ký đúng message đó, rồi copy chữ ký vào variable `wallet_signature`.
6. Chạy **Login** hoặc **Wallet Login - Submit Signature (Alias)**.
7. Collection sẽ lưu `access_token` và `refresh_token` nếu test script được bật.
8. Gọi các API write với header `Authorization: Bearer {{access_token}}`.

Lưu ý test blockchain:

- Sau khi tạo medicine/record khi blockchain bật, trạng thái ban đầu thường là `pending`.
- Chạy worker hoặc đợi worker chạy xong rồi gọi lại medicine detail/QR/audit.
- Dùng `/api/blockchain/events/` để xem event đã sync từ chain về MongoDB.
- Dùng `/api/batches/{batch_number}/history/` để xem history đã gộp backend + blockchain.

## 15. Checklist kiểm thử nhanh

- Gọi `/api/auth/wallet/nonce/` bằng ví hợp lệ, ví sai format, ví không có role.
- Login với signature đúng, signature sai, nonce hết hạn, nonce dùng lại.
- Refresh token đúng/sai.
- Gọi `/api/auth/me/` với token hợp lệ/thiếu/hết hạn.
- GET list/detail/search/QR/history public không cần token.
- Tạo medicine hợp lệ, thiếu field, trùng `batch_number`, trùng `medicine_code`.
- Khi blockchain bật, thử tạo medicine bằng `admin` không có role `manufacturer` và bằng `manufacturer`.
- Tạo record theo từng status với đúng/sai role.
- Kiểm tra response `pending` và `blockchain_job_id` khi blockchain bật.
- Chạy `process_blockchain_jobs`, sau đó kiểm tra medicine/record chuyển `synced`, `failed` hoặc `skipped`.
- Chạy `sync_blockchain_events` hai lần để xác nhận không tạo event trùng.
- Chạy `reconcile_blockchain_events` rồi kiểm tra medicine current state.
- Kiểm tra `/api/blockchain/status/` khi không login và khi login admin.
- Kiểm tra `/api/blockchain/events/` với `event_name`, `wallet`, `lot_id`, `limit` và `lot_id` sai kiểu.
- Kiểm tra role management bằng admin token và non-admin token.
