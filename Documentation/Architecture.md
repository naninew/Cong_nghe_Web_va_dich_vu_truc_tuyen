# Kiến trúc Hệ thống & Tầm nhìn — Memora (Anki Web Platform)

## 1. Tầm nhìn sản phẩm
**Memora** là nền tảng học tập dựa trên thuật toán Lặp lại ngắt quãng (Spaced Repetition System — SRS) chuẩn Anki trên trình duyệt, kết hợp dữ liệu đa dạng bộ thẻ (ngoại ngữ, ngữ pháp, bộ đề trắc nghiệm GPLX), chế độ ôn tập `Quiz` tương tác và **Mạng tri thức ngữ nghĩa** (Knowledge Network). Toàn bộ dữ liệu được cô lập chặt chẽ theo từng tài khoản người dùng (`user_id`).

---

## 2. Kiến trúc Docker & Các thành phần

```
Client (Trình duyệt Desktop / Mobile)
        │ HTTP / HTTPS
        ▼
[ Reverse Proxy Gateway (Caddy 2 — memora_gateway) ]
  ├── /api/* , /media/* ──► [ Backend FastAPI (memora_backend) ]
  └── /* (SPA History)  ──► [ Frontend Nginx + Vue 3 (memora_frontend) ]
                                        │
        ┌───────────────────────────────┴──────────────────────────────┐
        ▼                                                              ▼
[ PostgreSQL 16 + pgvector (memora_postgres) ]             [ Volumes Bền vững ]
  - users, decks, deck_configs, daily_deck_progress          - postgres_data
  - notetypes, notes, cards, revlogs                         - media_storage (ảnh)
  - game_sessions, card_embeddings, card_relations           - model_cache (BGE-M3)
```

---

## 3. Các phân hệ cốt lõi

### A. Tầng Xác thực & Cô lập Đa tài khoản
- Đăng ký và đăng nhập bằng **Tên tài khoản (`username`) + Mật khẩu (`password`)**, băm bằng PBKDF2-HMAC-SHA256 (`260.000` vòng lặp + salt ngẫu nhiên 16 byte).
- JWT (`access_token` và `refresh_token`) gắn `sub` (`user.id`). Mọi truy vấn dữ liệu (`decks`, `cards`, `notes`, `notetypes`, `revlogs`, `daily_deck_progress`, `game_sessions`, `media`) đều lọc bắt buộc theo `user_id` từ JWT.
- Tài nguyên media được lưu cách ly theo thư mục `/media/{user_id}/{filename}`.

### B. Lõi Anki Tương thích Đa định dạng (`app/anki_core`)
- **Bộ nhập `.apkg` / `.colpkg`**: Đọc được cả định dạng cổ điển (`collection.anki2`, `collection.anki21`) và định dạng Anki Schema v18+ (`collection.anki21b` nén zstd + Protobuf cho `notetypes.config`, `templates.config`, ánh xạ `media`).
- **Xử lý media & làm sạch nội dung**: Hệ thống giữ nguyên hình ảnh và CSS chuẩn Anki, tự động bỏ qua các tệp âm thanh khi giải nén và loại bỏ thẻ `[sound:...]` ở tầng import, template renderer, trình duyệt thẻ và quiz để đảm bảo không phát âm thanh ngoài ý muốn.
- **Lập lịch kép (`FSRS-5` & `SM-2`)**:
  - Hỗ trợ thuật toán FSRS-5 mặc định (`users.preferred_scheduler = "fsrs"`) và SM-2 truyền thống.
  - Cấu hình riêng từng bộ thẻ qua `DeckConfig` (`new_per_day`, `reviews_per_day`, `fsrs_enabled`, `desired_retention`) hoặc đồng bộ toàn bộ từ trang Hồ sơ / thanh điều hướng.
  - Tiến độ bổ sung hàng ngày (`+N` thẻ mới) và thời gian học (`study_time_ms`) được lưu bền vững trong bảng `daily_deck_progress` theo mốc ngày học Anki (`04:00 UTC+7`).

### C. Bộ sinh thẻ & Trắc nghiệm Linh động (`StudyService`, `GameService`, `cards.py`)
- Không gán cứng tên trường: đọc `NotetypeField` theo đúng thứ tự (`ord`) của từng loại thẻ.
- **Tự động nhận diện đề trắc nghiệm bản địa (Native MCQ)**: Nhận diện cấu trúc câu hỏi có sẵn lựa chọn A/B/C/D và đáp án đúng (như bộ đề GPLX hạng A1, B2) để hiển thị nút bấm A/B/C/D trực tiếp trong cả chế độ Học tập và Quiz.
- **Tính điểm XP có trọng số**: Kết hợp điểm cơ bản (`10`), độ khó thẻ (dựa trên `lapses` / `factor` / `queue`), tốc độ phản hồi, hệ số chế độ chơi và chuỗi combo.

### D. Mạng tri thức Ngữ nghĩa (`app/services/kn`)
- Sử dụng mô hình BGE-M3 trích xuất vector 1024 chiều lưu trên PostgreSQL (`pgvector`), tìm láng giềng gần nhất (KNN) theo ngưỡng tương đồng ngữ nghĩa.
- Gom cụm bằng thuật toán **Weighted Label Propagation** trong không gian đồ thị (`compute_clusters`) thay vì thành phần liên thông đơn giản, giúp chia cụm ý nghĩa rõ ràng ngay cả trên các bộ thẻ có mật độ liên kết cao.
- Giao diện đồ thị Force-Directed sử dụng tọa độ khởi tạo theo cụm (`cluster-seeded layout`), lực đẩy rộng (`nodeRepulsion: 240000`), đường nối tinh gọn và nổi bật vùng lân cận khi di chuột/chọn thẻ.
