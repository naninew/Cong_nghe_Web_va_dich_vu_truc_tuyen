# Hướng Dẫn Triển Khai & Vận Hành Hệ Thống (Deployment & Operations Guide)

## 1. Giới thiệu tổng quan
Tài liệu này hướng dẫn đầy đủ từ A–Z cách cài đặt, vận hành, tạo dữ liệu mẫu và cập nhật hệ thống **Memora** (Nền tảng Flashcard chuẩn Anki, Mạng tri thức & Quiz Game) với kiến trúc **Cô Lập Mạng Tuyệt Đối**:
- **Chỉ mở cổng đối ngoại `80` và `443`** tại Nginx Gateway (`memora_gateway`). Toàn bộ CSDL (`memora_postgres`), API Backend (`memora_backend`) và Frontend (`memora_frontend`) giao tiếp qua mạng ảo nội bộ `memora_net`.
- **Xác thực nội bộ bảo mật (`username` + `password` băm PBKDF2-HMAC-SHA256 + JWT)**: Không phụ thuộc Google OAuth 2.0, hoạt động đồng nhất trên cả **Windows Local (Docker Desktop)** và **Linux VPS (Production)**.
- **Phân tách rõ 2 kịch bản**:
  1. **Windows Local (Thử nghiệm / Phát triển)**: Chạy qua `http://localhost` (hoặc `https://localhost` với chứng chỉ tự ký), **không cần DuckDNS, không cần Google OAuth**.
  2. **Linux VPS (Production Server)**: Chạy trên Ubuntu/Debian với IPv4 Public cố định, tên miền **DuckDNS** và chứng chỉ SSL **Let's Encrypt** tự động qua Certbot.

---

## 2. Bảng So Sánh Cấu Hình: Windows Local vs Linux Production

| Tiêu chí | Windows Local (Docker Desktop) | Linux VPS (Production) |
| :--- | :--- | :--- |
| **Hệ điều hành** | Windows 10/11 + Docker Desktop (WSL2) | Ubuntu 22.04 LTS / Debian 12 |
| **Địa chỉ truy cập** | `http://localhost` / `https://localhost` (**Không cần DuckDNS**) | `https://<ten-mien>.duckdns.org` (IPv4 cố định) |
| **Chứng chỉ SSL / HTTPS** | Self-signed cert (hoặc dùng HTTP cổng 80) | Chứng chỉ CA chính thức từ **Let's Encrypt** (Certbot Webroot) |
| **Xác thực người dùng** | `username` + `password` (Đăng nhập & Đăng ký trực tiếp) | `username` + `password` (Đăng nhập & Đăng ký trực tiếp) |
| **`ENVIRONMENT`** | `development` | `production` |
| **`SECRET_KEY`** | Chuỗi mặc định trong `.env.example` | Chuỗi 64 ký tự hex ngẫu nhiên (`openssl rand -hex 32`) |
| **Database Image** | `pgvector/pgvector:pg16` (PostgreSQL 16 + pgvector) | `pgvector/pgvector:pg16` (PostgreSQL 16 + pgvector) |
| **Volume lưu trữ** | `postgres_data`, `media_storage`, `model_cache` | `postgres_data`, `media_storage`, `model_cache` (kèm backup định kỳ) |

---

## 3. Khởi Tạo Hệ Thống Trên Windows Local (Docker Desktop)

> Kịch bản này **không dùng DuckDNS và không dùng Google OAuth**.

### Bước 1: Chuẩn bị file `.env` trên PowerShell
```powershell
Copy-Item .env.example .env
```
Các cấu hình tối thiểu cho Local trong `.env`:
```ini
ENVIRONMENT=development
POSTGRES_DB=memora_db
POSTGRES_USER=memora_user
POSTGRES_PASSWORD=SuperSecretPassword123!
SECRET_KEY=e83b4c1945a0b41f89c6d3215f76b1049c32f8b5a120ef7289d0c64819a3ef21

# Knowledge Network (Mạng tri thức) - mặc định chạy CPU trong Docker
EMBEDDING_MODEL_NAME=BAAI/bge-m3
EMBEDDING_MODEL_PATH=/app/models/bge-m3
EMBEDDING_DEVICE=cpu
HF_HOME=/app/models/hf
KN_TOP_K=10
KN_SIMILARITY_THRESHOLD=0.7
```

