"""
Sinh dự báo nguy cơ không hoàn thành khóa học cho toàn bộ học viên (batch scoring).
Phụ trách: Nguyễn Anh Quân - 2351160541 (AI & Machine Learning, Nhóm 05)

Đầu ra: data/processed/ml/student_risk_predictions.csv
    - risk_probability : xác suất không hoàn thành (0-1), đã hiệu chỉnh (calibration) nếu
                         train_risk_model.py chọn hiệu chỉnh
    - predicted_label  : 1 nếu risk_probability >= ngưỡng quyết định của model
    - predicted_risk_level : High (>=0.60) / Medium (0.30-0.60) / Low (<0.30)
                             / Insufficient Data (học viên chưa có log hành vi)
    - prediction_mode  : out_of_fold / deployed_model / not_scored
Tệp này được ETL Data Warehouse nạp vào dw.fact_risk_prediction (xem
src/database/dw_ml_risk_predictions.sql và etl_warehouse.py).

Hai chế độ:
    --mode oof (mặc định): dùng cho học viên ĐÃ có kết quả (dữ liệu lịch sử, demo dashboard).
        Dự báo bằng 5-fold cross-validation: mỗi học viên được dự báo bởi một mô hình
        KHÔNG được huấn luyện trên chính học viên đó (out-of-fold). Tránh dự báo in-sample
        (mô hình "nhớ" lại nhãn của học viên đã học).
    --mode deploy: dùng mô hình đã huấn luyện trên toàn bộ dữ liệu để chấm điểm học viên
        của khóa MỚI (chưa có final_result).

Chạy:
    python src/ml/predict_risk.py
    python src/ml/predict_risk.py --mode deploy
"""

import argparse
import os
import sys

import joblib
import numpy as np
import pandas as pd
import sklearn
from sklearn.base import clone
from sklearn.model_selection import StratifiedKFold

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from features import BASE_DIR, build_feature_table, configure_utf8_console  # noqa: E402

ML_DIR = os.path.dirname(os.path.abspath(__file__))
MODEL_PATH = os.path.join(ML_DIR, "models", "risk_model.joblib")
OUTPUT_DIR = os.path.join(BASE_DIR, "data", "processed", "ml")
OUTPUT_CSV = os.path.join(OUTPUT_DIR, "student_risk_predictions.csv")
TARGET = "target_not_completed"
SEED = 42
OOF_FOLDS = 5

# Các cột ETL (etl_warehouse.load_risk_predictions_to_dw) và API backend đang đọc.
# Chỉ được THÊM cột mới ở cuối, không đổi tên/xóa các cột này.
OUTPUT_COLUMNS = [
    "code_module", "code_presentation", "id_student", "has_behaviour_data",
    "vle_total_clicks", "vle_active_days", "asm_submitted", "asm_due", "asm_avg_score",
    "risk_probability", "predicted_label", "predicted_risk_level",
    "cutoff_day", "model_name", "model_version",
    "prediction_mode",
]

MODE_OOF = "out_of_fold"
MODE_DEPLOY = "deployed_model"
MODE_NOT_SCORED = "not_scored"


def risk_band(p: float) -> str:
    if p >= 0.60:
        return "High"
    if p >= 0.30:
        return "Medium"
    return "Low"


def load_bundle(path: str = MODEL_PATH) -> dict:
    if not os.path.exists(path):
        raise FileNotFoundError(f"Chưa có model tại {path}. Chạy train_risk_model.py trước.")
    bundle = joblib.load(path)
    trained_with = bundle["metadata"].get("sklearn_version")
    if trained_with and trained_with != sklearn.__version__:
        print(f"[!] Model huấn luyện bằng scikit-learn {trained_with}, đang dùng {sklearn.__version__}. "
              f"Cài đúng phiên bản (src/ml/requirements.txt) hoặc chạy lại train_risk_model.py.")
    return bundle


def load_model(path: str = MODEL_PATH):
    bundle = load_bundle(path)
    return bundle["model"], bundle["metadata"]


def out_of_fold_proba(estimator, X: pd.DataFrame, y: np.ndarray,
                      n_splits: int = OOF_FOLDS, seed: int = SEED) -> np.ndarray:
    """Xác suất lớp 1 cho từng dòng, sinh bởi mô hình huấn luyện trên các fold KHÁC."""
    proba = np.full(len(X), np.nan)
    cv = StratifiedKFold(n_splits=n_splits, shuffle=True, random_state=seed)
    for train_idx, test_idx in cv.split(X, y):
        model = clone(estimator).fit(X.iloc[train_idx], y[train_idx])
        proba[test_idx] = model.predict_proba(X.iloc[test_idx])[:, 1]
    return proba


def predict(df: pd.DataFrame, model, meta: dict, estimator=None, mode: str = "oof") -> pd.DataFrame:
    """Sinh bảng dự báo.

    mode="oof": cần `estimator` (chưa huấn luyện) và cột nhãn TARGET trong df.
    mode="deploy": dùng `model` đã huấn luyện.
    """
    feats = meta["numeric_features"] + meta["categorical_features"]
    out = df[OUTPUT_COLUMNS[:9]].copy()
    in_scope = df["has_behaviour_data"].values == 1

    proba = np.full(len(df), np.nan)
    if mode == "oof":
        if estimator is None:
            raise ValueError("mode='oof' cần estimator chưa huấn luyện (bundle['estimator']).")
        scope = df.loc[in_scope]
        proba[in_scope] = out_of_fold_proba(estimator, scope[feats], scope[TARGET].values)
        scored_mode = MODE_OOF
    elif mode == "deploy":
        if in_scope.any():
            proba[in_scope] = model.predict_proba(df.loc[in_scope, feats])[:, 1]
        scored_mode = MODE_DEPLOY
    else:
        raise ValueError(f"mode không hợp lệ: {mode}")

    # Nhãn và mức nguy cơ tính từ đúng giá trị xác suất (đã làm tròn) được ghi ra CSV
    proba = np.round(proba, 4)
    out["risk_probability"] = np.where(in_scope, proba, np.nan)
    out["predicted_label"] = np.where(
        in_scope, (np.nan_to_num(proba) >= meta["decision_threshold"]).astype(int), -1)
    out["predicted_risk_level"] = [risk_band(p) if s else "Insufficient Data"
                                   for p, s in zip(proba, in_scope)]
    out["cutoff_day"] = meta["cutoff_day"]
    out["model_name"] = meta["model_name"]
    out["model_version"] = meta["model_version"]
    out["prediction_mode"] = np.where(in_scope, scored_mode, MODE_NOT_SCORED)
    return out[OUTPUT_COLUMNS]


def main():
    configure_utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", choices=["oof", "deploy"], default="oof",
                    help="oof: dự báo out-of-fold cho học viên đã có kết quả (mặc định); "
                         "deploy: chấm điểm bằng mô hình đã huấn luyện cho khóa mới.")
    args = ap.parse_args()

    bundle = load_bundle()
    meta = bundle["metadata"]
    estimator = bundle.get("estimator")
    if args.mode == "oof" and estimator is None:
        raise SystemExit("Model cũ chưa có 'estimator'. Chạy lại src/ml/train_risk_model.py.")

    df = build_feature_table(cutoff_day=meta["cutoff_day"])
    out = predict(df, bundle["model"], meta, estimator=estimator, mode=args.mode)
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    out.to_csv(OUTPUT_CSV, index=False)
    print(f"[OK] Đã dự báo {len(out)} học viên ({args.mode}) -> {OUTPUT_CSV}")
    print(out["predicted_risk_level"].value_counts().to_string())


if __name__ == "__main__":
    main()
