# Đặc tả Kỹ thuật Lõi Anki (`app/anki_core`) — Memora

Tài liệu này mô tả chuẩn kỹ thuật xử lý tệp `.apkg`, định dạng thẻ đa dạng, bộ dựng mẫu (Template Renderer) và bộ lập lịch SRS (FSRS-5 & SM-2) trong **Memora**.

---

## 1. Hệ thống Nhập/Xuất `.apkg` (Legacy & Schema v18+)

Bộ phân tích `ApkgImporter` (`backend/app/anki_core/importer/apkg.py`) hỗ trợ giải mã hai thế hệ cơ sở dữ liệu Anki:

| Thành phần | Định dạng cũ (`collection.anki2` / `.anki21`) | Định dạng mới Schema v18+ (`collection.anki21b`) |
| :--- | :--- | :--- |
| **Nén SQLite** | SQLite không nén | Nén Zstandard (`zstd` magic `28 B5 2F FD`) |
| **Collation SQLite** | Tiêu chuẩn | Yêu cầu hàm `unicase` tùy biến trong Python SQLite |
| **Bảng `notetypes`** | JSON trong `col.models` | Bảng `notetypes` + `fields` + `templates` với blob Protobuf |
| **Cấu hình `templates`** | JSON trong `tmpls` | Giải mã Protobuf wire (`qfmt`, `afmt`, `name`) |
| **Cấu trúc Bộ thẻ** | Chuỗi phân cấp `::` trong `col.decks` | Phân tách ký tự `\x1f` → chuẩn hóa thành `Parent::Child` |
| **Ánh xạ `media`** | File JSON phẳng `{ "0": "img.jpg" }` | Payload Protobuf nén `zstd`, kèm giải nén `zstd` từng tệp media |

### Quy tắc Xử lý Âm thanh (Audio Stripping)
- Theo yêu cầu thiết kế hệ thống, **tính năng âm thanh trên thẻ đã được loại bỏ hoàn toàn**:
  - `ApkgImporter` bỏ qua các tệp âm thanh (`.mp3`, `.wav`, `.ogg`, `.m4a`, `.aac`, `.flac`, `.opus`, `.wma`) khi trích xuất media (tham số `skip_audio=True`).
  - `ImportService` sử dụng `strip_sound_tags` loại bỏ mọi thẻ `[sound:...]` khỏi `Note.fields` trước khi lưu vào PostgreSQL.
  - Hình ảnh (`<img>`, `.jpg`, `.png`, `.webp`, `.svg`, `.gif`) được giữ nguyên hoàn toàn và ánh xạ tới `/media/{user_id}/{filename}`.

---

## 2. Bộ dựng mẫu HTML (`template/renderer.py` & `template/filters.py`)

- Hỗ trợ đầy đủ cú pháp Anki:
  - Chèn trường động `{{FieldName}}`, điều kiện hiển thị `{{#Field}}...{{/Field}}`, phủ định `{{^Field}}...{{/Field}}`, `{{FrontSide}}`.
  - Hỗ trợ thẻ **Cloze Deletion** (`{{cloze:Text}}`, `{{c1::...::hint}}`), hộp gõ đáp án `{{type:Field}}`, gợi ý ẩn `{{hint:Field}}` sử dụng thuộc tính `data-hint-target` (không inline JS).
  - Hỗ trợ các bộ lọc tiếng Nhật (`{{furigana:Field}}`, `{{kanji:Field}}`, `{{kana:Field}}`) và `{{text:Field}}`.
  - `render_sound_tags()` quy chiếu về `strip_sound_tags()` để đảm bảo không tạo ra thẻ `<audio>` hay nút phát âm thanh nào.
- Chống XSS hai tầng:
  1. Backend loại bỏ `<script>`, thuộc tính `on*`, `javascript:` trước khi trả về.
  2. Frontend (`frontend/src/utils/ankiHtml.ts`) lọc qua **DOMPurify** và chuẩn hóa đường dẫn ảnh `/media/{user_id}/...` trước khi render.

---

## 3. Bộ lập lịch SRS: FSRS-5 & SM-2

### A. Quy ước Thời gian Ngày học & Đếm thẻ
- Ngày học Anki chuyển mốc lúc **04:00 sáng theo múi giờ địa phương (UTC+7)**.
- `due` đối với thẻ `queue = 1` (Learning) tính bằng Unix timestamp (giây); đối với thẻ `queue = 2` (Review) và `queue = 3` (Day-Learning) tính bằng số ngày tính từ Epoch học tập.
- **Hạn mức hàng ngày**:
  - `new_remaining = max(0, (config.new_per_day + daily_bonus) - new_done_today)`.
  - `review_remaining = max(0, config.reviews_per_day - reviews_done_today)`.
  - Cây bộ thẻ (`DeckService.get_user_decks_tree`) hiển thị đúng số thẻ học thực tế trong ngày (`counts`) và tổng kho thẻ gốc (`raw_counts`).

### B. FSRS-5 (Mặc định)
- Lưu trữ vector 19 tham số mặc định (có thể tùy chỉnh theo `DeckConfig.fsrs_params`) và `desired_retention` (mặc định `0.90`).
- Mỗi thẻ lưu `fsrs_stability`, `fsrs_difficulty`, `last_review_ts` để tính khoảng thời gian tối ưu cho 4 mức đánh giá:
  - `1 = Quên` (Again)
  - `2 = Khó` (Hard)
  - `3 = Tốt` (Good)
  - `4 = Dễ` (Easy)
- Chuyển đổi qua lại giữa SM-2 và FSRS-5 trên từng bộ thẻ hoặc toàn bộ hồ sơ luôn giữ nguyên toàn bộ lịch sử `reps`, `lapses`, `ivl`, `due`.

### C. Lọc Thẻ yếu (`lapsed_only`)
- Một thẻ được coi là thẻ yếu nếu thỏa mãn ít nhất một tiêu chí: `lapses > 0`, hoặc `flags == 1` (gắn cờ Đỏ), hoặc `factor < 2100`, hoặc từng có lần bấm `rating == 1` trong `revlog`.
- Trong phiên học `filter_mode=lapsed_only`, thẻ đã được ôn đạt trong ngày hôm nay sẽ không lặp lại vô hạn mà ẩn khỏi hàng đợi yếu của ngày đó.

---

## 4. Bộ tìm kiếm Truy vấn Anki (`search/query.py`)

Hỗ trợ tìm kiếm tự do có dấu tiếng Việt / Unicode (Kanji, Kana) lẫn toán tử Anki:
- `deck:TênBộThẻ`, `tag:Nhãn`, `flag:1`
- `is:due`, `is:new`, `is:learn`, `is:review`, `is:suspended`, `-is:suspended`
- Tìm kiếm JSON/Text không phụ thuộc phương ngữ SQL (`cast(Note.fields, Text)` và `cast(Note.tags, Text)` kèm khử escape Unicode `\uXXXX` để khớp cả SQLite lẫn PostgreSQL).
