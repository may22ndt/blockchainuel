# Hướng dẫn Deploy TraceMed

## Tổng quan kiến trúc

```
                        Internet
                           │
                    [Nginx / Frontend]
                      port 80/443
                           │
               ┌───────────┴───────────┐
               │                       │
         /api/* proxy             Static React
               │
         [Django Backend]
            port 8000
               │
      ┌────────┴────────┐
      │                 │
  [MongoDB]       [Blockchain Worker]
  port 27017      (process_jobs + sync_events)
                        │
                  [Ethereum Sepolia]
                  via Alchemy RPC
```

---

## 1. Chạy local (development)

### Yêu cầu

| Công cụ | Phiên bản |
|---------|-----------|
| Python | 3.11+ |
| Node.js | 18+ |
| MongoDB | 7.x |
| MetaMask | Extension trên Chrome/Firefox |

### Bước 1: Cài MongoDB

**macOS:**
```bash
brew tap mongodb/brew
brew install mongodb-community@7.0
brew services start mongodb-community@7.0
```

**Windows:**
Tải installer tại mongodb.com/try/download/community, cài với option "Run as Service".

**Ubuntu/Debian:**
```bash
curl -fsSL https://www.mongodb.org/static/pgp/server-7.0.asc | sudo gpg -o /usr/share/keyrings/mongodb-server-7.0.gpg --dearmor
echo "deb [ arch=amd64,arm64 signed-by=/usr/share/keyrings/mongodb-server-7.0.gpg ] https://repo.mongodb.org/apt/ubuntu jammy/mongodb-org/7.0 multiverse" | sudo tee /etc/apt/sources.list.d/mongodb-org-7.0.list
sudo apt-get update && sudo apt-get install -y mongodb-org
sudo systemctl start mongod
```

### Bước 2: Cấu hình Backend

```bash
cd TraceMed/tracemed_backend

# Tạo virtual environment
python -m venv venv

# Kích hoạt (macOS/Linux)
source venv/bin/activate
# Kích hoạt (Windows)
venv\Scripts\activate

# Cài dependencies
pip install -r requirements.txt

# Tạo file .env từ mẫu
cp .env.example .env
```

Chỉnh sửa `.env` — phần tối thiểu cần có:
```env
DJANGO_SECRET_KEY=bat-ky-chuoi-nao-cung-duoc-de-local
DEBUG=True
MONGO_URI=mongodb://localhost:27017/tracemed
BLOCKCHAIN_ENABLED=False

# Nếu muốn đăng nhập với ví cụ thể (không cần contract):
WALLET_AUTH_ROLE_SOURCE=env
MANUFACTURER_WALLET_ADDRESS=0xDIA_CHI_VI_CUA_BAN
```

```bash
# Khởi tạo database
python manage.py migrate
python manage.py seed_auth_roles
python manage.py ensure_mongo_indexes

# (Tùy chọn) Seed 20 lô thuốc mẫu
python manage.py seed_medicines

# Chạy server
python manage.py runserver
# Backend chạy tại: http://localhost:8000
```

### Bước 3: Cấu hình Frontend

```bash
cd TraceMed/tracemed_frontend
npm install
npm run dev
# Frontend chạy tại: http://localhost:5173
```

> Frontend tự proxy `/api/*` sang `http://localhost:8000` (đã cấu hình trong `vite.config.js`).

### Bước 4: (Tùy chọn) Bật Blockchain Workers

Chỉ cần khi `BLOCKCHAIN_ENABLED=True` trong `.env`.

**macOS/Linux — 3 terminal riêng:**
```bash
# Terminal 1: Process jobs
python manage.py process_blockchain_jobs --poll-interval 10

# Terminal 2: Sync events từ chain
python manage.py sync_blockchain_events --max-chunks 100

# Terminal 3: Reconcile state
python manage.py reconcile_blockchain_events --limit 1000
```

**Windows (PowerShell):**
```powershell
.\blockchain_all_worker_loop.ps1
# hoặc
.\START_BLOCKCHAIN_WORKERS.bat
```

---

## 2. Deploy với Docker Compose (khuyến nghị cho production)

### Yêu cầu

