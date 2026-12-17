# Danh Sách Nhóm Và Phân Công Nhiệm Vụ

## 1. Thông Tin Chung

- **Tên nhóm:** nhom05_65httt
- **Tên lớp học phần:** Hệ thống kinh doanh thông minh - Lớp 65HTTT
- **Tên đề tài:** Hệ thống quản lý đào tạo thông minh - Ứng dụng AI và Business Intelligence trong phân tích và nâng cao chất lượng đào tạo
- **Giảng viên hướng dẫn:** Ths. Đỗ Oanh Cường

---

## 2. Danh Sách Thành Viên

| STT | Họ và Tên              | Mã Sinh Viên | Lớp Sinh Hoạt | Vai Trò       | Nhiệm Vụ Phân Công                                                                                                                                                                                                                                                 | Tỷ Lệ Đóng Góp (%) | Email                   |
| :-: | :------------------------ | :------------: | :-------------: | :------------- | :--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | :---------------------: | :---------------------- |
|  1  | Nguyễn Thị Diễm Quỳnh |   2351160544   |     65HTTT     | Nhóm trưởng | Xây dựng giao diện frontend, phân tích đánh giá khóa học, trích xuất kỹ năng từ tin tuyển dụng, phân tích điễm nghẽn dựa trên LLM, đề xuất chương trình đào tạo, Xây  dựng trợ lý phân tích dựa trên MCP.                    |           25%           | 2351160544@e.tlu.edu.vn |
|  2  | Đinh Thị Lan Anh        |   2351160500   |     65HTTT     | Thành viên   | Thu thập dữ liệu từ các nguồn Coursera, VietJobs, OULAD và WEF; thực hiện tiền xử lý dữ liệu bao gồm làm sạch, chuẩn hóa và loại bỏ dữ liệu trùng lặp; thiết kế và xây dựng cơ sở dữ liệu trên PostgreSQL.                         |           25%           | 2351160500@e.tlu.edu.vn |
|  3  | Nguyễn Quang Đức       |   2351160512   |     65HTTT     | Thành viên   | Kết nối Apache Superset với hệ thống dữ liệu; xây dựng hệ thống trực quan hóa dữ liệu và thiết kế 3 dashboard phục vụ phân tích, bao gồm: Quản lý học vụ, Chất lượng đào tạo và Xu hướng ngành nghề.                             |           25%           | 2351160512@e.tlu.edu.vn |
|  4  | Nguyễn Anh Quân         |   2351160541   |     65HTTT     | Thành viên   | Phân tích khoảng cách kỹ năng (Skill Gap); xây dựng và huấn luyện mô hình Machine Learning dự đoán nguy cơ học viên không hoàn thành khóa học; đánh giá hiệu quả mô hình và phối hợp tích hợp các chức năng AI vào hệ thống. |           25%           | 2351160541@e.tlu.edu.vn |

Ghi chú: Danh sách phân công nhiệm vụ và tỷ lệ đóng góp ở trên mới là dự kiến, có thể được điều chỉnh trong quá trình thực hiện đồ án.
-----------------------------------------------------------------------------------------------------------------------------------------------------------------------

## 3. Cấu Trúc Mã Nguồn Trong Thư Mục Nhóm

Mã nguồn của nhóm phải được đặt trong thư mục này theo cấu trúc khuyến nghị:

```text
<tennhom-tenlop>/
├── danhsachnhom.md        # Tệp tin thông tin nhóm này
├── README.md              # (Tùy chọn) Hướng dẫn cài đặt và chạy mã nguồn của riêng nhóm
├── docs/                  # Tài liệu phân tích, thiết kế, báo cáo đồ án
│   └── baocao.pdf
└── src/                   # Mã nguồn của dự án
    ├── backend/
    └── frontend/
```

---

## 4. Hướng Dẫn Cài Đặt Và Thực Thi Mã Nguồn

### 4.1. Môi trường yêu cầu

- Hệ điều hành: [Ví dụ: Windows 10/11, Ubuntu 22.04]
- Nền tảng thực thi: [Ví dụ: Node.js >= 18.x, Python >= 3.10, JDK >= 17]
- Cơ sở dữ liệu: [Ví dụ: PostgreSQL 15, MySQL 8.0, MongoDB 6.0]

### 4.2. Các bước cài đặt và khởi chạy

1. Bước 1: Thiết lập cấu hình môi trường (sao chép tệp cấu hình mẫu và điền tham số).
2. Bước 2: Cài đặt các gói phụ thuộc.
3. Bước 3: Khởi chạy ứng dụng.
