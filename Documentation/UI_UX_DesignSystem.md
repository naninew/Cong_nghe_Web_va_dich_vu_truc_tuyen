# Hệ thống Thiết kế Giao diện & Trải nghiệm — Memora

## 1. Nguyên tắc Ngôn ngữ & Trải nghiệm

- **Thuần tiếng Việt rõ ràng**: Toàn bộ giao diện người dùng (thanh điều hướng, tiêu đề, nút bấm, nhãn trạng thái, thông báo lỗi, biểu đồ, nút đánh giá SRS) sử dụng tiếng Việt nhất quán, không pha trộn song ngữ kiểu mở ngoặc tiếng Anh. Chỉ giữ nguyên các thuật ngữ chuyên ngành hoặc tên riêng phổ biến như `Memora`, `Anki`, `FSRS-5`, `SM-2`, `Quiz`, `XP`.
- **Không phụ thuộc âm thanh**: Toàn bộ nút phát âm thanh / đọc tự động đã được lược bỏ khỏi màn hình Học tập và Quiz để đảm bảo trải nghiệm yên tĩnh và đồng nhất cho mọi loại bộ thẻ (ngoại ngữ, trắc nghiệm lý thuyết, hình ảnh).

---

## 2. Hệ thống Màu sắc & Bảng màu Chủ đạo

| Vai trò | Mã màu / Token | Ứng dụng |
| :--- | :--- | :--- |
| **Chủ đạo (Primary)** | Indigo (`#4F46E5`) | Nút hành động chính, mục đang chọn, điểm nhấn biểu đồ |
| **Thẻ Mới (New)** | Sky Blue (`#0284C7` / `#38BDF8`) | Chỉ số thẻ mới trong bộ đếm và biểu đồ phân bố |
| **Đang học (Learning)** | Amber (`#D97706` / `#F59E0B`) | Thẻ trong bước học ngắn hạn |
| **Cần ôn / Thành thạo** | Emerald (`#059669` / `#10B981`) | Thẻ ôn tập, tỷ lệ duy trì, câu trả lời đúng |
| **Học lại / Quên** | Rose (`#E11D48` / `#F43F5E`) | Nút `Quên`, thẻ yếu (`lapses`), cảnh báo |

---

## 3. Các thành phần Tương tác Cốt lõi

### A. Trang Đăng nhập & Đăng ký (`LoginView.vue`)
- Giao diện chia 2 cột trên màn hình rộng (Giới thiệu Memora & Form xác thực).
- Chuyển đổi tab trực tiếp giữa **Đăng nhập** (`username` + `password`) và **Tạo tài khoản mới** (`display_name`, `username`, `password`, `xác nhận mật khẩu`, `email` tùy chọn).
- Không hiển thị nút đăng nhập Google OAuth hay đăng nhập nhanh.

### B. Thanh điều hướng & Hồ sơ (`AppSidebar.vue`, `ProfileView.vue`)
- **Đồng bộ Thuật toán SRS**: Nút chuyển `FSRS-5` / `SM-2` ở Sidebar đồng bộ hai chiều với cấu hình `preferred_scheduler` trong `ProfileView` và API `PUT /api/v1/auth/me` (có tùy chọn áp dụng ngay cho mọi bộ thẻ).
- **Hồ sơ cá nhân**: Chỉnh sửa tên hiển thị, email, mục tiêu thẻ/ngày, đổi mật khẩu (`POST /api/v1/auth/change-password`) và chọn bộ lập lịch mặc định.

### C. Màn hình Học tập (`StudyView.vue`)
- **Cử chỉ Vuốt 4 hướng mượt mà (Inertial 4-Way Swipe)**:
  - Sử dụng Pointer Events (`setPointerCapture`, `touch-action: none`, tắt CSS `transition` trong lúc kéo) giúp thẻ bám sát con trỏ chuột/ngón tay trên cả Desktop và Mobile không bị giật hay rớt khung hình.
  - Ngưỡng kích hoạt `>= 85px`: Vuốt Trái = `Quên`, Vuốt Xuống = `Khó`, Vuốt Phải = `Tốt`, Vuốt Lên = `Dễ`.
