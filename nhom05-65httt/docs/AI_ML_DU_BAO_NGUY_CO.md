# Báo cáo AI & Machine Learning: Dự báo nguy cơ học viên không hoàn thành khóa học

- **Thành viên phụ trách:** Nguyễn Anh Quân (MSV: `2351160541`)
- **Vai trò:** AI & Machine Learning
- **Mã nguồn:** [src/ml/](../src/ml/)

---

## 1. Mục tiêu và chỉ tiêu

Theo đề cương (mục III.2.3 và IV.3):
- Xây dựng mô hình dự báo nguy cơ học viên không hoàn thành khóa học, sử dụng Random Forest hoặc XGBoost (nhóm so sánh thêm Logistic Regression và HistGradientBoosting).
- Phân nhóm nguy cơ **Thấp / Trung bình / Cao**.
- Chỉ tiêu nghiệm thu: **F1-score ≥ 0.75**.
- Tích hợp kết quả vào Data Warehouse, Superset và backend.

## 2. Định nghĩa bài toán

| Thành phần | Định nghĩa |
| :--- | :--- |
| Đơn vị dự báo | 1 học viên × 1 học phần × 1 đợt học |
| Nhãn `y = 1` | `final_result` ∈ {Fail, Withdrawn}, tức không hoàn thành |
| Nhãn `y = 0` | `final_result` ∈ {Pass, Distinction} |
| Thời điểm dự báo | Ngày **90** của khóa học (`cutoff_day`). Chỉ dùng log VLE và bài nộp có ngày ≤ 90 |
| Phạm vi | Học viên có ít nhất 1 bản ghi VLE hoặc 1 bài nộp **tính đến ngày 90** (1.480/3.000) |

**Chống rò rỉ nhãn:** cột `risk_level` trong `student_features_analytics.csv` được gán trực tiếp từ `final_result` (Withdrawn → High, Fail → Medium). Cột này **không** được dùng làm nhãn hay đặc trưng. Các cột tổng hợp toàn khóa (`total_clicks`, `avg_score`) cũng không dùng, vì chứa thông tin sau thời điểm dự báo.

## 3. Đặc trưng ([features.py](../src/ml/features.py))

| Nhóm | Đặc trưng |
| :--- | :--- |
| Nhân khẩu học | `code_module`, `gender`, `region`, `highest_education`, `imd_band`, `age_band`, `disability`, `num_of_prev_attempts`, `studied_credits` |
| Tương tác VLE (≤ cutoff) | tổng click, số ngày hoạt động, số bản ghi, click/ngày, ngày hoạt động cuối, click theo 6 loại tài nguyên |
| Bài đánh giá (≤ cutoff) | số bài đến hạn, số bài đã nộp, tỷ lệ nộp, điểm TB, điểm thấp nhất, điểm có trọng số, số bài nộp trễ, độ trễ TB |

Tiền xử lý: điền giá trị thiếu bằng trung vị và thêm cột đánh dấu thiếu; mã hóa one-hot cho biến phân loại; chuẩn hóa thang đo (chỉ cho Logistic Regression).

## 4. Phương pháp huấn luyện và đánh giá ([train_risk_model.py](../src/ml/train_risk_model.py))

1. Chia train/test theo tỷ lệ 80/20, phân tầng theo nhãn, `random_state = 42`.
2. Chạy 5-fold Stratified Cross-Validation trên tập train cho từng mô hình. Xác suất out-of-fold được dùng để chọn **ngưỡng quyết định tối ưu F1**.
3. Chọn mô hình có F1 cross-validation cao nhất, rồi đánh giá một lần trên tập test.
4. Dùng một luật thủ công làm baseline: tỷ lệ nộp bài < 50% **hoặc** điểm TB < 40.
5. **Hiệu chỉnh xác suất (calibration)** cho mô hình được chọn: so sánh 3 phương án *không hiệu chỉnh / sigmoid / isotonic* (`CalibratedClassifierCV`, 5-fold) bằng Brier score trên xác suất OOF của tập train; chọn phương án có Brier thấp nhất, rồi chọn lại ngưỡng tối ưu F1 trên OOF của mô hình đã hiệu chỉnh. Tập test chỉ dùng để báo cáo.
6. Đo permutation importance (theo ROC-AUC) trên tập test.
7. Vẽ early-warning curve: huấn luyện lại ở các mốc ngày 30 / 60 / 90 / 120 / 150 / 240.