- Server Linux (Ubuntu 22.04+) với ít nhất 2GB RAM
- Docker 24+ và Docker Compose v2
- Tên miền (nếu muốn HTTPS)

### Bước 1: Cài Docker

```bash
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER
newgrp docker
```

### Bước 2: Clone project lên server

```bash
git clone <repo-url> tracemed
cd tracemed
```

Hoặc upload thư mục project bằng `scp`:
```bash
scp -r /path/to/BlockChain-Project-BE-m-i user@server-ip:~/tracemed
```

### Bước 3: Tạo file .env production

```bash
cd TraceMed/tracemed_backend
cp .env.production.example .env
nano .env      # chỉnh sửa các giá trị
```

Các giá trị **bắt buộc phải đổi**:

```env
DJANGO_SECRET_KEY=<chuoi-random-50-ky-tu>
DEBUG=False
ALLOWED_HOSTS=<ip-server-hoac-domain>
CORS_ALLOWED_ORIGINS=http://<ip-server-hoac-domain>

BLOCKCHAIN_ENABLED=True
WEB3_PROVIDER_URL=https://eth-sepolia.g.alchemy.com/v2/<KEY>
CONTRACT_ADDRESS=0xf9592BDC391C778F2BE7Eb3F736784e505E0B534

ADMIN_PRIVATE_KEY=0x<private-key>
MANUFACTURER_PRIVATE_KEY=0x<private-key>
INSPECTOR_PRIVATE_KEY=0x<private-key>
LOGISTICS_PRIVATE_KEY=0x<private-key>
PHARMACY_PRIVATE_KEY=0x<private-key>

WALLET_AUTH_ROLE_SOURCE=contract
```

Tạo `DJANGO_SECRET_KEY` mạnh:
```bash
python3 -c "import secrets; print(secrets.token_urlsafe(50))"
```

### Bước 4: Cấu hình Frontend URL

Nếu deploy lên domain cụ thể, tạo file `.env` cho frontend:
```bash
echo "VITE_API_URL=http://<ip-server>:8000" > TraceMed/tracemed_frontend/.env
```

Nếu frontend và backend cùng domain (nginx proxy), không cần đặt `VITE_API_URL`.

### Bước 5: Chỉnh `docker-compose.yml` cho production

Mở `docker-compose.yml` và:
- **Xóa** dòng `- "27017:27017"` trong service `mongodb` (không expose MongoDB ra ngoài)
- **Xóa** dòng `- ./TraceMed/tracemed_backend:/app` trong service `backend` (không mount volume)

### Bước 6: Build và chạy

```bash
cd /path/to/tracemed    # thư mục chứa docker-compose.yml

# Build tất cả images
docker compose build

# Chạy toàn bộ stack
docker compose up -d

# Kiểm tra logs
docker compose logs -f
docker compose logs backend
docker compose logs worker
```

### Bước 7: Xác nhận hoạt động

```bash
# Kiểm tra backend
curl http://localhost:8000/
# Kết quả: TraceMed medicine app is working

# Kiểm tra frontend
curl http://localhost:80/
# Kết quả: HTML của trang web

# Kiểm tra blockchain
curl http://localhost:8000/api/blockchain/status/
```

---

## 3. Deploy lên Cloud (Render + Vercel)

Option này phù hợp nếu không có VPS.

### Backend trên Render (free tier)

1. Tạo tài khoản tại render.com
2. New → **Web Service** → kết nối GitHub repo
3. Cấu hình:
   - **Root Directory:** `TraceMed/tracemed_backend`
   - **Build Command:** `pip install -r requirements.prod.txt`
   - **Start Command:** `gunicorn tracemed_backend.wsgi:application --bind 0.0.0.0:$PORT --workers 2`
4. Thêm **Environment Variables** từ `.env.production.example`
5. Thêm biến `MONGO_URI` trỏ đến MongoDB Atlas (xem mục dưới)

### MongoDB Atlas (free tier)

1. Tạo tài khoản tại cloud.mongodb.com
2. Tạo cluster M0 (free)
3. Database Access → Tạo user + password
4. Network Access → Add `0.0.0.0/0` (allow all) hoặc IP của Render
5. Connect → Drivers → Copy connection string:
   ```
   mongodb+srv://user:password@cluster.mongodb.net/tracemed
   ```
