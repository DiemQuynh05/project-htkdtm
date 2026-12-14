# Module AI & Machine Learning – Dự báo nguy cơ không hoàn thành khóa học

Phụ trách: Nguyễn Anh Quân (2351160541). Tài liệu chi tiết: [docs/AI_ML_DU_BAO_NGUY_CO.md](../../docs/AI_ML_DU_BAO_NGUY_CO.md)

## Cấu trúc

| Tệp | Chức năng |
| :--- | :--- |
| `features.py` | Tạo đặc trưng từ `data/processed/oulad/` theo mốc ngày `cutoff_day` |
| `train_risk_model.py` | Huấn luyện, so sánh, chọn mô hình, hiệu chỉnh xác suất (calibration), đánh giá, lưu model và báo cáo |
| `predict_risk.py` | Chấm điểm toàn bộ học viên (mặc định out-of-fold), xuất `data/processed/ml/student_risk_predictions.csv` |
| `explain_risk.py` | Lý do cảnh báo (tối đa 3 nhóm đặc trưng) và gợi ý can thiệp cho từng học viên, xuất `data/processed/ml/student_risk_explanations.csv` |
| `experiments/real_oulad_experiment.py` | Chạy lại toàn bộ đánh giá trên OULAD gốc (tải riêng), kết quả trong `reports/real_oulad/` |
| `tests/` | Kiểm thử pytest: chống rò rỉ, phân mức, out-of-fold, cột đầu ra, calibration |
| `models/` | `risk_model.joblib` + `model_metadata.json` |
| `reports/` | `model_evaluation.json`, `model_comparison.csv`, `early_warning_curve.csv`, `feature_importance.csv` |

## Chạy

Chạy từ thư mục `nhom05-65httt`:

```bash
pip install -r src/ml/requirements.txt
python src/ml/train_risk_model.py            # mặc định cutoff = ngày 90
python src/ml/predict_risk.py                # out-of-fold cho học viên đã có kết quả
# python src/ml/predict_risk.py --mode deploy  # chấm điểm khóa mới bằng mô hình triển khai
python src/ml/explain_risk.py                # lý do cảnh báo + gợi ý can thiệp
python -m pytest src/ml/tests -v
python src/database/etl_warehouse.py         # nạp dự báo vào dw.fact_risk_prediction (cần PostgreSQL)
```

Tham số: `--cutoff 60` để huấn luyện mô hình cảnh báo sớm hơn; `--curve 30,60,90` để chọn các mốc đánh giá.

`risk_model.joblib` phụ thuộc phiên bản scikit-learn đã dùng khi huấn luyện (ghi trong `model_metadata.json`). Nếu khác phiên bản, hãy chạy lại `train_risk_model.py`.

**Sau mỗi lần chạy lại `train_risk_model.py`:** `model_version` đổi theo thời gian huấn luyện, nên phải chạy lại `predict_risk.py`, `explain_risk.py` rồi `etl_warehouse.py`. Nếu không, Data Warehouse/Superset vẫn hiển thị phiên bản dự báo cũ.

## Kiểm thử

Chạy từ thư mục `nhom05-65httt`. Thêm `-rs` để pytest in lý do của các test bị bỏ qua (skipped).

| Lệnh | Nội dung | Điều kiện |
| :--- | :--- | :--- |
| `python -m pytest src/ml/tests -v -rs` | Chống rò rỉ dữ liệu, phân mức, out-of-fold, cột đầu ra, calibration, artefact thật | 2 test artefact bị bỏ qua nếu chưa chạy train/predict |
| `python -m pytest src/bi/tests -v` | YAML Superset (dataset/chart/dashboard của Dashboard 1) khớp với SQL | Không cần DB |
| `python -m pytest src/database/tests -v -rs` | View ML và danh sách cảnh báo trên PostgreSQL thật | **Bị bỏ qua toàn bộ nếu chưa đặt `TEST_PG_ADMIN_DSN`**; cần thêm `psycopg` |

Bật kiểm thử PostgreSQL (PowerShell). Test tự tạo và xóa database tạm `htkdtm_test_*`, không đụng vào `training_analytics`:

```powershell
cd nhom05-65httt\src\bi; docker compose up -d postgres; cd ..\..
$env:TEST_PG_ADMIN_DSN = "postgresql://postgres:postgrespassword@127.0.0.1:55432/postgres"
python -m pytest src/database/tests -v -rs
```

Kết quả "skipped" **không** có nghĩa là đạt: kiểm tra dòng tổng kết phải là `12 passed`.