## 5. Kết quả (cutoff = ngày 90)

### 5.1. So sánh mô hình

| Mô hình | F1 (CV) | ROC-AUC (CV) | Ngưỡng | F1 (test) | Precision (test) | Recall (test) | ROC-AUC (test) |
| :--- | :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| Logistic Regression | 0.9395 | 0.9855 | 0.34 | 0.9206 | 0.8855 | 0.9587 | 0.9874 |
| Random Forest | 0.9612 | 0.9940 | 0.72 | 0.9750 | 0.9832 | 0.9669 | 0.9963 |
| **HistGradientBoosting (chọn)** | **0.9740** | **0.9959** | **0.73** | **0.9876** | **0.9917** | **0.9835** | **0.9988** |
| Luật baseline | – | – | – | 0.7184 | 0.8706 | 0.6116 | – |

Bảng trên so sánh các thuật toán trước khi hiệu chỉnh xác suất (tập test n = 296).

### 5.2. Hiệu chỉnh xác suất (HistGradientBoosting)

| Phương án | Brier (CV) | Log-loss (CV) | Ngưỡng | Brier (test) | Log-loss (test) | F1 (test) |
| :--- | :-: | :-: | :-: | :-: | :-: | :-: |
| Không hiệu chỉnh | 0.0202 | 0.1375 | 0.73 | 0.0097 | 0.0667 | 0.9876 |
| **Sigmoid (chọn)** | **0.0178** | **0.0754** | **0.28** | **0.0105** | **0.0526** | **0.9796** |
| Isotonic | 0.0181 | 0.0680 | 0.40 | 0.0114 | 0.0500 | 0.9796 |

Phương án được chọn theo Brier trên CV của tập train (sigmoid tốt nhất: 0.0178 so với 0.0202 khi không hiệu chỉnh). Trên tập test, log-loss giảm (0.0667 → 0.0526) nhưng Brier tăng nhẹ (0.0097 → 0.0105) và F1 giảm nhẹ (0.9876 → 0.9796). Với tập test chỉ 296 học viên, các chênh lệch này nhỏ; nhóm giữ nguyên quy tắc chọn trên CV để không dùng tập test vào việc ra quyết định. Mục đích của hiệu chỉnh là xác suất đáng tin hơn, vì mức High/Medium/Low được chia theo giá trị xác suất.

Mô hình cuối (HistGradientBoosting + sigmoid, ngưỡng 0.28) trên tập test (n = 296): F1 = 0.9796, Precision = 0.9677, Recall = 0.9917, ROC-AUC = 0.9986. Ma trận nhầm lẫn: TN = 171, FP = 4, FN = 1, TP = 120.
Tỷ lệ phát hiện theo kết quả thực tế: Withdrawn 100%, Fail 98,7%. Tỷ lệ cảnh báo nhầm: Pass 2,9%, Distinction 0%.

**→ Đạt chỉ tiêu F1 ≥ 0.75.**

### 5.3. Early-warning curve

| Mốc ngày | Mô hình tốt nhất | F1 (test) | ROC-AUC (test) |
| :-: | :--- | :-: | :-: |
| 30 | Random Forest | 0.7778 | 0.8874 |
| 60 | Random Forest | 0.9148 | 0.9760 |
| 90 | HistGradientBoosting | 0.9876 | 0.9988 |
| 120 | HistGradientBoosting | 0.9959 | 0.9998 |
| 150 | HistGradientBoosting | 0.9878 | 0.9999 |
| 240 | HistGradientBoosting | 0.9921 | 1.0000 |

