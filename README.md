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

## Thuật toán & Công nghệ Cốt lõi

### 1. Mạng Tri Thức AI (`BAAI/bge-m3` + `pgvector`)
1. **Vector Embedding & Chỉ mục HNSW (`embedding.py`, `vector_store.py`):**
   - Làm sạch nội dung thẻ (`term`, `meaning`, `examples`), tính `content_hash` để nhúng tăng dần bằng mô hình đa ngôn ngữ **`BAAI/bge-m3`** (`1024` chiều, chuẩn hóa L2).
   - Lưu vector vào **PostgreSQL + `pgvector`** với chỉ mục **`HNSW (vector_cosine_ops)`** và truy vấn láng giềng gần nhất theo khoảng cách Cosine (`1 - (embedding <=> vec)`, lấy `2 × KN_TOP_K = 20` ứng viên từ sàn `0.54`).
2. **Độ tương đồng Kết hợp — Hybrid Weighted Similarity (`graph_service.py`):**
   - Mỗi cặp thẻ được chấm lại theo cả ngữ nghĩa lẫn hình thái chữ/Kanji:
     ```text
     Hybrid = 0.70 × Cosine(BGE-M3) + 0.30 × Lexical(term_a, term_b)
     Lexical = 0.55 × Jaccard(Kanji) + 0.45 × SequenceMatcher   (nếu cả 2 thẻ có Kanji)
     ```
   - Giữ tối đa **`KN_TOP_K = 10`** cạnh mạnh nhất mỗi thẻ đạt ngưỡng **`>= 0.64`**.
3. **Gom cụm & Tách Siêu cụm (`compute_clusters`, `get_graph_analysis`):**
   - Chạy **Weighted Label Propagation** xác định trước (tối đa `15` vòng lặp, cộng dồn trọng số cạnh theo nhãn hàng xóm).
   - Các cụm lớn hơn **`18` thẻ** được tách nhỏ bằng **Similarity-Seeded Greedy Expansion** (chọn hạt giống bậc cao nhất rồi mở rộng theo tổng trọng số lân cận) và đặt tên cụm theo **nút trung tâm (hub)**.
4. **Thứ tự học theo Đồ thị (`KnowledgeStudyOrder`):**
   - Thẻ mới được ưu tiên chọn theo cạnh `similarity` cao nhất nối từ thẻ người dùng đã học (`next_new_card_with_reason`), trong khi thẻ đến hạn/đang học vẫn giữ nguyên lịch ôn SRS.

### 2. Lặp lại Ngắt quãng Kép (`FSRS-5` & `SM-2`)
- **FSRS-5 (`fsrs.py`, 19 tham số mặc định theo Anki 24.11):**
  - Theo dõi hai biến trí nhớ **Stability ($S$)** và **Difficulty ($D \in [1, 10]$)**; xác suất nhớ lại sau $t$ ngày:
    $$R(t, S) = \left(1 + \frac{19}{81} \cdot \frac{t}{S}\right)^{-0.5}$$
  - Tính khoảng thời gian ôn tiếp theo sao cho $R$ đạt mức mục tiêu `desired_retention = 0.90` (`interval = S × ((R^(1/DECAY) - 1) / FACTOR)`).
- **Anki SM-2 (`sm2.py`):** Tương thích Anki V2/V3 với hệ số dễ (`factor`), `hard_factor`, `easy_bonus`, thưởng quá hạn (`late/4`, `late/2`, `late`) và fuzz ngẫu nhiên chống trùng lịch.
- **Tích hợp Anki `.apkg` (`anki_core/`):** Giải nén `zstandard` + SQLite, đọc note types/templates và xử lý media trực tiếp trên backend.

### 3. Kiến trúc Đa bản sao & Cân bằng tải
- **Nginx Gateway (`least_conn`):** Điều phối API giữa `backend_1` và `backend_2`, tự động failover (`max_fails=3`, `fail_timeout=15s`, `proxy_next_upstream`), rate-limit (`auth_limit: 10r/s`, `api_limit: 40r/s`) và nén `gzip`.
- **Redis 7:** Lưu cache thống kê và trạng thái tiến trình build Mạng AI dùng chung giữa các bản sao backend.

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
├── Anki_format_datasets/          # Dữ liệu .apkg mẫu (Tiếng Nhật N1–N5, Chuyên ngành, GPLX A1/B2)
├── Documentation/
│   └── screenshots/               # Ảnh chụp màn hình ứng dụng thực tế
├── backend/
│   ├── app/
│   │   ├── anki_core/
│   │   │   ├── exporter/          # Xuất bộ thẻ ra định dạng .apkg
│   │   │   ├── importer/          # Giải nén zstandard, đọc SQLite & media từ .apkg
│   │   │   ├── scheduler/         # Cài đặt thuật toán FSRS-5 (fsrs.py) & Anki SM-2 (sm2.py)
│   │   │   ├── search/            # Bộ phân tích truy vấn tìm kiếm thẻ
│   │   │   └── template/          # Render HTML thẻ Anki & Cloze deletion
│   │   ├── api/v1/                # REST API (auth, decks, cards, study, games, stats, import_export, knowledge_network)
│   │   ├── core/                  # Config, bảo mật JWT/OAuth, Redis cache store
│   │   ├── db/                    # Kết nối SQLAlchemy AsyncEngine (PostgreSQL / SQLite)
│   │   ├── models/                # ORM models (User, Deck, Card, Note, Revlog, GameSession, CardEmbedding, KnowledgeEdge)
│   │   ├── schemas/               # Pydantic request/response schemas
│   │   └── services/
│   │       ├── kn/                # AI Knowledge Network (embedding.py, vector_store.py, graph_service.py, study_order.py)
│   │       ├── deck_service.py    # Quản lý cây bộ thẻ & mục tiêu ngày
│   │       ├── study_service.py   # Hàng đợi học, chấm thẻ & ôn thẻ yếu
│   │       ├── game_service.py    # Engine sinh câu hỏi Quiz & đồng bộ SRS
│   │       └── import_service.py  # Luồng nhập .apkg bất đồng bộ
│   ├── scripts/                   # Script nạp dữ liệu mẫu & kiểm chứng hiệu năng
│   ├── tests/                     # 75 automated tests (pytest + asyncio)
│   ├── Dockerfile
│   └── requirements.txt
├── frontend/
│   ├── public/                    # Logo Memora & static assets
│   └── src/
│       ├── api/                   # Axios client & interceptors
│       ├── components/
│       │   ├── common/            # AppSelect, AppAvatar, ToastContainer...
│       │   ├── deck/              # DeckTreeItem
│       │   ├── knowledge/         # KnowledgeGraph (Cytoscape.js), StudyModeModal
│       │   └── layout/            # AppSidebar (thu gọn), AppHeader, MobileBottomNav
│       ├── composables/           # useSidebar
│       ├── router/                # Vue Router cấu hình route & auth guard
│       ├── stores/                # Pinia stores (auth, deck, study, game, knowledge, toast)
│       ├── types/                 # TypeScript interfaces
│       ├── utils/                 # Helper chuẩn hóa cây bộ thẻ
│       └── views/                 # Dashboard, Library, Study, QuizGame, KnowledgeNetwork, CardBrowser, Analytics, Profile
├── nginx/                         # Cấu hình Load Balancer, Rate Limit, SSL & Reverse Proxy
├── .env.example
└── docker-compose.yml             # Triển khai 6 services (postgres, redis, backend_1, backend_2, frontend, gateway)
```
