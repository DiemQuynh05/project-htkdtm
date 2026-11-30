# Phân tích khoảng trống đào tạo (Skill Gap Analysis)

- **Mã nguồn:** [src/skill_gap/](../src/skill_gap/)
- **Kết quả:** [data/processed/skill_gap/](../data/processed/skill_gap/)

---

## 1. Tổng quan quy trình

```
 WEF (xu hướng toàn cầu) ──► 4.1 Điểm & mức quan trọng toàn cầu theo kỹ năng ─┐
 VietJobs (tuyển dụng VN) ─► 4.2 Tần suất, tỷ lệ, xu hướng theo tháng ──────────┼─► 4.4 Phân loại khoảng trống
 Đề cương chương trình ────► 4.3 Độ phủ & mức chuyên sâu theo kỹ năng ─────────┘    + điểm ưu tiên + mức tin cậy
```

Cả bốn bước dùng chung **một từ điển kỹ năng chuẩn** ([taxonomy.py](../src/skill_gap/taxonomy.py)): 44 kỹ năng, 8 nhóm lĩnh vực, alias tiếng Anh và tiếng Việt. Nhờ đó cùng một kỹ năng được nhận diện thống nhất trên cả ba nguồn, ví dụ "học máy", "Machine Learning" và "ML" đều quy về Machine Learning.

### Trích xuất và chuẩn hóa kỹ năng ([extract.py](../src/skill_gap/extract.py))
- So khớp theo ranh giới từ: "PostgreSQL" không bị tính là SQL, "HTML" không bị tính là ML, "JavaScript" không bị tính là Java.
- Ưu tiên alias dài hơn: "Power BI" không bị tính thêm "BI", "Apache Spark" không bị tính thêm "Spark".
- Viết tắt ngắn (AI, BI, ML, AWS…) phân biệt hoa thường, để từ "ai" (đại từ) hay "tại" trong tiếng Việt không bị nhận nhầm là AI.
- Chuẩn hóa Unicode NFC cho tiếng Việt và bỏ qua giá trị rỗng/NaN.

## 2. Bước 4.1: Xu hướng kỹ năng toàn cầu

Dữ liệu vào là `wef_trends_cleaned.csv` (25 mục: nghề mới nổi, nghề suy giảm, kỹ năng cốt lõi, công nghệ).

| Tiêu chí | Cách tính |
| :--- | :--- |
| Mức độ quan trọng | `global_demand_level` quy đổi: Very High = 1, High = 0.75, Moderate = 0.5, Low = 0.25, Declining = 0 |
| Xu hướng tăng/giảm | Dấu của `growth_rate_pct`. Mức tăng trưởng được quy về thứ hạng phần trăm trong các mục tăng trưởng dương |
| Điểm của mục | `importance_score = 0.5 × mức quan trọng + 0.5 × thứ hạng tăng trưởng` |
| Liên hệ kỹ năng – nhóm nghề | Ánh xạ mục WEF sang kỹ năng (`WEF_ITEM_SKILLS`). Điểm của kỹ năng là điểm cao nhất trong các mục liên quan. Ghi lại danh sách mục và lĩnh vực liên quan |
| Lĩnh vực mới nổi | Mục thuộc *Emerging Jobs* hoặc *Technology Adoption* có tăng trưởng dương |

Phân mức: `global_level` là High nếu điểm ≥ 0.70, Medium nếu ≥ 0.45, còn lại là Low. Kỹ năng không có trong WEF được ghi là Unknown.

Kết quả: 18/25 mục ánh xạ được sang kỹ năng. Có 15 lĩnh vực mới nổi và 5 nghề suy giảm (Data Entry Clerk, Bank Teller…). Đầu ra nằm ở `global_trend_items.csv` và `global_skill_trends.csv`.

## 3. Bước 4.2: Nhu cầu kỹ năng tại Việt Nam

Quy trình:
1. Trích xuất kỹ năng từ `job_title`, `required_skills` và `job_description`.
2. Chuẩn hóa về tên kỹ năng chuẩn.
3. Đếm tần suất theo công thức:

$$Frequency_i = \sum_{j=1}^{N} I(skill_i \in job_j), \qquad share_i = \frac{Frequency_i}{N}$$

   Mỗi kỹ năng chỉ được tính **tối đa 1 lần cho một tin**, kể cả khi nó xuất hiện ở cả tiêu đề, danh sách kỹ năng lẫn mô tả.
4. Phân nhóm kỹ năng theo lĩnh vực (`vn_skill_groups.csv`) và theo ngành tuyển dụng (`vn_skill_by_industry.csv`).
5. Xác định xu hướng theo tháng (`vn_skill_monthly.csv`):
   - So sánh tỷ lệ tin chứa kỹ năng ở nửa đầu và nửa sau giai đoạn quan sát, dùng **kiểm định z hai tỷ lệ**.
   - Gắn nhãn *Increasing* (tăng) hoặc *Decreasing* (giảm) khi thay đổi tương đối ≥ 10% **và** p < 0.05.
   - Các trường hợp còn lại là *Stable*.
   - Nếu có ít hơn 3 tháng hoặc ít hơn 10 tin, gắn nhãn *Insufficient* (chưa đủ dữ liệu).