Ngày 90 là mốc cân bằng giữa dự báo sớm và độ chính xác. Ở ngày 30 (mới có 1 bài TMA), F1 = 0.78, vừa đạt chỉ tiêu. Các giá trị của curve dùng mô hình chưa hiệu chỉnh, phạm vi học viên tính theo từng mốc ngày.

### 5.4. Đặc trưng quan trọng nhất

`asm_avg_score` (điểm TB) > `asm_min_score` > `asm_submitted` (số bài đã nộp). Các đặc trưng nhân khẩu học và VLE gần như không đóng góp.

## 6. Phân nhóm nguy cơ và kết quả dự báo ([predict_risk.py](../src/ml/predict_risk.py))

| Mức | Điều kiện |
| :--- | :--- |
| High | xác suất ≥ 0.60 |
| Medium | 0.30 ≤ xác suất < 0.60 |
| Low | xác suất < 0.30 |
| Insufficient Data | Học viên chưa có log VLE hoặc bài nộp nào tính đến ngày 90; mô hình không dự báo |

### 6.1. Dự báo out-of-fold (mặc định)

Học viên trong dữ liệu đều đã có kết quả cuối khóa, và mô hình triển khai được huấn luyện trên chính các học viên này. Nếu dùng mô hình đó để dự báo lại họ (in-sample), mô hình chỉ "nhớ lại" nhãn: kiểm tra trên bản cũ cho **F1 = 1.0000** trên toàn bộ học viên trong phạm vi, tức dashboard hiển thị một độ chính xác không có thật.

`predict_risk.py` vì vậy mặc định chạy chế độ `--mode oof`: chia 1.480 học viên trong phạm vi thành 5 fold (stratified, `random_state = 42`), mỗi fold được dự báo bởi mô hình (cùng cấu hình, đã hiệu chỉnh) huấn luyện trên 4 fold còn lại. Mỗi học viên được dự báo bởi một mô hình chưa từng thấy họ. Chế độ `--mode deploy` dùng mô hình đã huấn luyện trên toàn bộ dữ liệu, dành cho khóa mới chưa có kết quả. Cột `prediction_mode` ghi rõ chế độ (`out_of_fold` / `deployed_model` / `not_scored`).

| Dự báo trên học viên trong phạm vi | n | F1 | Precision | Recall | ROC-AUC | Brier |
| :--- | :-: | :-: | :-: | :-: | :-: | :-: |
| Cũ: in-sample, chưa hiệu chỉnh | 1.500 | 1.0000 | 1.0000 | 1.0000 | 1.0000 | 0.0000 |
| **Mới: out-of-fold, đã hiệu chỉnh** | **1.480** | **0.9712** | **0.9641** | **0.9785** | **0.9976** | **0.0152** |

### 6.2. Kết quả

Đầu ra là `data/processed/ml/student_risk_predictions.csv` (3.000 dòng): High 597, Medium 13, Low 870, Insufficient Data 1.520.

| Mức dự báo \ Kết quả thực tế | Distinction | Pass | Fail | Withdrawn |
| :--- | :-: | :-: | :-: | :-: |
| High | 0 | 10 | 331 | 256 |
| Medium | 2 | 7 | 2 | 2 |
| Low | 212 | 645 | 11 | 2 |

Mức Medium chỉ có 13 học viên vì dữ liệu mô phỏng gần như tách bạch hai nhóm (xem mục 8). Nhóm không ép chia mức theo phân vị, vì như vậy sẽ tạo ra một nhóm "trung bình" không phản ánh xác suất thật.

### 6.3. Lý do cảnh báo và gợi ý can thiệp ([explain_risk.py](../src/ml/explain_risk.py))

Mỗi học viên trong phạm vi mô hình có tối đa 3 lý do, xuất ra `data/processed/ml/student_risk_explanations.csv` (1.480 dòng).