6. Dán vào biến `MONGO_URI` trên Render

### Frontend trên Vercel (free)

1. Tạo tài khoản tại vercel.com
2. Import project → chọn thư mục `TraceMed/tracemed_frontend`
3. **Framework Preset:** Vite
4. **Root Directory:** `TraceMed/tracemed_frontend`
5. Thêm **Environment Variable:**
   ```
   VITE_API_URL = https://<your-render-app>.onrender.com
   ```
6. Deploy

### Background Worker trên Render

Tạo thêm một service loại **Background Worker**:
- **Root Directory:** `TraceMed/tracemed_backend`
- **Build Command:** `pip install -r requirements.prod.txt`
- **Start Command:**
  ```bash
  while true; do
    python manage.py process_blockchain_jobs --once --limit 20 --quiet-if-idle
    python manage.py sync_blockchain_events --max-chunks 100 --quiet-if-idle
    python manage.py reconcile_blockchain_events --limit 1000 --quiet-if-idle
    sleep 15
  done
  ```
- Dùng cùng Environment Variables với backend service

---

## 4. Cấu hình HTTPS với Nginx + Certbot (production VPS)

```bash
sudo apt install nginx certbot python3-certbot-nginx -y

# Tạo config nginx
sudo nano /etc/nginx/sites-available/tracemed
```

```nginx
server {
    server_name yourdomain.com;

    # Frontend
    location / {
        proxy_pass http://localhost:80;
        proxy_set_header Host $host;
    }

    # Backend API
    location /api/ {
        proxy_pass http://localhost:8000;
        proxy_set_header Host $host;
        proxy_set_header X-Real-IP $remote_addr;
        proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
        proxy_set_header X-Forwarded-Proto $scheme;
    }
}
```

```bash
sudo ln -s /etc/nginx/sites-available/tracemed /etc/nginx/sites-enabled/
sudo nginx -t
sudo systemctl reload nginx

# Cài SSL certificate miễn phí
sudo certbot --nginx -d yourdomain.com
```

---

## 5. Blockchain Setup chi tiết

### Lấy Alchemy API Key (free)

1. Đăng ký tại alchemy.com
2. Create App → Network: **Ethereum Sepolia**
3. Copy HTTPS URL → dán vào `WEB3_PROVIDER_URL`

### Lấy Sepolia ETH testnet (free)

Mỗi ví cần ETH để trả gas phí khi gửi transaction:
- faucet.sepolia.dev
- sepoliafaucet.com
- Nhập địa chỉ ví, nhận ETH miễn phí (chỉ dùng trên testnet)

### Tạo ví mới cho từng role

```python
# Chạy trong Python
from eth_account import Account
for role in ['admin', 'manufacturer', 'inspector', 'logistics', 'pharmacy']:
    acc = Account.create()
    print(f"{role}: {acc.address} | key: {acc.key.hex()}")
```

### Thêm ví vào smart contract

Sau khi backend chạy và BLOCKCHAIN_ENABLED=True, đăng nhập với ví admin rồi gọi API:

```bash
# Bước 1: Lấy JWT admin
NONCE=$(curl -s "http://localhost:8000/api/auth/wallet/nonce/?wallet=0xADMIN_ADDRESS" | jq -r '.data.message')
# Ký message bằng MetaMask, lấy signature

# Bước 2: Login
TOKEN=$(curl -s -X POST http://localhost:8000/api/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"wallet":"0xADMIN_ADDRESS","signature":"0xSIGNATURE"}' | jq -r '.data.access')

# Bước 3: Thêm role manufacturer
curl -X POST http://localhost:8000/api/blockchain/roles/add/ \
  -H "Authorization: Bearer $TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"role":"manufacturer","wallet":"0xMANUFACTURER_ADDRESS"}'
```

---

## 6. Quản lý Docker Compose

