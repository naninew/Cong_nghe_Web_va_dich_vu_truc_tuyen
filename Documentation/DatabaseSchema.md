# Thiết Kế Cơ Sở Dữ Liệu PostgreSQL (Database Schema & Architecture)

## 1. Giới thiệu
Cơ sở dữ liệu của dự án sử dụng **PostgreSQL 16 tích hợp extension `pgvector`** (`pgvector/pgvector:pg16` trong Docker; khi chạy pytest cục bộ tự động fallback sang SQLite + NumPy). Kiến trúc được thiết kế theo hướng **Multi-tenant Logical Isolation** (Phân tách logic đa người dùng), đảm bảo mỗi tài khoản chỉ truy cập được dữ liệu thuộc `user_id` của chính mình.

---

## 2. Sơ đồ quan hệ thực thể (Entity-Relationship Diagram)

```mermaid
erDiagram
    users ||--o{ deck_configs : "owns"
    users ||--o{ daily_deck_progress : "tracks"
    users ||--o{ decks : "owns"
    users ||--o{ notetypes : "owns"
    users ||--o{ notes : "creates"
    users ||--o{ cards : "studies"
    users ||--o{ revlogs : "logs"
    users ||--o{ game_sessions : "plays"
    users ||--o{ knowledge_networks : "builds"

    deck_configs ||--o{ decks : "configures"
    decks ||--o{ cards : "contains"
    decks ||--o{ knowledge_networks : "maps"
    decks ||--o{ knowledge_edges : "scopes"

    notetypes ||--o{ notetype_fields : "has"
    notetypes ||--o{ notetype_templates : "has"
    notetypes ||--o{ notes : "defines"

    notes ||--o{ cards : "generates"
    cards ||--o{ revlogs : "tracks"
    cards ||--o| card_embeddings : "embeds"

    game_sessions ||--o{ game_session_answers : "includes"
    cards ||--o{ game_session_answers : "answers"
```

---

## 3. Đặc tả chi tiết các bảng CSDL

### 3.1. Bảng `users`
Lưu trữ thông tin tài khoản nội bộ (`username` + `password_hash`), tùy chọn thuật toán SRS mặc định, mục tiêu ngày, XP và Streak.

| Tên Cột | Kiểu Dữ Liệu | Ràng Buộc | Mô Tả |
| :--- | :--- | :--- | :--- |
| `id` | VARCHAR(36) | PRIMARY KEY (UUID) | Định danh duy nhất người dùng |
| `username` | VARCHAR(64) | UNIQUE, INDEX | Tên đăng nhập tài khoản (3–32 ký tự, chữ thường) |
| `email` | VARCHAR(255) | UNIQUE, NULLABLE | Email tùy chọn của người dùng |
| `password_hash` | VARCHAR(255) | NULLABLE | Chuỗi hash PBKDF2-HMAC-SHA256 |
| `display_name` | VARCHAR(255) | NOT NULL | Tên hiển thị |
| `avatar_url` | VARCHAR(1024) | NULLABLE | Đường dẫn ảnh đại diện |
| `role` | VARCHAR(50) | NOT NULL, DEFAULT `'user'` | Vai trò hệ thống |
| `xp` | INTEGER | NOT NULL, DEFAULT `0` | Tổng điểm kinh nghiệm tích lũy |
| `streak_days` | INTEGER | NOT NULL, DEFAULT `0` | Số ngày học liên tục |
| `daily_goal` | INTEGER | NOT NULL, DEFAULT `50` | Mục tiêu tổng lượt ôn/ngày trên toàn hệ thống |
| `preferred_scheduler` | VARCHAR(16) | NOT NULL, DEFAULT `'fsrs'` | Thuật toán mặc định (`'fsrs'` hoặc `'sm2'`) |
| `last_study_date` | DATE | NULLABLE | Ngày học gần nhất theo rollover 04:00 |
| `created_at` / `updated_at` | TIMESTAMP | NOT NULL | Thời điểm tạo và cập nhật |

---

### 3.2. Bảng `deck_configs`
Lưu trữ cấu hình mục tiêu ngày và tham số thuật toán SRS riêng cho từng bộ thẻ (hoặc bộ cấu hình dùng chung).