Phân mức: `vn_level` là High nếu kỹ năng xuất hiện trong ≥ 10% số tin, Medium nếu ≥ 3%, còn lại là Low.

Kết quả: 1.762 tin trong 5 tháng (01–05/2026), mọi tin đều trích được ít nhất một kỹ năng, tổng cộng 30 kỹ năng. Đứng đầu là Python (30,3%), Machine Learning (25,6%), Django (21,8%) và Data Warehouse (21,1%). **Không có kỹ năng nào có xu hướng tăng/giảm đạt ý nghĩa thống kê** (p nhỏ nhất là 0,077). Kết quả này khớp với việc dữ liệu được sinh ngẫu nhiên, đều theo thời gian (xem mục 8).

## 4. Bước 4.3: Thực trạng chương trình đào tạo

Dữ liệu vào là file đề cương (định dạng trong [README](../src/skill_gap/README.md)): tên học phần, mô tả, chuẩn đầu ra, mức chuyên sâu.

| Nội dung xem xét | Cách xác định |
| :--- | :--- |
| Kỹ năng có được đề cập không | Trích xuất từ tên học phần, mô tả và chuẩn đầu ra, không chỉ dựa vào tên ngành |
| Mức chuyên sâu | `depth_level` khai báo (1–3). Nếu để trống hoặc không hợp lệ thì suy luận từ từ khóa: "nâng cao / chuyên sâu / đồ án" → 3; "thực hành / xây dựng / triển khai" → 2; "nhập môn / cơ bản" → 1 |
| Độ tin cậy của bằng chứng | Kỹ năng chỉ được nhắc trong mô tả (không có trong tên học phần hay chuẩn đầu ra) bị giới hạn ở mức Cơ bản |
| Mức độ đáp ứng | Mức chuyên sâu cao nhất qua các học phần: Chưa tìm thấy / Cơ bản / Vận dụng / Chuyên sâu |
| Phạm vi khảo sát | Số chương trình, số học phần, cơ sở đào tạo, có phải dữ liệu mẫu không |

**Hiện repo chưa có đề cương thật.** File `data/reference/curriculum/curriculum_sample.csv` (18 học phần) là **dữ liệu mẫu minh họa** (`is_sample = 1`). Khi đọc file này, hệ thống tự hạ mức tin cậy của mọi nhận định xuống Low.

## 5. Bước 4.4: Xác định khoảng trống đào tạo

Các quy tắc được xét **theo thứ tự**; nhu cầu Việt Nam chỉ được tính là "cao" hoặc "đang tăng" khi có ≥ 10 tin:

| # | Điều kiện | Nhận định | Hướng đề xuất |
| :-: | :--- | :--- | :--- |
| 1 | Toàn cầu High, VN High, đào tạo **chưa tìm thấy** | Khoảng trống đào tạo đáng chú ý | Ưu tiên nghiên cứu chương trình mới |
| 2 | VN High, đào tạo chưa chuyên sâu (mức 0–2) | Thiếu hụt về chiều sâu đào tạo | Mức 0: bổ sung học phần mới; mức 1–2: học phần hoặc chương trình chuyên sâu |
| 3 | Toàn cầu High, VN đang tăng, đào tạo chưa chuyên sâu | Lĩnh vực có tiềm năng phát triển | Đề xuất chương trình đào tạo đón đầu |
| 4 | VN High, đào tạo chuyên sâu (mức 3) | Đào tạo đã đáp ứng tương đối *(bổ sung để bảng phân loại phủ đủ mọi trường hợp)* | Duy trì, cập nhật định kỳ |
| 5 | Còn lại, hoặc nhu cầu thấp hay thiếu bằng chứng | Chưa đủ cơ sở đề xuất | Tiếp tục theo dõi và thu thập dữ liệu |

Khi một kỹ năng thỏa cả quy tắc 2 và 3, quy tắc 2 được áp dụng trước vì nhu cầu hiện tại đã cao (là bằng chứng mạnh hơn xu hướng).

**Điểm ưu tiên** dùng để xếp hạng trong cùng một nhóm:
`0.35 × điểm toàn cầu + 0.35 × (tỷ lệ VN / tỷ lệ VN lớn nhất) + 0.15 × điểm xu hướng + 0.15 × (1 − mức chuyên sâu / 3)`.
Điểm của nhóm "Chưa đủ cơ sở" được nhân 0,5.

**Mức tin cậy** (High / Medium / Low) được tính từ:
- Số tin tuyển dụng nhắc tới kỹ năng: ≥ 50 tin là bằng chứng mạnh.
- Kỹ năng có dữ liệu toàn cầu hay không.
- Quy mô khảo sát chương trình: ≥ 20 học phần.