### Bước 2: Tạo chứng chỉ SSL tự ký cho `localhost` (Bắt buộc để Gateway khởi động)
Vì `nginx/nginx.conf` mở cả cổng 80 và cổng 443 trỏ tới `nginx/ssl/live/fullchain.pem` và `privkey.pem`, chạy lệnh PowerShell sau nếu thư mục `nginx/ssl/live` chưa có chứng chỉ:
```powershell
python -c "from cryptography import x509; from cryptography.x509.oid import NameOID; from cryptography.hazmat.primitives import hashes, serialization; from cryptography.hazmat.primitives.asymmetric import rsa; import datetime, os; key = rsa.generate_private_key(65537, 2048); cert = x509.CertificateBuilder().subject_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'localhost')])).issuer_name(x509.Name([x509.NameAttribute(NameOID.COMMON_NAME, 'localhost')])).public_key(key.public_key()).serial_number(x509.random_serial_number()).not_valid_before(datetime.datetime.now(datetime.timezone.utc)).not_valid_after(datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(days=365)).sign(key, hashes.SHA256()); os.makedirs('nginx/ssl/live', exist_ok=True); open('nginx/ssl/live/privkey.pem', 'wb').write(key.private_bytes(serialization.Encoding.PEM, serialization.PrivateFormat.TraditionalOpenSSL, serialization.NoEncryption())); open('nginx/ssl/live/fullchain.pem', 'wb').write(cert.public_bytes(serialization.Encoding.PEM))"
```

### Bước 3: Build và khởi chạy toàn bộ container
```powershell
docker compose pull postgres
docker compose up -d --build
```
> **Lưu ý:**
> - Lần đầu build `backend` sẽ mất vài phút để tải PyTorch CPU và thư viện NLP.
> - Lần đầu người dùng bấm **Xây dựng mạng tri thức** trên giao diện, container `backend` sẽ tự tải trọng số `BAAI/bge-m3` (~2.3 GB) vào volume `model_cache`.

### Bước 4: Khởi tạo 3 tài khoản mẫu & dữ liệu kiểm thử (Tùy chọn cho test)
```powershell
docker exec memora_backend_1 python scripts/seed_multi_user_mock.py
# Hoặc tái tạo lại toàn bộ lịch sử học 3–9 tháng trên CSDL đã có dữ liệu:
docker exec memora_backend_1 python scripts/seed_multi_user_mock.py --reset-all
```
Sau khi chạy xong, bạn có sẵn 3 tài khoản độc lập hoàn toàn (mật khẩu chung `Memora@123`), mọi bộ thẻ lá đều đạt tiến độ học tối thiểu $\ge 30\%$ với đầy đủ các trạng thái thẻ (chủ đạo là nhóm đã tương đối thuộc):
- `hocvien1`: Thuật toán `FSRS-5`, đã nạp bộ *Tiếng Nhật Tổng Hợp*, có sẵn lịch sử học ~8.5 tháng (kèm các khoảng nghỉ ngắt quãng), chuỗi ngày học hiện tại và Mạng tri thức mẫu.
- `hocvien2`: Thuật toán `Anki SM-2`, đã nạp *600 câu GPLX B2* và *250 câu GPLX hạng A, A1*, có sẵn lịch sử học ~5.5 tháng (kèm khoảng nghỉ ngắt quãng).
- `hocvien3`: Thuật toán `FSRS-5`, sở hữu bộ thẻ riêng nhỏ (*Tiếng Anh Giao Tiếp::Cơ bản*) với lịch sử học ~3.5 tháng để kiểm chứng không rò rỉ dữ liệu giữa các tài khoản.

### Bước 5: Truy cập và sử dụng
- Mở trình duyệt tại `http://localhost` (hoặc `https://localhost`).
- Đăng nhập bằng `hocvien1` / `Memora@123` (hoặc tự tạo tài khoản mới qua tab **Tạo tài khoản mới**).

---

## 4. Triển Khai Trên Server Linux Cố Định IPv4 (Production VPS Setup)

Áp dụng cho DigitalOcean, Linode, AWS EC2, Google Cloud Compute, Vultr, Hetzner, Vietnix...

### 4.1. Cài đặt Docker & Docker Compose trên Ubuntu 22.04 LTS
```bash
sudo apt update && sudo apt upgrade -y
sudo apt install -y curl git ufw ca-certificates gnupg lsb-release

sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg

echo \
  "deb [arch="$(dpkg --print-architecture)" signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu \
  "$(. /etc/os-release && echo "$VERSION_CODENAME")" stable" | \
  sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt update
sudo apt install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin
sudo systemctl enable --now docker
```

