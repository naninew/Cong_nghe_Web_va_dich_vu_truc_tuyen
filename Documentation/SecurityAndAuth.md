# Thiết Kế Cơ Chế Bảo Mật & Xác Thực (Security & Authentication)

## 1. Giới thiệu tổng quan
Hệ thống Memora sử dụng cơ chế xác thực nội bộ bằng **Tên tài khoản & Mật khẩu (`username` + `password`)** kết hợp **JWT (JSON Web Token)** và **Cô lập dữ liệu đa người dùng (Multi-Tenant Logical Isolation)**. Thiết kế này giúp hệ thống hoạt động độc lập hoàn toàn trên cả máy tính cá nhân (Windows Local) và máy chủ Linux thực tế (VPS) mà không phụ thuộc vào dịch vụ đăng nhập bên thứ ba (Google OAuth).

---

## 2. Quy Trình Đăng Ký, Đăng Nhập & Quản Lý Phiên (JWT)

```mermaid
sequenceDiagram
    autonumber
    actor User as Người dùng
    participant Browser as Trình duyệt (Vue.js)
    participant API as FastAPI Backend
    participant DB as PostgreSQL

    alt Tạo tài khoản mới
        User->>Browser: Nhập username, tên hiển thị, mật khẩu, thuật toán SRS
        Browser->>API: POST /api/v1/auth/register
        API->>API: Băm mật khẩu bằng PBKDF2-HMAC-SHA256 (salt ngẫu nhiên 16B)
        API->>DB: INSERT users & DeckConfig mặc định
    else Đăng nhập tài khoản hiện có
        User->>Browser: Nhập username + password
        Browser->>API: POST /api/v1/auth/login
        API->>DB: Truy vấn User theo username (hoặc email)
        API->>API: Đối chiếu hash bằng hmac.compare_digest (constant-time)
    end

    API->>API: Sinh cặp JWT (Access Token + Refresh Token)
    API-->>Browser: Trả về {access_token, refresh_token, user}
    Browser->>Browser: Lưu access_token vào Pinia store & localStorage
    Note over Browser,API: Các request tiếp theo gửi Header:<br>Authorization: Bearer <access_token>
```

### 2.1. Bảo mật mật khẩu (PBKDF2-HMAC-SHA256)
- Triển khai tại `backend/app/core/security.py`:
  - Sử dụng `hashlib.pbkdf2_hmac("sha256", ...)` với **260,000 vòng lặp** và **salt ngẫu nhiên 16 bytes (`secrets.token_hex(16)`)**.
  - Lưu trữ theo định dạng chuẩn: `pbkdf2_sha256$260000$<salt_hex>$<hash_hex>`.
  - Kiểm tra mật khẩu bằng `hmac.compare_digest` nhằm chống tấn công đo thời gian (timing attack).
- Hỗ trợ đổi mật khẩu an toàn qua `POST /api/v1/auth/change-password` (bắt buộc xác thực mật khẩu hiện tại).

### 2.2. Cấu trúc và Thời hạn của JWT
1. **Access Token**:
   - Thuật toán ký: `HS256` với khóa bí mật `SECRET_KEY`.
   - Thời hạn mặc định: `ACCESS_TOKEN_EXPIRE_MINUTES` (1440 phút = 1 ngày, có thể tùy chỉnh trong `.env`).
   - Payload gồm: `sub` (`user.id`), `username`, `role`, `exp`, `iat`.
2. **Refresh Token**:
   - Thời hạn: `REFRESH_TOKEN_EXPIRE_DAYS` (14 ngày), chứa thêm `"type": "refresh"`, dùng tại `POST /api/v1/auth/refresh`.

---

## 3. Phân Tách Dữ Liệu Đa Người Dùng (Multi-Tenant Isolation)

- **Nguyên tắc cốt lõi**: Toàn bộ các bảng dữ liệu học tập (`decks`, `deck_configs`, `daily_deck_progress`, `notetypes`, `notes`, `cards`, `revlogs`, `game_sessions`, `card_embeddings`, `knowledge_edges`, `knowledge_networks`) đều gắn khóa ngoại `user_id`.
- **Ánh xạ ID khi nhập `.apkg`**: Khi nhiều tài khoản cùng nhập chung 1 file `.apkg`, `ImportService._remap_id(user_id, original_id)` băm `MD5(f"{user_id}:{original_id}")` để sinh khóa chính riêng biệt cho từng tài khoản — đảm bảo không bao giờ xung đột khóa chính hay ghi đè dữ liệu của tài khoản khác.
- **Kiểm tra quyền sở hữu ở mọi tầng**:
  - Tầng API sử dụng `get_current_user` (`backend/app/core/deps.py`) và lọc `WHERE user_id = :current_user_id` trên mọi truy vấn đọc/sửa/xóa.
  - Tiến trình nền như Import `.apkg` (`/import-export/import/status/{job_id}`) và Build Mạng tri thức (`/knowledge-network/jobs/{job_id}`) cũng gắn `user_id` để từ chối truy cập chéo tài khoản.
  - Bộ test tự động `backend/tests/test_auth_and_isolation.py` kiểm chứng nghiêm ngặt sự cô lập giữa **3 tài khoản độc lập**.

---

## 4. An Toàn Dữ Liệu Tập Tin & Phòng Chống XSS

1. **Chống Zip-Slip khi nhập `.apkg`**: `ApkgImporter._extract()` kiểm tra `os.path.realpath()` của mọi thành phần trong file ZIP phải nằm trong thư mục tạm hợp lệ.
2. **Giới hạn dung lượng tải lên**: Nginx cấu hình `client_max_body_size 100M;`, backend chỉ chấp nhận các phần mở rộng `.apkg`, `.colpkg`, `.zip`.
3. **Khử khuẩn HTML (XSS Sanitization) 2 tầng**:
   - **Backend (`anki_core/template/filters.py`)**: `sanitize_html()` loại bỏ `<script>`, `<iframe>`, `<object>`, `<embed>`, event attributes (`onclick=...`) và `javascript:` URL trước khi dựng thẻ; đồng thời loại bỏ `[sound:...]`.
   - **Frontend (`frontend/src/utils/ankiHtml.ts`)**: `DOMPurify.sanitize()` lọc lại toàn bộ HTML trước khi gắn vào `v-html`, không thực thi inline JavaScript từ template Anki bên thứ ba.

---

## 5. Bảo Mật Gateway & Tách Mạng Docker
- Nginx Gateway là điểm tiếp nhận duy nhất trên cổng `80` (HTTP) và `443` (HTTPS TLSv1.2/TLSv1.3 với các header `X-Frame-Options`, `X-Content-Type-Options`, `Referrer-Policy`).
- PostgreSQL, FastAPI Backend và Frontend chỉ giao tiếp qua mạng bridge nội bộ `memora_net`, không mở cổng ra ngoài Host.
