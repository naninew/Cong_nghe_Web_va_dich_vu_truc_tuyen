<div align="center">
  <img src="./frontend/public/memora-icon.png" alt="Memora Logo" width="84" />
  <h1>Memora — Nền tảng Học Thẻ Ghi Nhớ Thông Minh &amp; Mạng Tri Thức AI</h1>
  <p>
    Ứng dụng học tập lặp lại ngắt quãng (Spaced Repetition) thế hệ mới hỗ trợ chuẩn tệp <code>.apkg</code> của Anki, tích hợp thuật toán <strong>FSRS-5</strong>, <strong>Mạng Tri Thức AI (BGE-M3 + pgvector)</strong> và kiến trúc đa bản sao cân bằng tải với <strong>Nginx + FastAPI + Redis</strong>.
  </p>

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

## Trải nghiệm Giao diện Thực tế

> Toàn bộ ảnh bên dưới được chụp trực tiếp từ hệ thống chạy bằng Docker Compose với tài khoản mẫu `@hocvien1`.

### 1. Trang chủ Tổng quan & Quản lý Mục tiêu Học tập
Hiển thị tiến độ mục tiêu trong ngày, chuỗi ngày học, tỷ lệ ghi nhớ 30 ngày, phân tách rành mạch thẻ cần ôn / thẻ mới theo từng bộ thẻ JLPT (`N1–N5`) và Tiếng Nhật Chuyên ngành.

![Trang chủ Memora](./Documentation/screenshots/01-dashboard.png)

### 2. Mạng Tri Thức AI — Danh sách Mạng & Đồ thị Cụm Ngữ nghĩa
Hệ thống quản lý độc lập từng mạng tri thức theo chuyên mục con (tách riêng Kanji, Từ vựng, Ngữ pháp), hỗ trợ thẻ lật 3D kiểm tra nhanh, **AI đề xuất học tiếp** theo độ tương đồng **BGE-M3** và **Phân tích cụm chủ đề** (tối đa 18 thẻ/cụm, ẩn nghĩa tiếng Việt trước khi lật thẻ).

<table>
  <tr>
    <td width="50%">
      <strong>Danh sách các Mạng AI đã xây dựng</strong><br/>
      <img src="./Documentation/screenshots/02-knowledge-hub.png" alt="Danh sách Mạng AI" />
    </td>
    <td width="50%">
      <strong>Đồ thị Cụm chủ đề &amp; Thẻ đang chọn</strong><br/>
      <img src="./Documentation/screenshots/03-knowledge-graph.png" alt="Đồ thị Mạng tri thức AI" />
    </td>
  </tr>
</table>

### 3. Học Thẻ Thông minh (FSRS-5 + AI nối tiếp) & Trò chơi Quiz
Chế độ học theo Mạng AI tự động dẫn dắt thẻ mới tiếp theo dựa trên thẻ đã học gần nhất, kết hợp thuật toán **FSRS-5** tính khoảng thời gian ôn tối ưu (`Quên / Khó / Tốt / Dễ`) và chế độ **Quiz** hỗ trợ đồng bộ kết quả về lịch ôn SRS.

<table>
  <tr>
    <td width="50%">
      <strong>Học Flashcard với gợi ý nối tiếp từ AI &amp; FSRS-5</strong><br/>
      <img src="./Documentation/screenshots/04-study-fsrs.png" alt="Học thẻ FSRS và AI" />
    </td>
    <td width="50%">
      <strong>Quiz trắc nghiệm sinh đáp án nhiễu thông minh</strong><br/>
      <img src="./Documentation/screenshots/05-quiz.png" alt="Chế độ chơi Quiz" />
    </td>
  </tr>
</table>

### 4. Thống kê Tiến độ & Giao diện Di động (Responsive Mobile)
Theo dõi biểu đồ lượt ôn 14 ngày gần nhất, tỷ lệ nhớ thực tế theo từng bộ thẻ, cùng giao diện mobile tối ưu cho màn hình dọc (thanh điều hướng đáy, bảng liên kết thu gọn không che đồ thị).

<table>
  <tr>
    <td width="68%" valign="top">
      <strong>Tiến độ học tập &amp; Thống kê chi tiết</strong><br/>
      <img src="./Documentation/screenshots/06-analytics.png" alt="Tiến độ học tập" />
    </td>
    <td width="32%" valign="top">
      <strong>Mobile Responsive (430×932)</strong><br/>
      <img src="./Documentation/screenshots/07-mobile-responsive.png" alt="Giao diện Mobile Responsive" />
    </td>
  </tr>