### 4.2. Cấu hình Tường lửa (UFW Firewall)
```bash
sudo ufw default deny incoming
sudo ufw default allow outgoing
sudo ufw allow 22/tcp    # SSH
sudo ufw allow 80/tcp    # HTTP & ACME Webroot Challenge
sudo ufw allow 443/tcp   # HTTPS
sudo ufw enable
```

### 4.3. Cấu hình Tên miền DuckDNS với IPv4 cố định
1. Truy cập [https://www.duckdns.org](https://www.duckdns.org) và đăng nhập.
2. Tạo subdomain mới (ví dụ `myankicloud`), điền địa chỉ **IPv4 Public cố định** của VPS và bấm **update ip**.
3. Kiểm tra phân giải tên miền:
   ```bash
   nslookup myankicloud.duckdns.org
   ```

### 4.4. Tải mã nguồn & cấu hình `.env` Production
```bash
cd /opt
sudo git clone <your-repository-url> memora
cd memora
sudo cp .env.example .env
sudo nano .env
```
Thông số Production trong `.env`:
```ini
ENVIRONMENT=production
DUCKDNS_DOMAIN=myankicloud

POSTGRES_DB=memora_db
POSTGRES_USER=memora_user
POSTGRES_PASSWORD=YourExtremelyStrongRandomPasswordHere!

# Tạo bằng lệnh: openssl rand -hex 32
SECRET_KEY=94c8b21...your_generated_hex_key...

EMBEDDING_MODEL_NAME=BAAI/bge-m3
EMBEDDING_MODEL_PATH=/app/models/bge-m3
EMBEDDING_DEVICE=cpu
HF_HOME=/app/models/hf
KN_TOP_K=10
KN_SIMILARITY_THRESHOLD=0.7
```

### 4.5. Cấp phát Chứng chỉ SSL Let's Encrypt qua Certbot (Webroot)
```bash
mkdir -p nginx/ssl nginx/certbot-www

# Khởi chạy Gateway lắng nghe cổng 80 để phục vụ ACME challenge
docker compose up -d gateway

# Xin cấp chứng chỉ SSL chính thức
docker run -it --rm --name certbot \
  -v "$(pwd)/nginx/ssl:/etc/letsencrypt" \
  -v "$(pwd)/nginx/certbot-www:/var/www/certbot" \
  certbot/certbot certonly --webroot \
  --webroot-path=/var/www/certbot \
  -d ${DUCKDNS_DOMAIN}.duckdns.org \
  --email admin@${DUCKDNS_DOMAIN}.duckdns.org \
  --agree-tos --no-eff-email

# Liên kết chứng chỉ về đường dẫn chuẩn của nginx.conf
cd nginx/ssl/live
ln -sf ${DUCKDNS_DOMAIN}.duckdns.org/fullchain.pem fullchain.pem
ln -sf ${DUCKDNS_DOMAIN}.duckdns.org/privkey.pem privkey.pem
cd ../../..

# Khởi chạy toàn bộ hệ thống
docker compose pull postgres
docker compose up -d --build
```

---

## 5. Quản Lý Tài Khoản & Kiểm Chứng Dữ Liệu
- Sau khi triển khai thành công trên Production, truy cập `https://<ten-mien>.duckdns.org/login` và dùng tab **Tạo tài khoản mới** để tạo tài khoản học tập cá nhân.
- Toàn bộ mật khẩu được băm bằng PBKDF2-HMAC-SHA256 (260,000 vòng lặp).
- Người dùng có thể đổi tên hiển thị, email (tùy chọn), mục tiêu hàng ngày, thuật toán mặc định (`FSRS-5` hoặc `Anki SM-2`) và đổi mật khẩu tại mục **Hồ sơ & Cài đặt**.

---

## 6. Quy Trình Cập Nhật Hệ Thống An Toàn (Safe Update Procedure)

Tuyệt đối **không chạy `docker compose down -v`** vì tùy chọn `-v` sẽ xóa toàn bộ volume dữ liệu (`postgres_data`, `media_storage`, `model_cache`). Thực hiện đúng các bước sau:

### Bước 1: Sao lưu CSDL PostgreSQL (Backup)
*(Nếu `memora_postgres` đang tắt, chạy `docker start memora_postgres` và chờ 3 giây trước khi dump.)*
- **Windows (PowerShell)**:
  ```powershell
  New-Item -ItemType Directory -Force -Path backups | Out-Null
  $ts = Get-Date -Format "yyyyMMdd_HHmmss"
  docker exec memora_postgres pg_dump -U memora_user memora_db | Out-File -FilePath "backups\backup_$ts.sql" -Encoding utf8
  ```
- **Linux / macOS (Bash)**:
  ```bash
  mkdir -p backups
  docker exec -t memora_postgres pg_dump -U memora_user memora_db > backups/backup_$(date +%Y%m%d_%H%M%S).sql
  ```

### Bước 2: Kéo mã nguồn mới nhất & đối chiếu `.env`
```bash
git fetch origin
git pull origin <tên-branch-cần-deploy>
```

### Bước 3: Kiểm tra Migration CSDL
FastAPI `lifespan` trong `backend/app/main.py` tự động thực thi an toàn lúc khởi động:
- Kích hoạt `CREATE EXTENSION IF NOT EXISTS vector`.
- Tạo các bảng mới (`daily_deck_progress`, `card_embeddings`, `knowledge_edges`, `knowledge_networks`...).
- Thêm idempotent các cột mới trên `users` (`username`, `password_hash`, `preferred_scheduler`) và backfill `username` cho tài khoản cũ nếu có.

### Bước 4: Pull image DB (nếu có thay đổi) và Rebuild Backend / Frontend
```bash
docker compose pull postgres
docker compose build backend frontend
```

### Bước 5: Tái tạo Container theo đúng thứ tự
```bash
docker compose up -d --force-recreate --no-deps postgres
docker compose up -d --force-recreate --no-deps backend frontend
docker compose up -d --force-recreate --no-deps gateway
```

### Bước 6: Kiểm tra trạng thái & logs
```bash
docker compose ps
docker compose logs -f --tail=100 backend
```

### Bước 7: Khôi phục Dữ liệu (Khi có sự cố)
- **Windows (PowerShell)**:
  ```powershell
  Get-Content backups\backup_YYYYMMDD_HHMMSS.sql -Raw | docker exec -i memora_postgres psql -U memora_user -d memora_db
  ```
- **Linux / macOS (Bash)**:
  ```bash
  cat backups/backup_YYYYMMDD_HHMMSS.sql | docker exec -i memora_postgres psql -U memora_user -d memora_db
  ```

---

## 7. Chính Sách Cách Ly & Bảo Mật Cổng Mạng

```mermaid
flowchart LR
    Internet["Internet / Trình duyệt"]
    subgraph HostPorts ["Cổng mở ra ngoài Host"]
        P80["Port 80: HTTP (Redirect & ACME)"]
        P443["Port 443: HTTPS (TLS)"]
    end
    subgraph DockerBridge ["Mạng nội bộ cô lập (memora_net)"]
        Gateway["memora_gateway (Nginx)"]
        Backend["memora_backend (FastAPI:8000)"]
        Frontend["memora_frontend (Nginx:80)"]
        Postgres["memora_postgres (pgvector/pg16:5432)"]
    end
    Internet --> HostPorts
    HostPorts --> Gateway
    Gateway -->|frontend:80| Frontend
    Gateway -->|backend:8000| Backend
    Backend -->|postgres:5432| Postgres
```

---

## 8. Xử Lý Sự Cố Thường Gặp (Troubleshooting)

1. **Gateway Crash-Loop (`host not found in upstream` hoặc `network sandbox not found`)**:
   ```bash
   docker rm -f memora_gateway
   docker compose up -d gateway
   ```
2. **Lỗi `tls: failed to verify certificate` khi chạy `docker compose build` trên Windows Docker Desktop**:
   Pull base image trước bằng Docker CLI rồi chạy build lại:
   ```powershell
   docker pull python:3.11-slim
   docker compose build backend frontend
   ```
3. **Gia hạn chứng chỉ SSL Let's Encrypt trên Linux VPS**:
   ```bash
   docker run --rm --name certbot-renew \
     -v "$(pwd)/nginx/ssl:/etc/letsencrypt" \
     -v "$(pwd)/nginx/certbot-www:/var/www/certbot" \
     certbot/certbot renew --webroot --webroot-path=/var/www/certbot
   docker exec memora_gateway nginx -s reload
   ```
