# Training Analytics & Recommendation System

## Công nghệ thực tế

- Windows 10/11 64-bit
- Python 3.12.3
- Django 5.2.8
- Wagtail CMS 6.4.2
- Django Templates, HTML5, CSS3, JavaScript
- Bootstrap 5.3.3
- Chart.js 4.4.7
- Font Awesome 6.7.2
- PostgreSQL đề xuất 16.x
- SQLite 3 cho môi trường phát triển mặc định
- psycopg 3.2.12

## Cài đặt

```powershell
cd nhom05-65httt\src\backend
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py shell -c "from django.contrib.auth import get_user_model; User=get_user_model(); u, _ = User.objects.get_or_create(username='admin', defaults={'email':'admin@example.com'}); u.is_staff=True; u.is_superuser=True; u.set_password('admin123'); u.save()"
python manage.py runserver
```

Đăng nhập nhanh:

- Tên đăng nhập: `admin`
- Mật khẩu: `admin123`

Truy cập:

- Giao diện quản trị: http://127.0.0.1:8000/
- Đăng nhập: http://127.0.0.1:8000/login/
- Wagtail Admin: http://127.0.0.1:8000/admin/
- Django Admin: http://127.0.0.1:8000/django-admin/

## Cấu hình PostgreSQL

Đề xuất PostgreSQL 16.x trên Windows 10/11. Tạo database và cấu hình trong `.env`:

```text
DB_ENGINE=postgresql
DB_NAME=training_analytics
DB_USER=postgres
DB_PASSWORD=<mat_khau_cua_ban>
DB_HOST=127.0.0.1
DB_PORT=55432
```

Sau đó chạy `python manage.py migrate`. Không commit `.env` hoặc thông tin mật khẩu.

## Nhúng dashboard Apache Superset

Các trang **Quản lý & phân tích học tập**, **Chất lượng đào tạo** và **Xu hướng ngành nghề** nhúng dashboard qua Superset Embedded SDK. Sau khi bật embed cho từng dashboard trong Superset, cho phép domain backend (mặc định `http://127.0.0.1:8000`) và điền các giá trị sau vào `src/backend/.env`:

```text
SUPERSET_URL=http://127.0.0.1:8088
SUPERSET_API_URL=http://127.0.0.1:8088
SUPERSET_USERNAME=<tài_khoản_có_quyền_can_grant_guest_token>
SUPERSET_PASSWORD=<mật_khẩu>
SUPERSET_EMBED_LEARNING_ID=<embed_id_dashboard_quản_lý_học_vụ>
SUPERSET_EMBED_QUALITY_ID=<embed_id_dashboard_chất_lượng>
SUPERSET_EMBED_CAREERS_ID=<embed_id_dashboard_xu_hướng_ngành_nghề>
```

`SUPERSET_API_URL` là địa chỉ backend Django dùng để gọi API; `SUPERSET_URL` là địa chỉ trình duyệt truy cập Superset. Không đưa thông tin tài khoản hoặc guest token vào mã frontend. Backend chỉ cấp guest token cho người dùng Django đã đăng nhập và giới hạn token vào dashboard tương ứng.

## Trợ lý phân tích AI qua MCP

Ba trang học tập, chất lượng và xu hướng nghề nghiệp có khung chat dùng trợ lý AI để gọi các công cụ MCP của Superset: liệt kê/tìm dataset, xem cấu trúc dataset, tạo biểu đồ và tạo dashboard. Backend phục vụ MCP JSON-RPC tại `/api/mcp/` và điều phối yêu cầu chat tại `/api/assistant/chat/`; cả hai yêu cầu đăng nhập. Tài khoản Superset cần quyền đọc dataset và tạo chart/dashboard.

Trợ lý kiểm tra cột và độ chi tiết thời gian trước khi tạo biểu đồ. Dataset học tập hiện có dữ liệu theo học kỳ (`semester_label`), chưa có trục đăng ký theo tháng; khi được yêu cầu theo tháng, trợ lý sẽ báo giới hạn và hỏi có muốn dùng biểu đồ theo học kỳ thay thế hay không.

Biểu đồ cột dùng loại `echarts_timeseries_bar`, tương thích với Superset đang cấu hình. Biểu đồ được liên kết với dashboard Superset tương ứng và thêm vào bố cục; dashboard nhúng trên trang sẽ tự làm mới để hiển thị kết quả. Nếu các dashboard Superset có ID số khác mặc định `1`, `2`, `3`, cấu hình `SUPERSET_DASHBOARD_LEARNING_PK`, `SUPERSET_DASHBOARD_QUALITY_PK` và `SUPERSET_DASHBOARD_CAREERS_PK` trong `.env`.

Trang **Quản lý & phân tích học tập** có mục **Điểm nghẽn chất lượng bài giảng**. Khi người dùng chạy phân tích, LLM phân loại tối đa 60 phản hồi dưới 4 sao theo chủ đề; backend lọc email, liên kết và số điện thoại trước khi gửi văn bản tới nhà cung cấp AI. Kết quả học tập được tính riêng từ bài đánh giá đã có điểm (dưới 40 là không đạt), nhóm theo học phần và loại bài, chỉ hiển thị nhóm có ít nhất 5 bài. Hai nguồn được trình bày tách biệt để không nhầm phản hồi cảm nhận với kết quả kiểm tra. Tính năng cần kết nối PostgreSQL Data Warehouse và cấu hình AI như phần dưới.

Thêm thông tin nhà cung cấp LLM tương thích OpenAI Chat Completions vào `src/backend/.env` (không commit khóa API):

```text
AI_API_BASE_URL=https://api.openai.com/v1
AI_API_KEY=<khoa_api>
AI_MODEL=gpt-4o-mini
```

Có thể thay `AI_API_BASE_URL` và `AI_MODEL` bằng thông tin nhà cung cấp OpenAI-compatible khác. Chat hoạt động khi đã cấu hình kết nối Superset ở phần trên. Giao diện sẽ báo rõ nếu thiếu cấu hình LLM hoặc Superset.
