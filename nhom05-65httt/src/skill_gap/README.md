# Module Phân tích khoảng trống đào tạo (Skill Gap)

Tài liệu phương pháp và kết quả: [docs/PHAN_TICH_KHOANG_TRONG_DAO_TAO.md](../../docs/PHAN_TICH_KHOANG_TRONG_DAO_TAO.md)

| Tệp | Chức năng |
| :--- | :--- |
| `taxonomy.py` | Từ điển kỹ năng chuẩn (alias Anh/Việt, nhóm lĩnh vực) và ánh xạ mục WEF sang kỹ năng |
| `extract.py` | Trích xuất và chuẩn hóa kỹ năng từ văn bản (ưu tiên alias dài, chống khớp nhầm) |
| `analysis.py` | 4.1 xu hướng toàn cầu, 4.2 nhu cầu Việt Nam, 4.3 chương trình đào tạo, 4.4 phân loại khoảng trống |
| `run_skill_gap.py` | Đọc dữ liệu, chạy 4.1→4.4, ghi kết quả vào `data/processed/skill_gap/` |
| `tests/` | 81 kiểm thử (pytest) |

## Chạy

Chạy từ thư mục `nhom05-65httt`:

```bash
pip install -r src/skill_gap/requirements.txt
python src/skill_gap/run_skill_gap.py
python src/skill_gap/run_skill_gap.py --curriculum data/reference/curriculum/<de_cuong_that>.csv
python -m pytest src/skill_gap/tests -v
```

## Định dạng file chương trình đào tạo (4.3)

Cột bắt buộc: `program_name`, `course_name`.

Cột khuyến nghị:
- `program_id`, `institution`, `course_code`
- `description`, `learning_outcomes`
- `depth_level`: 1 = cơ bản, 2 = vận dụng, 3 = chuyên sâu. Để trống thì hệ thống tự suy luận từ từ khóa.
- `source`, `collected_date`
- `is_sample`: 1 nếu là dữ liệu mẫu.

File `data/reference/curriculum/curriculum_sample.csv` hiện có là **dữ liệu mẫu minh họa**, không phải đề cương thật.

## Hiển thị trên web

Trang `/dashboard/skill-gap/` (giao diện: Diễm Quỳnh) đọc `GET /api/skill-gap/` (bảng `skill_gap_analysis.csv`) và `GET /api/skill-gap/details/` (`vn_skill_monthly.csv`, `vn_skill_by_industry.csv`, `global_trend_items.csv`, cảnh báo và phạm vi trong `skill_gap_summary.json`). Phần bổ sung trong `static/js/skill_gap_insights.js` hiển thị: nhu cầu kỹ năng theo tháng, kỹ năng theo ngành, xu hướng toàn cầu (WEF), và chi tiết từng kỹ năng khi bấm vào dòng (lý do độ tin cậy, phạm vi khảo sát, xu hướng, học phần đang dạy, ngành tuyển nhiều).
