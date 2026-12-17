# Hệ Thống Quản Lý Đào Tạo Thông Minh (Nhóm 05 - 65HTTT)

Ứng dụng **AI (Machine Learning & NLP)** và **Business Intelligence (Data Warehouse & Apache Superset)** trong phân tích dữ liệu học tập, đánh giá chất lượng đào tạo, xu hướng thị trường lao động và hỗ trợ ra quyết định nâng cao chất lượng đào tạo.

---

## 1. Thông Tin Chung & Thành Viên Nhóm

- **Tên nhóm:** `nhom05-65httt`
- **Lớp học phần:** Hệ thống kinh doanh thông minh – 65HTTT
- **Giảng viên hướng dẫn:** ThS. Đỗ Oanh Cường

| STT | Họ và Tên              | Mã Sinh Viên | Vai Trò       | Nhiệm Vụ Phân Công                                                                                                                                                                                                                                                                     |
| :-: | :------------------------ | :------------: | :------------- | :----------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
|  1  | Nguyễn Thị Diễm Quỳnh |   2351160544   | Nhóm trưởng | Xây dựng giao diện frontend, phân tích đánh giá khóa học, trích xuất kỹ năng từ tin tuyển dụng, phân tích điễm nghẽn dựa trên LLM, đề xuất chương trình đào tạo, Xây  dựng trợ lý phân tích dựa trên MCP.NLP & phân tích xu hướng nghề nghi |
|  2  | Đinh Thị Lan Anh        |   2351160500   | Thành viên   | Thu thập dữ liệu từ các nguồn Coursera, VietJobs, OULAD và WEF; thực hiện tiền xử lý dữ liệu bao gồm làm sạch, chuẩn hóa và loại bỏ dữ liệu trùng lặp; thiết kế và xây dựng cơ sở dữ liệu trên PostgreSQL.                                             |
|  3  | Nguyễn Quang Đức       |   2351160512   | Thành viên   | Kết nối Apache Superset với hệ thống dữ liệu; xây dựng hệ thống trực quan hóa dữ liệu và thiết kế 3 dashboard phục vụ phân tích, bao gồm: Quản lý học vụ, Chất lượng đào tạo và Xu hướng ngành nghề.                                                 |
|  4  | Nguyễn Anh Quân         |   2351160541   | Thành viên   | Phân tích khoảng cách kỹ năng (Skill Gap); xây dựng và huấn luyện mô hình Machine Learning dự đoán nguy cơ học viên không hoàn thành khóa học; đánh giá hiệu quả mô hình và phối hợp tích hợp các chức năng AI vào hệ thống.                     |

Chi tiết phân công xem tại [danhsachnhom.md](danhsachnhom.md).

---

## 2. Kiến Trúc & Cấu Trúc Dự Án

```text
nhom05-65httt/
├── danhsachnhom.md              # Thông tin nhóm và phân công nhiệm vụ
├── README.md                    # Tài liệu hướng dẫn cài đặt và vận hành hệ thống
├── data/
│   ├── raw/                     # Dữ liệu thô (VietJobs, OULAD, Course Reviews, WEF)
│   ├── processed/               # Dữ liệu đã làm sạch, kết quả ML & Skill Gap
│   └── reference/curriculum/    # Dữ liệu chương trình đào tạo tham chiếu
├── docs/                        # Báo cáo, đặc tả kỹ thuật từng phân hệ
└── src/
    ├── data_pipeline/           # Pipeline thu thập, làm sạch, chuẩn hóa & kiểm định dữ liệu
    ├── skill_gap/               # Phân tích khoảng trống kỹ năng đào tạo (Skill Gap)
    ├── ml/                      # Mô hình AI/ML dự báo nguy cơ không hoàn thành khóa học
    ├── database/                # Schema PostgreSQL 16, Star Schema (dw.*) & ETL Python
    ├── bi/                      # Apache Superset 4.0.2 + PostgreSQL 16 + Redis 7 (Docker)
    └── backend/                 # Web App Django 5.2.8 + Wagtail CMS 6.4.2 + MCP Assistant
```

---

## 3. Yêu Cầu Môi Trường

- **Hệ điều hành:** Windows 10/11 64-bit (hoặc Linux/macOS tương thích).
- **Python:** Python `3.12` (khuyến nghị `3.12.3`).
- **Docker:** Docker Desktop (kèm Docker Compose) để khởi chạy PostgreSQL 16, Redis 7 và Apache Superset 4.0.2.
- *(Tùy chọn)* **PostgreSQL 16.x** cài đặt cục bộ nếu không sử dụng Docker.

---

## 4. Hướng Dẫn Cài Đặt & Khởi Chạy Hệ Thống

> **Lưu ý:** Toàn bộ các lệnh dưới đây sử dụng **PowerShell** và thực hiện từ thư mục `nhom05-65httt` (trừ khi có ghi chú chuyển thư mục riêng).

