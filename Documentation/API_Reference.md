# Tài liệu Tham chiếu API — Memora (Anki Web Platform)

Base URL: `/api/v1`  
Định dạng: JSON qua HTTPS/HTTP. Các endpoint bảo mật yêu cầu header:
`Authorization: Bearer <access_token>`

---

## 1. Xác thực & Hồ sơ người dùng (`/auth`)

Hệ thống sử dụng **Username + Password** kết hợp PBKDF2-HMAC-SHA256 (`260.000` vòng lặp) và JWT (`access_token`, `refresh_token`). Không sử dụng Google OAuth hay tài khoản khách.

### `POST /api/v1/auth/register`
Đăng ký tài khoản mới và cấp cặp token đăng nhập ngay lập tức.

*Request Body:*
```json
{
  "username": "hocvien1",
  "password": "StrongPassword123!",
  "display_name": "Học viên 1",
  "email": "hocvien1@example.com",
  "preferred_scheduler": "fsrs"
}
```
*Ghi chú:* `email` là tùy chọn (`null` hợp lệ). `preferred_scheduler` nhận `"fsrs"` (mặc định) hoặc `"sm2"`. Hệ thống tự tạo một `DeckConfig` mặc định gắn thuật toán tương ứng cho user mới.

*Response (`201 Created`):*
```json
{
  "access_token": "...",
  "refresh_token": "...",
  "token_type": "bearer",
  "user": {
    "id": "uuid",
    "username": "hocvien1",
    "email": "hocvien1@example.com",
    "display_name": "Học viên 1",
    "avatar_url": "...",
    "role": "user",
    "daily_goal": 50,
    "streak_days": 0,
    "xp": 0,
    "preferred_scheduler": "fsrs",
    "created_at": "2026-12-12T10:00:00"
  }
}
```

### `POST /api/v1/auth/login`
Đăng nhập bằng `username` (hoặc `email`) và `password`.

*Request Body:*
```json
{
  "username": "hocvien1",
  "password": "StrongPassword123!"
}
```
*Response (`200 OK`):* Trả về `TokenResponse` như trên. Trả về `401 Unauthorized` nếu sai thông tin.

### `POST /api/v1/auth/change-password`
Đổi mật khẩu cho tài khoản đang đăng nhập.
*Request Body:* `{"current_password": "...", "new_password": "..."}`
*Response (`200 OK`):* `{"success": true, "message": "Đổi mật khẩu thành công."}`

### `POST /api/v1/auth/refresh`
Gia hạn `access_token` từ `refresh_token`.
*Request Body:* `{"refresh_token": "..."}`
*Response (`200 OK`):* `{"access_token": "...", "token_type": "bearer"}`

### `GET /api/v1/auth/me`
Lấy thông tin hồ sơ của user hiện tại.

### `PUT /api/v1/auth/me`
Cập nhật tên hiển thị, email, ảnh đại diện, mục tiêu hàng ngày (`1–500`), hoặc thuật toán SRS ưa thích (`preferred_scheduler`: `"fsrs" | "sm2"`). Nếu `apply_scheduler_to_all_decks: true`, toàn bộ `DeckConfig` của user sẽ được đồng bộ theo `preferred_scheduler`.

---

## 2. Bộ thẻ & Cấu hình theo Bộ thẻ (`/decks`)

### `GET /api/v1/decks`
Trả về cây bộ thẻ phân cấp theo định dạng `Parent::Child` (chỉ thuộc về user hiện tại), kèm bộ đếm tuân thủ hạn mức hàng ngày và mục tiêu từng bộ thẻ:
```json
[
  {
    "id": 123456789,
    "name": "Tiếng Nhật Tổng Hợp::N3",
    "description": "...",
    "counts": { "new": 20, "learning": 5, "due": 12, "total": 850 },
    "raw_counts": { "new": 420, "learning": 5, "due": 12, "total": 850 },
    "daily_goal": {
      "new_done_today": 10,
      "new_limit": 20,
      "new_remaining": 10,
      "reviews_done_today": 14,
      "review_limit": 200,
      "review_remaining": 186,
      "fsrs_enabled": true
    },
    "children": []
  }
]
```

### `POST /api/v1/decks`
Tạo bộ thẻ mới (`name`, `description`, `config_id`).

### `GET /api/v1/decks/{deck_id}` | `PATCH /api/v1/decks/{deck_id}` | `DELETE /api/v1/decks/{deck_id}`
Xem chi tiết, đổi tên/mô tả hoặc xóa bộ thẻ thuộc sở hữu user.