| Tên Cột | Kiểu Dữ Liệu | Ràng Buộc | Mô Tả |
| :--- | :--- | :--- | :--- |
| `id` | SERIAL | PRIMARY KEY | Định danh cấu hình |
| `user_id` | VARCHAR(36) | FK -> users.id (CASCADE) | Chủ sở hữu |
| `name` | VARCHAR(255) | NOT NULL | Tên cấu hình |
| `new_per_day` | INTEGER | NOT NULL, DEFAULT `20` | Hạn mức thẻ mới mỗi ngày |
| `reviews_per_day` | INTEGER | NOT NULL, DEFAULT `200` | Hạn mức thẻ ôn tập mỗi ngày |
| `learning_steps` | JSON | NOT NULL, DEFAULT `[1.0, 10.0]` | Các bước học (phút) |
| `relearning_steps` | JSON | NOT NULL, DEFAULT `[10.0]` | Các bước học lại (phút) |
| `graduating_interval` | INTEGER | NOT NULL, DEFAULT `1` | Khoảng cách tốt nghiệp (ngày) |
| `easy_interval` | INTEGER | NOT NULL, DEFAULT `4` | Khoảng cách khi bấm Dễ (ngày) |
| `starting_ease` | INTEGER | NOT NULL, DEFAULT `2500` | Độ dễ khởi điểm (250%) |
| `fsrs_enabled` | BOOLEAN | NOT NULL, DEFAULT `TRUE` | `TRUE` = FSRS-5, `FALSE` = Anki SM-2 |
| `fsrs_params` | JSON | NULLABLE | 19 trọng số FSRS-5 |
| `desired_retention` | FLOAT | NOT NULL, DEFAULT `0.90` | Tỷ lệ ghi nhớ mục tiêu FSRS |
| `leech_threshold` | INTEGER | NOT NULL, DEFAULT `8` | Ngưỡng gắn nhãn hay quên |
| `leech_action` | VARCHAR(20) | NOT NULL, DEFAULT `'tag'` | Hành vi xử lý (`'tag'` / `'suspend'`) |

---

### 3.3. Bảng `daily_deck_progress` *(Mới)*
Lưu trữ bền vững trong DB hạn mức học thêm trong ngày (`Học thêm +10 thẻ mới`) và thời gian học thực tế theo từng bộ thẻ, đảm bảo không bị mất khi khởi động lại server.

| Tên Cột | Kiểu Dữ Liệu | Ràng Buộc | Mô Tả |
| :--- | :--- | :--- | :--- |
| `id` | SERIAL | PRIMARY KEY | Định danh bản ghi |
| `user_id` | VARCHAR(36) | FK -> users.id (CASCADE) | Chủ sở hữu |
| `deck_id` | BIGINT | NOT NULL, DEFAULT `0` | ID bộ thẻ (`0` = học toàn thư viện) |
| `day_num` | INTEGER | NOT NULL | Số thứ tự ngày học theo rollover 04:00 (UTC+7) |
| `extra_new_quota` | INTEGER | NOT NULL, DEFAULT `0` | Số thẻ mới cộng thêm trong ngày |
| `extra_review_quota` | INTEGER | NOT NULL, DEFAULT `0` | Số lượt ôn cộng thêm trong ngày |
| `study_time_ms` | BIGINT | NOT NULL, DEFAULT `0` | Tổng thời gian học thực tế trong ngày (ms) |
| `updated_at` | TIMESTAMP | NOT NULL | Thời điểm cập nhật |
| **Unique** | — | `UNIQUE (user_id, deck_id, day_num)` | Mỗi user/deck/ngày chỉ có 1 bản ghi |

---

### 3.4. Các bảng cốt lõi Anki: `decks`, `notetypes`, `notetype_fields`, `notetype_templates`, `notes`, `cards`, `revlogs`
- **`decks`**: `id`, `user_id`, `config_id`, `name` (phân cấp bằng `::`), `description`, `is_collapsed`.
- **`notetypes`, `notetype_fields`, `notetype_templates`**: Lưu trữ linh hoạt mọi mẫu thẻ từ `.apkg` (Từ vựng, Kanji, Ngữ pháp, Trắc nghiệm MCQ, Cloze, Basic...).
- **`notes`**: Lưu `fields` (JSON array theo đúng `ord` của `notetype_fields`) và `tags` (JSON array).
- **`cards`**: Lưu trạng thái SRS (`type`, `queue`, `due`, `ivl`, `factor`, `reps`, `lapses`, `left`, `flags`, `fsrs_stability`, `fsrs_difficulty`), index `idx_cards_study_queue (user_id, deck_id, queue, due)`.
- **`revlogs`**: Lưu lịch sử ôn tập (`rating`, `new_ivl`, `last_ivl`, `factor`, `time_taken_ms`, `review_type`, `created_at`).

---

### 3.5. Các bảng Game & Mạng Tri Thức
- **`game_sessions` & `game_session_answers`**: Lưu lịch sử ván Quiz (`score`, `xp_earned`, `correct_count`, `duration_seconds`) và từng câu trả lời.
- **`card_embeddings`**: Lưu vector ngữ nghĩa 1024 chiều (`Vector(1024)` trên PostgreSQL + index HNSW `idx_card_embeddings_hnsw`, fallback `embedding_json` trên SQLite), `content_hash`, `model`.
- **`knowledge_edges`**: Lưu cạnh liên kết giữa hai thẻ thuộc một mạng của một bộ thẻ (`UNIQUE (deck_id, source_card_id, target_card_id)`).
- **`knowledge_networks`**: Đánh dấu bộ thẻ nào đã được dựng Mạng tri thức (`UNIQUE (user_id, deck_id)`), kèm thống kê `card_count`, `edge_count`, `built_at`.