</table>

---

## Công nghệ Lõi & Trí tuệ Nhân tạo (AI)

### 1. Pipeline Xây dựng Mạng Tri Thức AI (`BAAI/bge-m3` + `pgvector`)
Thay vì chỉ học từng thẻ rời rạc theo thứ tự nhập liệu, Memora phân tích toàn bộ nội dung thẻ để dựng thành đồ thị tri thức ngữ nghĩa theo 5 bước trong [`graph_service.py`](./backend/app/services/kn/graph_service.py):

1. **Làm sạch & Biểu diễn văn bản (`EmbeddingService`):**
   - Trích xuất phần chữ sạch từ các trường thẻ (`term`, `meaning`, `examples`), loại bỏ thẻ HTML/audio/ảnh và tính `content_hash` để **nhúng tăng dần (incremental embedding)** — chỉ nhúng lại khi thẻ thay đổi nội dung.
2. **Vector Embedding 1024 chiều với `BAAI/bge-m3`:**
   - Sử dụng thư viện `FlagEmbedding` (`BAAI/bge-m3`, hỗ trợ đa ngôn ngữ Nhật – Việt – Anh rất tốt), lưu trữ trực tiếp vào cột `Vector(1024)` của **PostgreSQL + `pgvector`** (kèm cơ chế fallback dùng NumPy trên SQLite khi chạy unit test).
3. **Tính Độ tương đồng Kết hợp (Hybrid Weighted Similarity):**
   - Với mỗi thẻ, truy vấn `2 × KN_TOP_K` (`20`) láng giềng gần nhất theo khoảng cách Cosine trên `pgvector`, sau đó chấm lại điểm tổng hợp trong [`config.py`](./backend/app/core/config.py):
     ```text
     Hybrid Score = 0.70 × Ngữ nghĩa (BGE-M3 Cosine) + 0.30 × Mặt chữ & Kanji
     ```
   - Phần mặt chữ (`_lexical_term_similarity`) kết hợp **Jaccard chữ Kanji** (`0.55`) và **SequenceMatcher** (`0.45`), giúp các chữ cùng bộ thủ / cùng Kanji hoặc mẫu ngữ pháp gần nhau (`にしても` ↔ `なんにしても`) gắn kết chặt hơn và giữ tối đa **`10` cạnh mạnh nhất** đạt ngưỡng **`>= 0.64`**.
4. **Gom cụm Chủ đề & Tách Siêu cụm (`Weighted Label Propagation`):**
   - Thay vì gom thành phần liên thông (dễ dính cả bộ thẻ thành 1 khối lớn), hệ thống chạy **Weighted Label Propagation** tối đa 15 vòng lặp dựa trên trọng số cạnh, sau đó **tách các cụm lớn hơn `18` thẻ** bằng mở rộng tham lam theo nút trung tâm (greedy similarity expansion) và đặt tên cụm theo **nút hub có tổng trọng số nội cụm cao nhất**.
5. **Điều hướng Thứ tự Học mới (`KnowledgeStudyOrder`):**
   - Khi bật chế độ **Học theo mạng AI** (`mode=knowledge`), chỉ thứ tự **thẻ mới** được AI sắp xếp ưu tiên theo cạnh mạnh nhất nối từ những thẻ bạn đã học (`ai_reason`), còn các thẻ đến hạn/đang học vẫn tuân thủ tuyệt đối lịch ôn của FSRS-5/SM-2 để không phá vỡ trí nhớ dài hạn.

### 2. Thuật toán Lặp lại Ngắt quãng Kép: FSRS-5 & Anki SM-2
- **FSRS-5 (Free Spaced Repetition Scheduler v5):** Mô hình hóa hai biến trạng thái trí nhớ là **Độ ổn định (`Stability`)** và **Độ khó (`Difficulty`)** sau mỗi lần đánh giá (`Quên`, `Khó`, `Tốt`, `Dễ`), tối ưu thời điểm ôn lại sát đường cong quên cá nhân.
- **Anki SM-2 truyền thống:** Người dùng có thể chuyển đổi qua lại thuật toán mặc định (`fsrs` hoặc `sm2`) ngay trong trang **Hồ sơ cá nhân** (tài khoản `@hocvien1` dùng FSRS-5, `@hocvien2` dùng SM-2).
- **Trình đọc & xuất `.apkg` gốc (`anki_core`):** Tự giải nén cơ sở dữ liệu SQLite + nén `zstandard`, trích xuất media và render template HTML/Anki chuẩn xác mà không phụ thuộc ứng dụng desktop.