### `GET /api/v1/decks/{deck_id}/config`
Lấy cấu hình SRS của bộ thẻ (`new_per_day`, `reviews_per_day`, `learning_steps`, `relearning_steps`, `graduating_interval`, `easy_interval`, `starting_ease`, `max_interval`, `leech_threshold`, `fsrs_enabled`, `desired_retention`, `fsrs_params`). Nếu bộ thẻ chưa có preset riêng, tự động kế thừa theo `user.preferred_scheduler`.

### `PUT /api/v1/decks/{deck_id}/config`
Cập nhật tùy chọn riêng cho bộ thẻ (ví dụ giới hạn thẻ mới/ngày, ôn tập/ngày, bật/tắt FSRS-5).

---

## 3. Học tập & Lặp lại ngắt quãng (`/study`)

### `GET /api/v1/study/queue`
*Query params:*
- `deck_id` (`int`, optional): Lọc theo bộ thẻ (bao gồm các bộ thẻ con).
- `filter_mode` (`"all" | "lapsed_only"`, default `"all"`): `"lapsed_only"` lọc các thẻ yếu (từng bấm `Quên`, có `lapses > 0`, gắn cờ đỏ `flags == 1` hoặc `factor < 2100`) và **chỉ học lại tối đa 1 lượt mỗi ngày học** nếu đã ôn thành công trong ngày hôm nay.
- `mode` (`"srs" | "knowledge"`, default `"srs"`): `"knowledge"` sắp xếp thứ tự thẻ Mới theo Mạng tri thức BGE-M3 mà không làm thay đổi lịch SRS.

*Response (`StudyQueueResponse`):*
Trả về `card` (`CardDetailResponse` kèm `rendered`, `clean_data` hỗ trợ cả `"standard"` và `"mcq"` cùng `extra_fields`), `remaining_counts` (`new`, `learning`, `due`), `raw_new_available`, và `next_intervals` (`again`, `hard`, `good`, `easy`).

### `POST /api/v1/study/answer`
*Request Body:*
```json
{
  "card_id": 1001,
  "rating": 3,
  "time_taken_ms": 4200
}
```
(`1=Quên`, `2=Khó`, `3=Tốt`, `4=Dễ`). Cập nhật trạng thái FSRS-5 hoặc SM-2, ghi bảng `revlog`, cộng thời gian học vào `daily_deck_progress.study_time_ms`, cập nhật chuỗi ngày học theo mốc 04:00 UTC+7 và cộng XP.

### `POST /api/v1/study/custom-increase`
*Request Body:* `{"deck_id": 123456789, "amount": 10}`
Cộng thêm bền vững vào `daily_deck_progress.extra_new_quota` trong PostgreSQL để người dùng học thêm thẻ mới khi đã đạt hạn mức ngày.

---

## 4. Trình duyệt thẻ & Quản lý thẻ (`/cards`)

### `GET /api/v1/cards/browse`
*Query params:* `deck_id`, `state` (`all | lapsed | due | learning | new | suspended`), `search` (hỗ trợ Unicode/tiếng Việt/Kanji và cú pháp Anki `deck:`, `tag:`, `is:due`, `is:new`, `is:suspended`, `flag:N`), `page`, `page_size`.
*Response:* Trả về danh sách thẻ động với `field_order` (tên trường thực tế của Notetype), `field_previews` (dict ánh xạ tên trường → nội dung đã làm sạch HTML/âm thanh), `notetype_name`, `tags`, `common_fields` để Frontend hiển thị bảng linh hoạt cho mọi định dạng thẻ (GPLX, Tiếng Nhật, Basic, Cloze...).

### `GET /api/v1/cards/{card_id}` | `PUT /api/v1/cards/{card_id}`
Xem chi tiết thẻ hoặc cập nhật nội dung `fields`, `tags`, gắn cờ `flags`, hoặc tạm ngưng `suspended`.

---

## 5. Nhập / Xuất dữ liệu Anki (`/import`, `/export`)

### `POST /api/v1/import/apkg`
Upload file `.apkg` / `.colpkg` (`multipart/form-data`, field `file`). Hỗ trợ Anki legacy (`collection.anki2`, `collection.anki21`) và Anki Schema v18+ (`collection.anki21b` nén zstd + Protobuf). Âm thanh `[sound:...]` được loại bỏ tự động khi nhập. Trả về `{"job_id": "...", "status": "processing"}`.

