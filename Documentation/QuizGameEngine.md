# Thiết Kế Động Cơ Game Học Tập (Quiz Game Engine)

## 1. Mục tiêu và Ý tưởng cốt lõi
Module Quiz Game giúp ôn tập chủ động qua 4 lựa chọn phản xạ nhanh, hỗ trợ linh hoạt cả:
1. **Bộ thẻ ghi nhớ tiêu chuẩn** (Từ vựng, Hán tự, Ngữ pháp, Basic): tự động chọn 3 phương án gây nhiễu hợp lý từ các thẻ khác trong cùng bộ thẻ, hỗ trợ đảo chiều câu hỏi và tùy chọn trường bất kỳ.
2. **Bộ đề trắc nghiệm gốc (Native MCQ)** (ví dụ `600 câu GPLX B2`, `250 câu GPLX hạng A, A1`): tự động nhận diện các trường câu hỏi, phương án `A/B/C/D`, đáp án đúng, giải thích và hình ảnh minh họa đi kèm mà không trộn nhầm đáp án từ câu khác.

> [!IMPORTANT]
> **Quy tắc đồng bộ SRS 2 chiều (tùy chọn bật/tắt):**
> - Khi bật `srs_sync = true`: trả lời ĐÚNG ghi nhận mức **Tốt (Good)**, trả lời SAI ghi nhận **Quên (Again)** và đưa thẻ vào danh sách **Thẻ yếu** để ôn lại.
> - Khi tắt `srs_sync = false`: luyện tập tự do không làm thay đổi lịch ôn tập thẻ, vẫn tích lũy XP và điểm số ván chơi.
> - **Âm thanh bị tắt hoàn toàn trên toàn hệ thống** để đảm bảo trải nghiệm nhất quán, không xuất hiện nút âm thanh hỏng với các bộ `.apkg` thiếu file audio.

---

## 2. Luồng hoạt động và Sửa lỗi hiển thị trạng thái chọn

```mermaid
flowchart TD
    Lobby["1. Cấu hình sảnh chờ (Bộ thẻ, Chế độ, Chiều hỏi đáp, Số câu)"] --> StartAPI["POST /api/v1/games/start"]
    StartAPI --> CheckFormat{"Thẻ thuộc mẫu MCQ gốc?"}
    CheckFormat -->|Có| NativeMCQ["Giữ nguyên các phương án A/B/C/D + ảnh + giải thích của câu"]
    CheckFormat -->|Không| GenDistract["Chọn ngẫu nhiên 3 phương án nhiễu cùng bộ thẻ"]
    NativeMCQ --> RenderQ["2. Hiển thị câu hỏi & các phương án"]
    GenDistract --> RenderQ

    RenderQ --> ClickOpt["3. Người dùng chọn đáp án (Click / phím 1-4 / A-D)"]
    ClickOpt --> PendingState["Đặt isSubmittingChoice = true\n(Giữ viền xanh chờ phản hồi, KHÔNG đổi isAnswered sớm)"]
    PendingState --> AnswerAPI["POST /api/v1/games/answer"]
    AnswerAPI --> ApplyResult["Gán lastAnswerResult -> mới bật isAnswered = true\nĐúng = Xanh ngọc | Sai = Đỏ"]
    ApplyResult --> NextOrFinish{"Còn câu tiếp?"}
    NextOrFinish -->|Có| RenderQ
    NextOrFinish -->|Hết| FinishAPI["POST /api/v1/games/finish -> Bảng tổng kết"]
```

---

## 3. Hệ Thống Tính Điểm & Công Thức XP Có Trọng Số

Hệ thống tách bạch rõ ràng giữa **Điểm ván chơi (Points)** và **Điểm kinh nghiệm (XP cộng vào hồ sơ học viên)**:

1. **Điểm ván chơi (`points_earned`)**:
   $$\text{Points} = 100 + \max\left(0, \left\lfloor \frac{15000 - t_{\text{ms}}}{300} \right\rfloor\right)$$
   *(Tối đa 150 điểm/câu nếu trả lời tức thì, giảm dần tới 100 điểm khi qua 15 giây).*

2. **Điểm kinh nghiệm có trọng số (`xp_gained`)** (`compute_quiz_xp` trong `backend/app/services/game_service.py`):
   $$\text{XP} = \text{round}\big((\text{Base} + \text{DifficultyBonus} + \text{SpeedBonus}) \times \text{ModeMultiplier} + \text{ComboBonus}\big)$$
   - **`Base`**: `10 XP`.
   - **`DifficultyBonus`**:
     - `+8 XP` nếu thẻ yếu/hay quên (`lapses > 0` hoặc `factor < 2200`).
     - `+4 XP` nếu thẻ đang học/đang ôn (`queue in {1, 2, 3}`).
     - `+0 XP` nếu thẻ mới.
   - **`SpeedBonus`**: `+5 XP` (< 3 giây), `+3 XP` (< 6 giây), `+1 XP` (< 10 giây), `+0 XP` (>= 10 giây).
   - **`ModeMultiplier`**: `1.0` (*Cổ điển*), `1.2` (*Luyện thẻ yếu*), `1.25` (*Tốc độ 10 giây*), `1.3` (*Sinh tồn 3 mạng*).
   - **`ComboBonus`**: $\min(15, \text{combo} \times 2)$.
   - **Chống cộng trùng XP**: Khi `srs_sync = true`, `StudyService` cộng phần XP ôn tập cơ bản (`15 XP`), `GameService` chỉ cộng thêm phần chênh lệch `max(0, xp_gained - 15)` vào `user.xp`.

---

## 4. Các Chế Độ Chơi
1. **Cổ điển (`classic`, ×1.0 XP)**: Trắc nghiệm tiêu chuẩn theo bộ thẻ.
2. **Tốc độ 10 giây (`speed_blitz`, ×1.25 XP)**: Đếm ngược 10 giây mỗi câu, hết giờ tính là chưa trả lời đúng.
3. **Sinh tồn 3 mạng (`survival`, ×1.3 XP)**: Tối đa 3 lần trả lời sai trong một ván.
4. **Luyện thẻ yếu (`lapsed_only`, ×1.2 XP)**: Chỉ bốc các thẻ yếu (`lapses > 0`, thẻ gắn cờ, thẻ độ dễ thấp, hoặc từng trả lời Quên trong `revlogs`).