- **Cách tính (ablation theo nhóm đặc trưng):** đặc trưng được gom thành 8 nhóm (điểm thấp, nộp ít bài, nộp trễ, ít tương tác, ngừng truy cập sớm, lịch sử học tập, nhân khẩu học, học phần). Đóng góp của một nhóm = xác suất nguy cơ thật − xác suất khi thay nhóm đó bằng hồ sơ của một học viên hoàn thành điển hình (trung vị/mode của học viên hoàn thành trong tập huấn luyện của fold).
- **Nhất quán với dự báo:** mỗi học viên được giải thích bằng đúng mô hình fold đã sinh xác suất out-of-fold của họ; xác suất tái tạo khớp hoàn toàn với `risk_probability` (sai lệch tối đa 0).
- **Ngưỡng:** chỉ coi là lý do nếu nhóm làm tăng xác suất ít nhất 5 điểm %.
- **Gợi ý can thiệp:** chỉ cho học viên High/Medium, lấy theo lý do hành vi học tập quan trọng nhất (ví dụ điểm thấp → phụ đạo; nộp ít bài → nhắc nộp, xem xét gia hạn). Lý do không thay đổi được (nhân khẩu học, học phần) không sinh gợi ý riêng; khi đó dùng gợi ý chung "cố vấn học tập trao đổi với học viên".

Kết quả trên 610 học viên High/Medium:

| Lý do chính | Số học viên | Gợi ý can thiệp |
| :--- | :-: | :--- |
| Điểm bài đánh giá thấp | 522 | Phụ đạo, ôn tập lại nội dung các bài đánh giá điểm thấp |
| Nộp ít bài đánh giá | 83 | Liên hệ nhắc nộp bài còn thiếu; xem xét gia hạn |
| Không có lý do nổi bật | 5 | Cố vấn học tập trao đổi với học viên |

487 học viên chỉ có 1 lý do, 79 có 2 và 39 có 3. Kết quả phản ánh dữ liệu mô phỏng (điểm số được sinh theo `final_result`).

**Lưu ý:** lý do là tương quan mà mô hình học được, không phải quan hệ nhân quả. Gợi ý can thiệp cần cố vấn học tập xác nhận trước khi áp dụng.

## 7. Tích hợp hệ thống

| Thành phần | Nội dung |
| :--- | :--- |
| Data Warehouse | Bảng `dw.fact_risk_prediction` định nghĩa trong [dw_star_schema.sql](../src/database/dw_star_schema.sql). [dw_ml_risk_predictions.sql](../src/database/dw_ml_risk_predictions.sql) tạo view `dw.v_bi_ml_risk_predictions` (dự báo kèm kết quả thực tế để đối chiếu) và `dw.v_bi_ml_risk_summary` (phân bố mức nguy cơ theo học phần); tệp này chỉ tạo view, chạy lại không xóa dữ liệu |
| Danh sách cảnh báo sớm | `dw.v_bi_high_risk_students` và các cột `high/medium/low_risk_students` của `dw.v_bi_academic_kpi` ([dw_views_academic.sql](../src/database/dw_views_academic.sql)) lấy mức nguy cơ từ mô hình ML (phiên bản mới nhất), không lấy từ `fact_ket_qua_hoc_tap.risk_level` vì cột đó gán từ `final_result` cuối khóa. Lượt học chưa có dự báo hiển thị `Not Predicted` |
| ETL | [etl_warehouse.py](../src/database/etl_warehouse.py): hàm `load_risk_predictions_to_dw()` chạy ở cuối pipeline |
| Backend Django | `GET /api/ml/risk-predictions/?level=High&module=AAA&limit=100` (kèm các cột `reason_*` và `suggested_action` nếu đã chạy `explain_risk.py`) và `GET /api/ml/risk-model-report/` (yêu cầu đăng nhập). Thẻ "Học viên nguy cơ cao" ở trang chủ đếm theo dự báo ML |
| Trang web Dự báo nguy cơ (`/dashboard/du-bao-nguy-co/`) | Thẻ tổng quan 4 mức nguy cơ (bấm để lọc); khung "Vì sao học viên bị cảnh báo?" (lý do chính và gợi ý can thiệp, bấm để lọc); khung "Mô hình đáng tin đến đâu?" (recall, precision, F1, ROC-AUC diễn giải bằng lời, cảnh báo về dữ liệu mô phỏng, phần "Chi tiết kỹ thuật" thu gọn gồm ma trận nhầm lẫn, early-warning curve, hiệu chỉnh xác suất); bảng học viên có cột "Lý do chính", bấm vào dòng để xem toàn bộ lý do và gợi ý can thiệp; khung "Kiểm chứng mô hình" với 4 tab: kết quả trên OULAD gốc (F1 theo ngày dự báo so với chỉ tiêu), so sánh mô hình với luật đơn giản, đặc trưng quan trọng nhất, tỷ lệ phát hiện theo kết quả thực tế. `GET /api/ml/risk-model-report/` trả thêm khóa `real_oulad`. CSS riêng trong `static/css/ml_risk.css` |
| Superset (Dashboard 1) | Dataset `v_bi_ml_risk_predictions`, `v_bi_ml_risk_summary`. Biểu đồ: KPI số lượt học nguy cơ cao (ML), donut phân bố mức nguy cơ, cột chồng mức nguy cơ theo học phần, cột đối chiếu dự báo với kết quả thực tế. Bảng cảnh báo sớm lọc `High`/`Medium` và sắp theo xác suất |