### Bước 1: Tạo môi trường ảo Python & cài đặt thư viện

```powershell
cd nhom05-65httt

# Tạo và kích hoạt virtual environment dùng chung cho các module
python -m venv src\backend\.venv
src\backend\.venv\Scripts\Activate.ps1

# Cài đặt đầy đủ thư viện cho Backend, ML và Skill Gap
python -m pip install --upgrade pip
python -m pip install -r src\backend\requirements.txt
python -m pip install -r src\ml\requirements.txt
python -m pip install -r src\skill_gap\requirements.txt
```

> **Lưu ý về phiên bản `scikit-learn`:** Mô hình `src/ml/models/risk_model.joblib` được huấn luyện với `scikit-learn==1.9.1`. Nếu sử dụng phiên bản khác, cần chạy lại `train_risk_model.py` ở Bước 4.

---

### Bước 2: Chạy Data Pipeline (Thu thập & làm sạch dữ liệu)

*(Dữ liệu đã xử lý hiện có sẵn trong `data/processed/`. Chỉ cần chạy lại bước này khi muốn tái tạo hoặc cập nhật dữ liệu mới.)*

```powershell
python src\data_pipeline\run_pipeline.py
python src\data_pipeline\verify_data_quality.py
```

Kết quả làm sạch và báo cáo chất lượng dữ liệu (`data_quality_report.json`) được xuất vào `data/processed/`.

---

### Bước 3: Chạy Module Phân Tích Khoảng Trống Đào Tạo (Skill Gap)

```powershell
python src\skill_gap\run_skill_gap.py
```

Nếu muốn chạy phân tích với file đề cương chương trình đào tạo tùy chỉnh:

```powershell
python src\skill_gap\run_skill_gap.py --curriculum data\reference\curriculum\<ten_file>.csv
```

Kết quả được lưu tại `data/processed/skill_gap/`. Xem chi tiết tại [src/skill_gap/README.md](src/skill_gap/README.md).

---

### Bước 4: Chạy Module AI/ML Dự Báo Nguy Cơ Học Viên

```powershell
python src\ml\train_risk_model.py     # Huấn luyện, hiệu chỉnh xác suất và lưu mô hình (mặc định cutoff = ngày 90)
python src\ml\predict_risk.py         # Chấm điểm dự báo nguy cơ (out-of-fold)
python src\ml\explain_risk.py         # Sinh lý do cảnh báo và gợi ý can thiệp
```

- Có thể truyền `--cutoff 60` cho `train_risk_model.py` để huấn luyện mô hình cảnh báo sớm hơn.
- Kết quả dự báo và giải thích được lưu tại `data/processed/ml/`.
- **Quan trọng:** Sau mỗi lần chạy lại `train_risk_model.py`, `model_version` sẽ thay đổi; cần chạy lại `predict_risk.py`, `explain_risk.py` và `etl_warehouse.py` (ở Bước 5) để đồng bộ lên Data Warehouse và Superset.

---

### Bước 5: Khởi Động Data Warehouse (PostgreSQL) & Apache Superset (BI)

#### 5.1. Khởi chạy stack BI bằng Docker Compose

```powershell
cd src\bi
copy .env.example .env
# (Tùy chọn) Chạy lệnh sau nếu muốn đóng gói lại file bundle dashboard
# python build_superset_bundle.py

docker compose up -d
```

Sau khi container khởi động xong:

- **Apache Superset:** `http://localhost:8088` (Tài khoản mặc định: `admin` / `admin`)
- **PostgreSQL 16 (từ máy host Windows):** `127.0.0.1:55432` (User: `postgres`, Password: `postgrespassword`, DB: `training_analytics`)

*(Nếu chỉ muốn chạy riêng PostgreSQL không kèm Superset, có thể dùng `docker compose up -d` trong `src/database/` với cổng `5432`.)*

#### 5.2. Nạp toàn bộ dữ liệu sạch vào Data Warehouse (`dw.*`)

Quay lại thư mục `nhom05-65httt`, đảm bảo `src/backend/.env` đã có thông tin kết nối PostgreSQL (`DB_HOST=127.0.0.1`, `DB_PORT=55432`, `DB_NAME=training_analytics`, `DB_USER=postgres`, `DB_PASSWORD=postgrespassword`), sau đó chạy ETL:

```powershell
cd ..\..
python src\database\etl_warehouse.py
```

Lệnh này sẽ khởi tạo lược đồ hình sao `dw.*`, nạp toàn bộ dữ liệu sạch từ `data/processed/` (bao gồm kết quả ML và Skill Gap) và cập nhật các BI Views cho 3 Dashboard trên Superset.

---

### Bước 6: Cấu Hình & Khởi Chạy Web Backend (Django + Wagtail)

#### 6.1. Cấu hình biến môi trường

```powershell
cd src\backend
copy .env.example .env
```

Mở `src/backend/.env` và cập nhật cấu hình phù hợp:

- **Cơ sở dữ liệu:**
  - Mặc định `DB_ENGINE=sqlite` để chạy nhanh ở môi trường phát triển.
  - Để kết nối với PostgreSQL Data Warehouse ở Bước 5, cập nhật:
    ```env
    DB_ENGINE=postgresql
    DB_NAME=training_analytics
    DB_USER=postgres
    DB_PASSWORD=postgrespassword
    DB_HOST=127.0.0.1
    DB_PORT=55432
    ```
- **Nhúng Dashboard Superset & Trợ lý AI MCP (tùy chọn):** Điền `SUPERSET_URL`, `SUPERSET_API_URL`, `SUPERSET_USERNAME`, `SUPERSET_PASSWORD`, `SUPERSET_EMBED_*_ID` và `AI_API_BASE_URL`, `AI_API_KEY`, `AI_MODEL` theo hướng dẫn chi tiết trong [src/backend/README.md](src/backend/README.md).

#### 6.2. Khởi tạo cơ sở dữ liệu Django & tài khoản quản trị

```powershell
python manage.py migrate
python manage.py shell -c "from django.contrib.auth import get_user_model; User=get_user_model(); u, _ = User.objects.get_or_create(username='admin', defaults={'email':'admin@example.com'}); u.is_staff=True; u.is_superuser=True; u.set_password('admin123'); u.save()"
```

#### 6.3. Khởi chạy Web Server

```powershell
python manage.py runserver
```

Truy cập hệ thống trên trình duyệt:

- **Đăng nhập:** `http://127.0.0.1:8000/login/` (Tài khoản: `admin` / `admin123`)
- **Trang chủ / Tổng quan Dashboard:** `http://127.0.0.1:8000/dashboard/`
- **Quản lý & phân tích học tập:** `http://127.0.0.1:8000/dashboard/hoc-tap/`
- **Chất lượng đào tạo:** `http://127.0.0.1:8000/dashboard/chat-luong/`
- **Xu hướng ngành nghề:** `http://127.0.0.1:8000/dashboard/nganh-nghe/`
- **Phân tích khoảng trống đào tạo (Skill Gap):** `http://127.0.0.1:8000/dashboard/skill-gap/`
- **Dự báo nguy cơ học viên (AI/ML):** `http://127.0.0.1:8000/dashboard/du-bao-nguy-co/`
- **Đề xuất chương trình đào tạo:** `http://127.0.0.1:8000/dashboard/de-xuat/`
- **Wagtail Admin / Django Admin:** `http://127.0.0.1:8000/admin/` | `http://127.0.0.1:8000/django-admin/`

---

## 5. Kiểm Thử Hệ Thống (Testing)

Từ thư mục `nhom05-65httt` (đã kích hoạt `.venv`):

```powershell
# 1. Kiểm thử Backend Django
python src\backend\manage.py test

# 2. Kiểm thử Module Skill Gap
python -m pytest src\skill_gap\tests -v

# 3. Kiểm thử Module AI/ML
python -m pytest src\ml\tests -v -rs

# 4. Kiểm thử cấu hình YAML Dashboard Superset
python -m pytest src\bi\tests -v
```

Để chạy kiểm thử **Data Warehouse & BI Views trên PostgreSQL thật** (yêu cầu container PostgreSQL ở Bước 5 đang chạy):

```powershell
$env:TEST_PG_ADMIN_DSN = "postgresql://postgres:postgrespassword@127.0.0.1:55432/postgres"
python -m pytest src\database\tests -v -rs
```

---

## 6. Tài Liệu Chi Tiết Từng Phân Hệ

- **Thu thập & xử lý dữ liệu:** [docs/BAO_CAO_THU_THAP_XU_LY_DU_LIEU_LAN_ANH.md](docs/BAO_CAO_THU_THAP_XU_LY_DU_LIEU_LAN_ANH.md)
- **Phân tích khoảng trống đào tạo (Skill Gap):** [docs/PHAN_TICH_KHOANG_TRONG_DAO_TAO.md](docs/PHAN_TICH_KHOANG_TRONG_DAO_TAO.md) | [src/skill_gap/README.md](src/skill_gap/README.md)
- **Đề xuất chương trình đào tạo:** [docs/DE_XUAT_CHUONG_TRINH_DAO_TAO.md](docs/DE_XUAT_CHUONG_TRINH_DAO_TAO.md)
- **AI & Machine Learning dự báo nguy cơ:** [docs/AI_ML_DU_BAO_NGUY_CO.md](docs/AI_ML_DU_BAO_NGUY_CO.md) | [src/ml/README.md](src/ml/README.md)
- **Data Warehouse & Business Intelligence:** [docs/DATA_WAREHOUSE_BI.md](docs/DATA_WAREHOUSE_BI.md) | [src/database/README.md](src/database/README.md) | [src/bi/README.md](src/bi/README.md)
- **Backend Web & Tích hợp MCP:** [src/backend/README.md](src/backend/README.md)