- **Nút Đánh giá & Phím tắt**:
  - `1` = `Quên`, `2` = `Khó`, `3` = `Tốt`, `4` = `Dễ`, `Space` = Lật thẻ.
- **Hiển thị Linh động Đa định dạng**:
  - Hỗ trợ thẻ chuẩn (`clean_data.card_format === "standard"`), thẻ có HTML/CSS bản địa từ Anki (nút bật/tắt `Hiển thị bản gốc`), và thẻ Trắc nghiệm bản địa (`mcq`) cho phép chọn đáp án A/B/C/D trước khi lật mặt sau xem giải thích.
- **Học thêm `+10` & Trạng thái Hoàn thành**:
  - Khi hết hạn mức ngày nhưng kho vẫn còn thẻ mới (`raw_new_available > 0`), hiển thị nút `Học thêm +10 thẻ mới` gọi `POST /api/v1/study/custom-increase` lưu bền vững vào DB.

### D. Thư viện & Cấu hình Bộ thẻ (`LibraryView.vue`, `DeckTreeItem.vue`, `DeckOptionsModal.vue`)
- Hiển thị cây bộ thẻ phân cấp có thanh tiến độ mục tiêu ngày (`new_done_today / new_limit`), nút mở `DeckOptionsModal` để chỉnh riêng `Thẻ mới mỗi ngày`, `Ôn tập mỗi ngày`, bật/tắt `FSRS-5`, và `Tỷ lệ ghi nhớ mục tiêu` cho từng bộ thẻ.

### E. Trình duyệt thẻ Động (`CardBrowserView.vue`)
- Tự động đọc cấu trúc `field_order` của các bộ thẻ đang lọc để sinh cột hiển thị linh hoạt (trích xuất từ trường thực tế thay vì gán cứng Kanji/Ý nghĩa).
- Cho phép xem chi tiết toàn bộ các trường (`field_previews`), chỉnh sửa nội dung, gắn cờ, và tạm ngưng/kích hoạt thẻ.

### F. Trò chơi Trắc nghiệm `Quiz` (`QuizGameView.vue`, `QuizResultView.vue`)
- **Khóa nháy đỏ ngoài ý muốn**: Dùng trạng thái `isSubmittingChoice` để vô hiệu hóa các nút khác và phân biệt rõ trạng thái chờ chấm điểm với kết quả đúng/sai sau khi server phản hồi.
- Cho phép chọn bộ thẻ, chế độ (`Kinh điển`, `Tốc độ`, `Sinh tồn`, `Thẻ hay quên`), hướng hỏi/trả lời hoặc chọn trường tùy biến, hiển thị chi tiết công thức cộng **XP có trọng số**.

### G. Thống kê & Mạng tri thức (`DeckStatsView.vue`, `AnalyticsView.vue`, `KnowledgeGraph.vue`)
- **Biểu đồ Donut phân bố thẻ** dùng hình học SVG chính xác (`r=38`, `CIRCUMFERENCE = 2 * Math.PI * 38 ≈ 238.76`) với 4 trạng thái tách biệt (`Thẻ mới`, `Đang học`, `Ôn tập`, `Học lại`).
- **Biểu đồ cột 14 ngày** hiển thị đúng 2 cột thành công/quên mỗi ngày kèm tooltip.
- **Đồ thị Mạng tri thức (`Cytoscape.js`)**: Bố cục cụm tách bạch (`cluster-seeded`), tùy chỉnh thanh công cụ (thu gọn/phóng to, vừa màn hình, bật/tắt nhãn), tự làm nổi bật các nút lân cận bậc 1 khi chọn hoặc di chuột.