Dữ liệu chương trình là mẫu thì mức tin cậy luôn là Low. Mỗi dòng có thêm `scope_note` ghi rõ phạm vi khảo sát. Khi không tìm thấy kỹ năng, ghi chú nêu rõ: *"Không tìm thấy trong phạm vi khảo sát – điều này KHÔNG đồng nghĩa chương trình chưa tồn tại tại Việt Nam."*

### Kết quả minh họa (với đề cương mẫu)

| Nhận định | Số kỹ năng | Ví dụ (ưu tiên cao nhất) |
| :--- | :-: | :--- |
| Khoảng trống đào tạo đáng chú ý | 6 | AWS, Azure, GCP, Tableau, Artificial Intelligence, PyTorch |
| Thiếu hụt về chiều sâu đào tạo | 21 | Data Modeling, Machine Learning, Python, NLP, TensorFlow |
| Lĩnh vực có tiềm năng phát triển | 0 | Không có, vì không kỹ năng nào tăng có ý nghĩa thống kê |
| Đào tạo đã đáp ứng tương đối | 1 | Deep Learning |
| Chưa đủ cơ sở đề xuất | 14 | Generative AI & LLM, IoT, Cybersecurity (toàn cầu cao nhưng 0 tin tuyển dụng trong dữ liệu) |

Tất cả nhận định đều có độ tin cậy **Low** vì đề cương là dữ liệu mẫu.

## 6. Tích hợp hệ thống

| Thành phần | Nội dung |
| :--- | :--- |
| Data Warehouse | [dw_skill_gap.sql](../src/database/dw_skill_gap.sql): bảng `dw.fact_skill_gap`, các view `dw.v_bi_skill_gap` và `dw.v_bi_skill_gap_summary` |
| ETL | [etl_warehouse.py](../src/database/etl_warehouse.py): hàm `load_skill_gap_to_dw()` chạy ở cuối pipeline |
| Backend Django | `GET /api/skill-gap/?case=...&group=...&confidence=...&limit=50` (yêu cầu đăng nhập) |

## 7. Kiểm thử

`python -m pytest src/skill_gap/tests -v`: **81 kiểm thử, tất cả đều qua.** Các nhóm kiểm thử:
- **Trích xuất:** chống khớp nhầm (SQL/PostgreSQL, ML/HTML, Java/JavaScript, Excel/Excellent, "Ai"/"tại"), ưu tiên alias dài, tiếng Việt viết hoa, Unicode NFD, giá trị rỗng/NaN, tách danh sách theo `, ; | \n`.
- **4.2:** đếm mỗi tin một lần, tin trùng `job_id`, thiếu cột, DataFrame rỗng, ngày không hợp lệ, không có cột ngày hoặc ngành, xu hướng tăng/giảm có ý nghĩa, nhiễu, mẫu nhỏ, thiếu tháng, giá trị p.
- **4.1:** phân mức, mục suy giảm, mục chưa ánh xạ, lấy điểm cao nhất khi kỹ năng thuộc nhiều mục, mức hoặc tăng trưởng không hợp lệ.
- **4.3:** mức chuyên sâu khai báo và suy luận, giới hạn khi chỉ có trong mô tả, `depth_level` sai, thiếu file, cờ dữ liệu mẫu.
- **4.4:** cả 11 tổ hợp quy tắc, mức tin cậy, ghi chú phạm vi, sắp xếp.
- **Tích hợp:** chạy trên dữ liệu thật của repo, thiếu file bắt buộc, file UTF-8 có BOM, file nằm khác ổ đĩa, cột Python khớp bảng SQL, xử lý NaN/inf trước khi nạp vào DW.

**Lỗi phát hiện và đã sửa nhờ kiểm thử:**
1. Script bị dừng khi file đầu vào nằm khác ổ đĩa với repo trên Windows (lỗi `os.path.relpath`).
2. `split_skill_list` gộp ký tự xuống dòng thành dấu cách trước khi tách, nên "Git\nAWS" bị nhận thành một kỹ năng.

## 8. Hạn chế

1. **Dữ liệu VietJobs và WEF trong repo là dữ liệu mô phỏng** (sinh bởi `src/data_pipeline/collect_data.py`). Vì vậy các con số ở trên chỉ minh họa cách phương pháp hoạt động, không phản ánh thị trường thật.
2. Đề cương chương trình đào tạo là **dữ liệu mẫu**. Cần thu thập đề cương thật (tên học phần, mô tả, chuẩn đầu ra) của các trường cần khảo sát, rồi chạy với `--curriculum`.
3. Ánh xạ mục WEF sang kỹ năng và từ điển alias được nhóm xây dựng thủ công. Cần rà soát lại khi đổi nguồn dữ liệu (`validate_taxonomy()` kiểm tra tính nhất quán).
4. Các ngưỡng (10% / 3% / p < 0.05 / ≥ 10 tin…) nằm trong `GapConfig` và có thể điều chỉnh. Kết quả phân loại thay đổi theo các ngưỡng này.
5. Phần nạp dữ liệu vào PostgreSQL và API Django chưa được chạy thử trên database hay server thật. Hiện mới kiểm tra cú pháp và tính nhất quán cột.