---

## Kiến trúc Hệ thống & Khả năng Chịu tải

Memora được đóng gói hoàn chỉnh với **6 container Docker** kết nối qua mạng nội bộ, tách biệt tầng Gateway, Frontend, Backend đa bản sao và tầng Lưu trữ:

```mermaid
flowchart LR
    User["Trình duyệt / Mobile"] -->|HTTP :80 / HTTPS :443| Nginx["Nginx Gateway<br/>(least_conn + Rate Limit + Failover)"]
    Nginx -->|Static SPA| FE["Frontend<br/>(Vue 3 + Vite + Nginx)"]
    Nginx -->|/api/*| BE1["Backend Replica 1<br/>(FastAPI + BGE-M3)"]
    Nginx -->|/api/*| BE2["Backend Replica 2<br/>(FastAPI + BGE-M3)"]
    BE1 <--> PG[("PostgreSQL 16<br/>+ pgvector")]
    BE2 <--> PG
    BE1 <--> RD[("Redis 7<br/>Shared Cache & Jobs")]
    BE2 <--> RD
```

- **Cân bằng tải (`least_conn` + Failover):** Cấu hình tại [`nginx.conf`](./nginx/nginx.conf) điều phối luồng API theo thuật toán ít kết nối nhất giữa `backend_1` và `backend_2`, tự động chuyển sang bản sao còn lại khi gặp lỗi (`max_fails=3`, `fail_timeout=15s`, `proxy_next_upstream`).
- **Bảo vệ API (Rate Limiting) & TLS:** Giới hạn tần suất đăng nhập (`auth_limit: 10r/s`) và API chung (`api_limit: 40r/s`), hỗ trợ HTTP/2 & SSL/TLS cùng nén `gzip`.
- **Trạng thái dùng chung qua Redis 7:** Cache dữ liệu thống kê và tiến trình job xây dựng mạng AI (`memora:kn_job:*`) được đồng bộ qua Redis để client hỏi tiến độ ở bất kỳ bản sao nào đều nhận đúng kết quả.
- **Giám sát thực thi:** Middleware gắn header `X-Instance-ID`, `X-Upstream-Addr`, `X-Process-Time-Ms` kèm endpoint `/api/health` và `/api/metrics`.

---

## Tính năng Chính

- **Xác thực & Cô lập Đa người dùng:** Đăng ký/đăng nhập JWT, Google OAuth, phân tách dữ liệu thẻ, lịch sử ôn (`revlogs`), mục tiêu ngày và mạng AI theo từng `user_id`.
- **Quản lý Cây Bộ thẻ & Mục tiêu Riêng:** Tổ chức bộ thẻ đa cấp (`JLPT N3::Ngữ pháp`, `Tiếng Nhật Chuyên ngành::Xe cộ::...`), đặt hạn mức thẻ mới / thẻ ôn mỗi ngày cho từng bộ thẻ.
- **Nhập dữ liệu Anki (`.apkg`) & Duyệt thẻ:** Tìm kiếm tức thì, lọc theo bộ thẻ/trạng thái, sửa thẻ trực tiếp.
- **Ôn tập Đa chế độ:** Học theo bộ thẻ, Học toàn cục theo mục tiêu ngày, **Ôn thẻ yếu** (thẻ có `lapses >= 2` hoặc độ ổn định thấp), và **Học theo Mạng AI**.
- **Quiz Game tương tác:** Trắc nghiệm 4 lựa chọn, sinh đáp án nhiễu thông minh, tùy chọn đồng bộ điểm vào thuật toán SRS.
- **Tiến độ & Thống kê:** Tỷ lệ nhớ 30 ngày, biểu đồ hoạt động 14 ngày, streak & XP, báo cáo chi tiết từng bộ thẻ.

---

## Hướng dẫn Chạy Nhanh (Docker Compose)

### Yêu cầu
- Docker & Docker Compose v2
- RAM khuyến nghị từ **4 GB** trở lên (nếu kích hoạt mô hình `BAAI/bge-m3` để xây dựng Mạng AI mới)

