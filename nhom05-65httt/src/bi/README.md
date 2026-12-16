# Business Intelligence - Apache Superset (Nhóm 05 - 65HTTT)

- **Phụ trách:** Nguyễn Quang Đức (MSV: `2351160512`)
- **Công cụ:** Apache Superset 4.0.2 + PostgreSQL 16 (Star Schema `dw.*`) + Redis 7

---

## 1. Cấu trúc thư mục
```text
src/bi/
├── .env.example                 # Biến môi trường mẫu cho PostgreSQL & Superset
├── docker-compose.yml           # Khởi chạy trọn bộ PostgreSQL DW + Redis + Apache Superset
├── superset_config.py           # Cấu hình Superset (Redis cache, Feature flags, CORS)
├── init_superset.sh             # Script tự động đóng gói bundle, migrate DB, tạo admin & import 3 Dashboards
├── build_superset_bundle.py     # Đóng gói YAML thành training_analytics_datasources.zip & training_analytics_dashboards.zip
├── tests/
│   └── test_superset_assets.py  # Kiểm thử tĩnh YAML, SQL View (17 datasets), Docker Compose & bundle
└── superset_dashboards/         # Dashboard-as-Code (YAML export v1.0.0)
    ├── metadata.yaml
    ├── databases/
    ├── datasets/Training_Analytics_DW/   # 17 datasets (Học vụ, VLE, ML, Chất lượng, Ngành nghề, Skill Gap)
    ├── charts/                           # 23 biểu đồ cho 3 Dashboards
    └── dashboards/
        ├── 01_Quan_Ly_Hoc_Vu.yaml
        ├── 02_Chat_Luong_Dao_Tao.yaml
        └── 03_Xu_Huong_Nganh_Nghe.yaml
```

---

## 2. Hướng dẫn khởi chạy nhanh (Docker Compose)

1. Sao chép `.env.example` thành `.env` (nếu cần tùy chỉnh mật khẩu):
   ```powershell
   cd nhom05-65httt\src\bi
   copy .env.example .env
   ```

2. Khởi động toàn bộ hệ thống Data Warehouse & Apache Superset. Script `init_superset.sh` sẽ tự động đóng gói bundle từ YAML, tạo role guest `EmbeddedViewer` chỉ đọc, import database/17 datasets + 3 dashboards và tự bật Embedded Dashboard cho phép `http://127.0.0.1:8000`:
   ```powershell
   docker compose up -d
   docker compose logs superset | Select-String "SUPERSET_EMBED_|SUPERSET_DASHBOARD_"
   ```
   *(Copy 3 mã `SUPERSET_EMBED_*_ID` in ra log vào `src/backend/.env` nếu cần nhúng vào Django. Có thể chạy riêng `python build_superset_bundle.py` trên máy host nếu muốn xuất sẵn `.zip`.)*

3. Truy cập Apache Superset tại trình duyệt:
   - **URL:** `http://localhost:8088`
   - **Tài khoản mặc định:** `admin` / `admin`
   - PostgreSQL từ Windows host: `127.0.0.1:55432` (bên trong Docker vẫn dùng `postgres:5432`).

4. (Khuyến nghị) Để nạp **toàn bộ** dữ liệu sạch từ `data/processed/` (bao gồm log VLE, dự báo ML và phân tích Skill Gap) thay cho 500 dòng mẫu ban đầu, chạy ETL Python:
   ```powershell
   cd ..\database
   python etl_warehouse.py
   ```