### `GET /api/v1/import/status/{job_id}`
Theo dõi tiến trình import (`progress_percent`, `total_cards`, `imported_cards`, `imported_decks`, `imported_notetypes`). Chỉ chủ sở hữu `job_id` mới được phép truy vấn.

### `GET /api/v1/export/apkg`
Xuất bộ thẻ (`deck_id` tùy chọn) ra file `.apkg` chuẩn Anki kèm trường, mẫu thẻ, thẻ học và hình ảnh đính kèm.

---

## 6. Trò chơi Trắc nghiệm (`Quiz`) (`/games`)

### `GET /api/v1/games/fields?deck_id=...`
Trả về danh sách tên các trường ghi chú thực tế có trong bộ thẻ để người dùng tự chọn cặp trường Hỏi / Trả lời / Gợi ý.

### `POST /api/v1/games/start`
*Request Body:*
```json
{
  "deck_id": 123,
  "total_questions": 10,
  "srs_sync": true,
  "mode": "classic",
  "direction": "front_to_back",
  "question_field": null,
  "answer_field": null,
  "hint_field": null
}
```
- `mode`: `"classic" | "speed_blitz" | "survival" | "lapsed_only"`.
- `direction`: `"front_to_back" | "back_to_front" | "custom"`.
- Tự động nhận diện bộ thẻ **MCQ bản địa** (ví dụ đề thi GPLX hạng A/B có sẵn các lựa chọn A/B/C/D và trường Đáp án) hoặc sinh 3 đáp án nhiễu từ các thẻ khác trong cùng bộ thẻ. Không phát hay đính kèm âm thanh.

### `POST /api/v1/games/answer`
Chấm điểm câu trả lời, tính **XP có trọng số** (`Cơ bản + Độ khó + Tốc độ + Hệ số chế độ + Chuỗi`), đồng bộ lịch SRS (nếu `srs_sync: true`) mà **không cộng trùng XP** vào `user.xp`, và trả về `xp_breakdown`.

### `POST /api/v1/games/finish`
Kết thúc phiên chơi, lưu `score`, `xp_earned`, `correct_count`, `duration_seconds` và trả về tổng kết.

---

## 7. Thống kê & Phân tích (`/stats`)

### `GET /api/v1/stats/overview`
Trả về thông số bảng điều khiển: thông tin người dùng (`streak_days`, `xp`, `preferred_scheduler`), mục tiêu hàng ngày (`completed`, `target`), `due_count`, `weak_cards_count`, `study_time_today_seconds`, phân bố thẻ (`total_cards`, `mature_cards`, `learning_cards`, `new_cards`), `retention_rate`, và mảng `daily_activity_14d` (14 ngày gần nhất theo mốc 04:00 UTC+7).

### `GET /api/v1/stats/deck/{deck_id}`
Trả về phân tích chi tiết của một bộ thẻ: tỷ lệ duy trì trí nhớ, phân bố 4 trạng thái tách biệt (`new`, `learning`, `review`, `relearning`) cộng thêm đếm phụ (`suspended`, `leeches`, `starred`), `daily_activity_14d`, và ma trận từ vựng/thẻ đã học theo 5 cấp độ khoảng thời gian (`tier_counts` & `cards`).

---

## 8. Mạng tri thức (`/knowledge-network`)

### `POST /api/v1/knowledge-network/decks/{deck_id}/build`
Khởi chạy job nền tính embedding BGE-M3, chỉ mục KNN và gom cụm cộng đồng (Weighted Label Propagation).

### `GET /api/v1/knowledge-network/jobs/{job_id}`
Kiểm tra trạng thái tiến trình xây dựng đồ thị tri thức.

### `GET /api/v1/knowledge-network/decks/{deck_id}/graph`
Trả về danh sách `nodes` (kèm cấp độ thành thạo và cụm `cluster_id`), `edges` (`similarity`), và thông tin các cụm `clusters`.

### `GET /api/v1/knowledge-network/decks/{deck_id}/analysis`
Trả về phân tích cụm tri thức, thẻ rời rạc (`isolated_cards`) và thẻ kết nối cao nhưng chưa thành thạo.

### `GET /api/v1/knowledge-network/decks/{deck_id}/eligibility`
Kiểm tra mức độ phù hợp của bộ thẻ với embedding văn bản thuần (cảnh báo nếu thẻ phụ thuộc nhiều vào hình ảnh).