### Bước 1: Khởi chạy toàn bộ cụm dịch vụ
```bash
git clone https://github.com/naninew/Cong_nghe_Web_va_dich_vu_truc_tuyen.git
cd Cong_nghe_Web_va_dich_vu_truc_tuyen
cp .env.example .env
docker compose up -d --build
```

Sau khi các container ở trạng thái `healthy`, truy cập ứng dụng tại:
- **Giao diện Web:** `http://localhost`
- **Tài liệu API (Swagger):** `http://localhost/api/v1/openapi.json` hoặc `/docs` (qua backend)
- **Kiểm tra cân bằng tải:** `curl -i http://localhost/api/health` (quan sát header `X-Instance-ID: backend-1` / `backend-2`)

### Bước 2: Dữ liệu mẫu & Tài khoản Demo (Tự động khởi tạo khi deploy mới)
Khi chạy `docker compose up -d --build` trên một cơ sở dữ liệu trống hoàn toàn, backend sẽ **tự động phát hiện và khởi tạo ngầm** (an toàn qua PostgreSQL Advisory Lock giữa `backend_1` và `backend_2`) 3 tài khoản cô lập kèm bộ thẻ JLPT N1–N5, Chuyên ngành, GPLX, lịch sử ôn tập và **9 Mạng tri thức AI** cho `hocvien1` (N3, N4, N5, Cơ khí).

Nếu muốn nạp lại hoặc chạy thủ công:
```bash
docker exec memora_backend_1 python scripts/seed_multi_user_mock.py
```

| Tài khoản | Mật khẩu | Thuật toán | Dữ liệu mẫu |
|---|---|---|---|
| `hocvien1` | `Memora@123` | **FSRS-5** | Tiếng Nhật N1–N5 & Chuyên ngành, tiến độ 14 ngày, Mạng AI sẵn sàng |
| `hocvien2` | `Memora@123` | **SM-2** | 600 câu GPLX B2 & 250 câu GPLX A/A1, lịch sử Quiz |
| `hocvien3` | `Memora@123` | **FSRS-5** | Bộ thẻ nhỏ riêng tư kiểm chứng cô lập dữ liệu |

---

## Kiểm thử

Chạy toàn bộ **75 bài kiểm thử Backend** (bao gồm `anki_core`, `FSRS-5/SM-2`, cô lập người dùng, Quiz, thống kê và Knowledge Network):
```bash
docker exec memora_backend_1 pytest -o asyncio_mode=auto -q
```

Kiểm tra TypeScript & build Frontend:
```bash
docker compose build frontend
```

---

## Cấu trúc Thư mục

```text
.
├── backend/
│   ├── app/
│   │   ├── anki_core/        # Bộ xử lý .apkg, template, FSRS-5 & SM-2
│   │   ├── api/v1/           # 8 module REST API (auth, decks, study, games, stats, kn...)
│   │   ├── core/             # Cấu hình, JWT security, Redis cache
│   │   ├── models/           # SQLAlchemy ORM + pgvector models
│   │   └── services/kn/      # BGE-M3 embedding, VectorStore, Graph & StudyOrder
│   ├── scripts/              # Script nạp dữ liệu mẫu & kiểm chứng hiệu năng
│   └── tests/                # 75 automated tests (pytest + asyncio)
├── frontend/
│   └── src/
│       ├── components/       # UI dùng chung, Cytoscape KnowledgeGraph, Sidebar thu gọn
│       ├── composables/      # Quản lý trạng thái sidebar responsive
│       ├── stores/           # Pinia stores (auth, deck, study, game, knowledge)
│       └── views/            # 11 màn hình chính (Dashboard, Study, Quiz, Knowledge, Analytics...)
├── nginx/                    # Cấu hình Nginx Gateway Load Balancer + Rate Limit + SSL
├── Documentation/            # Tài liệu kiến trúc, DB, API & ảnh chụp màn hình
└── docker-compose.yml        # Orchestration 6 services (postgres, redis, 2x backend, frontend, gateway)
```

---

## Tài liệu Tham khảo Trong Repo
- [Kiến trúc hệ thống](./Documentation/Architecture.md)
- [Đặc tả thuật toán Anki Core & FSRS](./Documentation/AnkiCoreSpecification.md)
- [Thiết kế Cơ sở dữ liệu](./Documentation/DatabaseSchema.md)
- [Tài liệu API](./Documentation/API_Reference.md)
- [Hướng dẫn Triển khai](./Documentation/DeployGuide.md)