Kiểm thử:

```bash
python -m pytest src/ml/tests -v          # mô hình ML: chống rò rỉ, phân mức, out-of-fold, cột đầu ra, calibration
python -m pytest src/bi/tests -v          # kiểm tra tĩnh YAML Superset và SQL (không cần DB)
# kiểm thử tích hợp trên PostgreSQL thật (tự tạo và xóa database tạm)
TEST_PG_ADMIN_DSN=postgresql://postgres:postgrespassword@127.0.0.1:55432/postgres python -m pytest src/database/tests -v
```

Thứ tự chạy:

```bash
python src/data_pipeline/run_pipeline.py     # dữ liệu sạch
python src/ml/train_risk_model.py            # huấn luyện + đánh giá
python src/ml/predict_risk.py                # dự báo
python src/ml/explain_risk.py                # lý do cảnh báo + gợi ý can thiệp
python src/database/etl_warehouse.py         # nạp DW + views
```

## 8. Hạn chế

1. **Dữ liệu OULAD trong hệ thống là dữ liệu mô phỏng** (`src/data_pipeline/collect_data.py`). Khi sinh dữ liệu, điểm số và số click đã được gán theo `final_result` (Pass/Distinction quanh 78 điểm, Fail/Withdrawn quanh 38 điểm; Withdrawn có 0–8 click). Vì vậy F1 ≈ 0.98 phản ánh cách sinh dữ liệu, **không** phản ánh hiệu năng thật. Trên OULAD gốc, F1 tại ngày 90 chỉ đạt 0,718 (mục 9).
2. 1.520/3.000 học viên chưa có dữ liệu hành vi đến ngày 90 nên không được dự báo.
3. Trên dữ liệu thật, chỉ tiêu F1 ≥ 0,75 chỉ đạt từ ngày 120 trở đi; tại ngày 90 cần chấp nhận F1 ≈ 0,72 hoặc bổ sung đặc trưng.
4. Hướng tiếp theo: thêm đặc trưng xu hướng theo tuần (click và điểm tăng/giảm), số ngày kể từ lần truy cập cuối; thử XGBoost (`pip install xgboost`; script tự động đưa vào so sánh).

## 9. Thí nghiệm trên OULAD gốc ([real_oulad_experiment.py](../src/ml/experiments/real_oulad_experiment.py))

Mục đích: có con số hiệu năng trung thực, vì dữ liệu mô phỏng cho F1 quá cao. Thí nghiệm dùng đúng đặc trưng, cách chọn mô hình, chọn ngưỡng và hiệu chỉnh xác suất của mô hình đang triển khai. Thí nghiệm **không** thay mô hình, file dự báo hay Data Warehouse.

