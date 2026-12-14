<div align="center">
  <img src="./frontend/public/memora-icon.png" alt="Memora Logo" width="80" />
  <h1>Memora</h1>
  <p>Nền tảng học flashcard lặp lại ngắt quãng tích hợp <strong>Mạng Tri Thức AI</strong>, chuẩn Anki <code>.apkg</code> và kiến trúc cân bằng tải.</p>
  <p>
    <img src="https://img.shields.io/badge/Vue-3.5-4FC08D?style=flat-square&logo=vue.js&logoColor=white" alt="Vue 3.5" />
    <img src="https://img.shields.io/badge/TypeScript-5.5-3178C6?style=flat-square&logo=typescript&logoColor=white" alt="TypeScript 5.5" />
    <img src="https://img.shields.io/badge/FastAPI-0.115+-009688?style=flat-square&logo=fastapi&logoColor=white" alt="FastAPI" />
    <img src="https://img.shields.io/badge/PostgreSQL_16-pgvector-4169E1?style=flat-square&logo=postgresql&logoColor=white" alt="PostgreSQL pgvector" />
    <img src="https://img.shields.io/badge/Redis-7-DC382D?style=flat-square&logo=redis&logoColor=white" alt="Redis 7" />
    <img src="https://img.shields.io/badge/AI-BAAI%2Fbge--m3-6366F1?style=flat-square" alt="BAAI/bge-m3" />
    <img src="https://img.shields.io/badge/Nginx-Load_Balancer-009639?style=flat-square&logo=nginx&logoColor=white" alt="Nginx" />
  </p>
</div>

---

## Giao diện Ứng dụng

### Trang chủ & Mục tiêu Học tập
![Trang chủ Memora](./Documentation/screenshots/01-dashboard.png)

### Mạng Tri Thức AI
<table>
  <tr>
    <td width="50%">
      <strong>Danh sách Mạng AI</strong><br/>
      <img src="./Documentation/screenshots/02-knowledge-hub.png" alt="Danh sách Mạng AI" />
    </td>
    <td width="50%">
      <strong>Đồ thị Cụm chủ đề &amp; Thẻ lật 3D</strong><br/>
      <img src="./Documentation/screenshots/03-knowledge-graph.png" alt="Đồ thị Mạng tri thức AI" />
    </td>
  </tr>
</table>

### Học Thẻ (FSRS-5 + AI) &amp; Quiz
<table>
  <tr>
    <td width="50%">
      <strong>Học thẻ nối tiếp theo Mạng AI</strong><br/>
      <img src="./Documentation/screenshots/04-study-fsrs.png" alt="Học thẻ FSRS và AI" />
    </td>
    <td width="50%">
      <strong>Quiz trắc nghiệm</strong><br/>
      <img src="./Documentation/screenshots/05-quiz.png" alt="Chế độ chơi Quiz" />
    </td>
  </tr>
</table>

### Thống kê Tiến độ &amp; Mobile Responsive
<table>
  <tr>
    <td width="68%" valign="top">
      <strong>Tiến độ học tập</strong><br/>
      <img src="./Documentation/screenshots/06-analytics.png" alt="Tiến độ học tập" />
    </td>
    <td width="32%" valign="top">
      <strong>Mobile (430×932)</strong><br/>
      <img src="./Documentation/screenshots/07-mobile-responsive.png" alt="Giao diện Mobile Responsive" />
    </td>
  </tr>
</table>

---

## Công nghệ & Tính năng Nổi bật

- **Mạng Tri Thức AI (`BAAI/bge-m3` + `pgvector`):**
  - Nhúng nội dung thẻ thành vector `1024` chiều và tìm kiếm láng giềng gần nhất bằng **pgvector** Cosine KNN.
  - Tính độ tương đồng kết hợp (`0.70 × ngữ nghĩa BGE-M3 + 0.30 × mặt chữ & Kanji`, ngưỡng `0.64`) để liên kết các từ vựng, Kanji, mẫu ngữ pháp gần nhau.
  - Tự động gom cụm chủ đề bằng **Weighted Label Propagation** (tối đa `18` thẻ/cụm, đặt tên theo thẻ trung tâm) và gợi ý lộ trình học thẻ mới nối tiếp.
- **Lặp lại ngắt quãng kép (`FSRS-5` & `SM-2`):** Tùy chọn thuật toán theo tài khoản, hỗ trợ mục tiêu ngày theo từng bộ thẻ, ôn thẻ yếu và nhập/xuất tệp Anki `.apkg`.
- **Quiz & Thống kê:** Trắc nghiệm 4 đáp án có đồng bộ kết quả về SRS, biểu đồ hoạt động 14 ngày và tỷ lệ nhớ 30 ngày.
- **Cân bằng tải & Chịu tải:** Nginx điều phối `least_conn` giữa 2 replica FastAPI (`backend_1`, `backend_2`), rate-limit, failover tự động và Redis 7 dùng chung cache/job.

```mermaid
flowchart LR
    User["Trình duyệt / Mobile"] --> Nginx["Nginx Gateway (least_conn + Rate Limit)"]
    Nginx --> FE["Frontend (Vue 3)"]
    Nginx --> BE1["Backend 1 (FastAPI + BGE-M3)"]
    Nginx --> BE2["Backend 2 (FastAPI + BGE-M3)"]
    BE1 <--> PG[("PostgreSQL 16 + pgvector")]
    BE2 <--> PG
    BE1 <--> RD[("Redis 7")]
    BE2 <--> RD
```

---

## Cài đặt & Chạy Nhanh

```bash
git clone https://github.com/naninew/Cong_nghe_Web_va_dich_vu_truc_tuyen.git
cd Cong_nghe_Web_va_dich_vu_truc_tuyen
cp .env.example .env
docker compose up -d --build
```

Truy cập `http://localhost` (hệ thống tự động khởi tạo sẵn dữ liệu và tài khoản mẫu ở lần chạy đầu):

| Tài khoản | Mật khẩu | Thuật toán | Bộ thẻ |
|---|---|---|---|
| `hocvien1` | `Memora@123` | FSRS-5 | Tiếng Nhật JLPT N1–N5 & Chuyên ngành |
| `hocvien2` | `Memora@123` | SM-2 | 600 câu GPLX B2 & 250 câu GPLX A/A1 |
| `hocvien3` | `Memora@123` | FSRS-5 | Tiếng Anh Giao tiếp |

---

## Kiểm thử & Cấu trúc

```bash
# Kiểm thử Backend (75 tests)
docker exec memora_backend_1 pytest -o asyncio_mode=auto -q

# Kiểm tra TypeScript & build Frontend
docker compose build frontend
```

```text
.
├── backend/       # FastAPI, Anki Core (FSRS-5/SM-2, .apkg), BGE-M3 & pgvector
├── frontend/      # Vue 3.5, TypeScript, Tailwind CSS, Cytoscape.js
├── nginx/         # Nginx Gateway (Load Balancing, Rate Limit, SSL)
└── docker-compose.yml
```