```bash
# Xem status các container
docker compose ps

# Xem log realtime
docker compose logs -f backend
docker compose logs -f worker

# Restart một service
docker compose restart backend

# Dừng toàn bộ (giữ data)
docker compose stop

# Xóa container (giữ volume MongoDB)
docker compose down

# Xóa tất cả kể cả data (CẢNH BÁO: mất data)
docker compose down -v

# Update sau khi sửa code
docker compose build backend
docker compose up -d backend

# Vào terminal container backend
docker compose exec backend bash

# Chạy lệnh Django
docker compose exec backend python manage.py seed_medicines
docker compose exec backend python manage.py audit_blockchain_sync
```

---

## 7. Checklist deploy production

- [ ] `DEBUG=False` trong `.env`
- [ ] `DJANGO_SECRET_KEY` là chuỗi random mạnh (>=50 ký tự)
- [ ] `ALLOWED_HOSTS` chứa đúng domain/IP
- [ ] `CORS_ALLOWED_ORIGINS` chứa đúng URL frontend
- [ ] MongoDB có backup định kỳ (Atlas tự động backup nếu dùng M10+)
- [ ] Mỗi ví role đủ Sepolia ETH để trả gas
- [ ] `BLOCKCHAIN_ENABLED=True` và `WEB3_PROVIDER_URL` hợp lệ
- [ ] Tất cả private keys được bảo mật (không commit vào git)
- [ ] HTTPS được bật nếu có domain
- [ ] Blockchain worker đang chạy
- [ ] Gọi `/api/blockchain/status/` xác nhận `connected: true`
- [ ] Test đăng nhập với MetaMask
- [ ] Test tạo thuốc và xem `blockchain_sync_status: synced`

---

## 8. Biến môi trường tổng hợp

| Biến | Bắt buộc | Mô tả |
|------|----------|-------|
| `DJANGO_SECRET_KEY` | Có | Chuỗi bí mật Django |
| `DEBUG` | Có | `False` trên production |
| `ALLOWED_HOSTS` | Có | Domain/IP server |
| `CORS_ALLOWED_ORIGINS` | Có | URL frontend |
| `MONGO_URI` | Có | Connection string MongoDB |
| `BLOCKCHAIN_ENABLED` | Có | `True/False` |
| `WEB3_PROVIDER_URL` | Blockchain | Alchemy/Infura Sepolia URL |
| `CONTRACT_ADDRESS` | Blockchain | Địa chỉ smart contract |
| `ADMIN_PRIVATE_KEY` | Blockchain | Key ví admin on-chain |
| `MANUFACTURER_PRIVATE_KEY` | Blockchain | Key ví nhà sản xuất |
| `INSPECTOR_PRIVATE_KEY` | Blockchain | Key ví kiểm định |
| `LOGISTICS_PRIVATE_KEY` | Blockchain | Key ví vận chuyển |
| `PHARMACY_PRIVATE_KEY` | Blockchain | Key ví nhà thuốc |
| `WALLET_AUTH_ROLE_SOURCE` | Có | `contract` / `env` / `hybrid` |
| `VITE_API_URL` | Frontend | URL backend (để trống nếu cùng domain) |

---

## 9. Xử lý sự cố thường gặp

**Backend lỗi `Cannot connect to MongoDB`**
```bash
# Kiểm tra MongoDB đang chạy
docker compose ps mongodb
# Kiểm tra MONGO_URI đúng format
```

**Đăng nhập trả lỗi `Wallet is not configured for a TraceMed role`**
```
WALLET_AUTH_ROLE_SOURCE=env
# Và thêm ví vào MANUFACTURER_WALLET_ADDRESS (hoặc role tương ứng)
```

**Blockchain status `connected: false`**
```
# Kiểm tra WEB3_PROVIDER_URL còn hạn (Alchemy free tier có giới hạn)
# Kiểm tra CONTRACT_ADDRESS đúng
```

**Worker không xử lý jobs**
```bash
docker compose logs worker    # Xem log
# Kiểm tra ví có đủ Sepolia ETH không
# Kiểm tra BLOCKCHAIN_ENABLED=True
```

**Frontend trắng / 404 khi refresh**
```
# Nginx phải có: try_files $uri $uri/ /index.html;
# Đã có trong nginx.conf được cung cấp
```