- **Dữ liệu:** OULAD gốc (Kuzilek et al., 2017; CC BY 4.0; UCI ML Repository id 349), 32.593 lượt đăng ký, 10,6 triệu bản ghi VLE. Dữ liệu (khoảng 450 MB) không đưa vào repo; cách tải ghi ở đầu script.
- **Khác biệt xử lý:** `activity_type` ghép từ `vle.csv`; học viên đã hủy đăng ký trước hoặc đúng ngày dự báo bị loại (tại thời điểm đó nhà trường đã biết họ rút, giữ lại sẽ làm kết quả đẹp giả).
- **Kết quả:** `src/ml/reports/real_oulad/real_oulad_summary.csv` và `real_oulad_evaluation.json`.

| Ngày dự báo | Học viên trong phạm vi | Tỷ lệ không hoàn thành | Mô hình tốt nhất | F1 | Precision | Recall | ROC-AUC | Brier | F1 luật đơn giản* | Đạt F1 ≥ 0,75 |
| :-: | :-: | :-: | :--- | :-: | :-: | :-: | :-: | :-: | :-: | :-: |
| 30 | 26.741 | 42,9% | HistGradientBoosting + isotonic | 0,684 | 0,594 | 0,808 | 0,788 | 0,182 | 0,444 | Không |
| 60 | 25.879 | 40,6% | HistGradientBoosting + sigmoid | 0,700 | 0,680 | 0,720 | 0,829 | 0,161 | 0,383 | Không |
| **90** | **25.130** | **38,8%** | **HistGradientBoosting + sigmoid** | **0,718** | **0,682** | **0,757** | **0,852** | **0,146** | **0,396** | **Không** |
| 120 | 24.375 | 36,9% | RandomForest + isotonic | 0,758 | 0,747 | 0,769 | 0,888 | 0,123 | 0,437 | Có |

\* Luật đơn giản: nguy cơ nếu nộp dưới 50% số bài đến hạn hoặc điểm TB dưới 40.

So với dữ liệu mô phỏng tại ngày 90 (F1 0,980; ROC-AUC 0,999), trên dữ liệu thật:

1. **F1 giảm còn 0,718**, chưa đạt chỉ tiêu 0,75. Ma trận nhầm lẫn trên 5.026 học viên test: bắt đúng 1.477 ca, bỏ sót 474, báo nhầm 688.
2. **Mô hình vẫn có giá trị:** F1 gần gấp đôi luật đơn giản (0,396). Luật đơn giản có precision cao (0,861) nhưng chỉ bắt được 26% ca thật.
3. **Ba mô hình gần như ngang nhau** (F1 test 0,716–0,719). Giới hạn nằm ở đặc trưng, không phải ở thuật toán.
4. **Hiệu chỉnh xác suất vẫn có ích:** sigmoid giảm Brier từ 0,153 xuống 0,146 và log-loss từ 0,466 xuống 0,449.
5. **Tỷ lệ phát hiện theo kết quả thực tế (ngày 90):** Fail 78%, Withdrawn 70%; nhưng 27% học viên Pass cũng bị cảnh báo. Giảng viên cần coi đây là danh sách cần kiểm tra, không phải kết luận.
6. **Cảnh báo càng muộn càng chính xác:** F1 tăng từ 0,684 (ngày 30) lên 0,758 (ngày 120). Nhà trường phải đánh đổi giữa cảnh báo sớm và độ chính xác.

Đã khắc phục: dự báo in-sample (nay là out-of-fold, mục 6.1); xác suất chưa hiệu chỉnh và mức Medium trống (nay hiệu chỉnh sigmoid, mục 5.2); phạm vi mô hình từng xét log của cả khóa, nay chỉ xét dữ liệu đến ngày 90 (20 học viên chỉ có hoạt động sau ngày 90 chuyển sang Insufficient Data).
