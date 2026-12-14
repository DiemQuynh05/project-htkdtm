"""
Kiểm thử module dự báo nguy cơ không hoàn thành khóa học (src/ml).
Chạy (từ thư mục nhom05-65httt):  python -m pytest src/ml/tests -v

Nhóm kiểm thử:
1. Chống rò rỉ dữ liệu: đặc trưng chỉ dùng log/bài nộp có ngày <= cutoff_day,
   không dùng cột suy ra từ kết quả cuối khóa.
2. Phân mức nguy cơ và ngưỡng.
3. Dự báo out-of-fold: không học viên nào được dự báo bởi mô hình đã thấy chính họ.
4. Hợp đồng đầu ra: CSV giữ đủ các cột mà ETL Data Warehouse và API backend đang đọc.
5. Hiệu chỉnh xác suất (calibration).
6. Kiểm tra artefact thật (model + CSV) nếu đã chạy train/predict.
"""

import json
import os

import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.base import BaseEstimator, ClassifierMixin

import features
import predict_risk
import train_risk_model
from features import CATEGORICAL_FEATURES, NUMERIC_FEATURES, build_feature_table
from predict_risk import OUTPUT_COLUMNS, out_of_fold_proba, predict, risk_band

KEY = ["code_module", "code_presentation", "id_student"]

# ============================================================================ dữ liệu giả lập


def _write_oulad(tmp_path, info, vle, stu_asm, asm):
    for name, frame in {
        "studentInfo_cleaned.csv": info,
        "studentVle_cleaned.csv": vle,
        "studentAssessment_cleaned.csv": stu_asm,
        "assessments_cleaned.csv": asm,
    }.items():
        pd.DataFrame(frame).to_csv(tmp_path / name, index=False)
    return str(tmp_path)


def _info_row(sid, result="Pass", module="AAA"):
    return {"code_module": module, "code_presentation": "2026B", "id_student": sid,
            "gender": "M", "region": "R1", "highest_education": "HE", "imd_band": "10-20%",
            "age_band": "0-35", "num_of_prev_attempts": 0, "studied_credits": 60,
            "disability": "N", "final_result": result}


@pytest.fixture
def oulad_dir(tmp_path):
    info = [_info_row(1, "Pass"), _info_row(2, "Withdrawn"), _info_row(3, "Fail"),
            _info_row(4, "Distinction")]
    vle = [
        # học viên 1: 5 click trước mốc, 1000 click SAU mốc 90 (không được tính)
        {"code_module": "AAA", "code_presentation": "2026B", "id_student": 1,
         "id_site": 1, "date": 10, "sum_click": 5, "activity_type": "quiz"},
        {"code_module": "AAA", "code_presentation": "2026B", "id_student": 1,
         "id_site": 2, "date": 100, "sum_click": 1000, "activity_type": "resource"},
        # học viên 2: chỉ có log SAU mốc
        {"code_module": "AAA", "code_presentation": "2026B", "id_student": 2,
         "id_site": 1, "date": 150, "sum_click": 7, "activity_type": "quiz"},
        # học viên 3: 2 ngày hoạt động trước mốc
        {"code_module": "AAA", "code_presentation": "2026B", "id_student": 3,
         "id_site": 1, "date": 20, "sum_click": 4, "activity_type": "forumng"},
        {"code_module": "AAA", "code_presentation": "2026B", "id_student": 3,
         "id_site": 1, "date": 40, "sum_click": 6, "activity_type": "forumng"},
    ]
    asm = [
        {"code_module": "AAA", "code_presentation": "2026B", "id_assessment": 11,
         "assessment_type": "TMA", "date": 30, "weight": 20},
        {"code_module": "AAA", "code_presentation": "2026B", "id_assessment": 12,
         "assessment_type": "TMA", "date": 120, "weight": 30},
    ]
    stu_asm = [
        {"id_assessment": 11, "id_student": 1, "date_submitted": 25, "is_banked": 0, "score": 80},
        # bài đến hạn sau mốc, nộp sau mốc -> không được tính
        {"id_assessment": 12, "id_student": 1, "date_submitted": 115, "is_banked": 0, "score": 10},
        # học viên 3 nộp trễ 10 ngày
        {"id_assessment": 11, "id_student": 3, "date_submitted": 40, "is_banked": 0, "score": 30},
    ]
    return _write_oulad(tmp_path, info, vle, stu_asm, asm)


def _row(df, sid):
    return df[df["id_student"] == sid].iloc[0]


# ============================================================================ 1. chống rò rỉ


def test_feature_lists_exclude_outcome_derived_columns():
    used = set(NUMERIC_FEATURES) | set(CATEGORICAL_FEATURES)
    forbidden = {"final_result", "risk_level", "target_not_completed", "is_completed",
                 "is_dropout", "total_clicks", "avg_score", "active_days"}
    assert not used & forbidden


def test_vle_after_cutoff_is_ignored(oulad_dir):
    df = build_feature_table(cutoff_day=90, oulad_dir=oulad_dir)
    s1 = _row(df, 1)
    assert s1["vle_total_clicks"] == 5
    assert s1["vle_active_days"] == 1
    assert s1["vle_last_active_day"] == 10
    assert s1["vle_clicks_quiz"] == 5
    assert s1["vle_clicks_resource"] == 0


def test_assessments_after_cutoff_are_ignored(oulad_dir):
    df = build_feature_table(cutoff_day=90, oulad_dir=oulad_dir)
    s1 = _row(df, 1)
    assert s1["asm_due"] == 1          # chỉ bài hạn ngày 30 đến hạn trước mốc 90
    assert s1["asm_submitted"] == 1
    assert s1["asm_avg_score"] == 80   # bài 10 điểm nộp ngày 115 không tính
    assert s1["asm_submit_rate"] == 1.0


def test_later_cutoff_includes_more_data(oulad_dir):
    df = build_feature_table(cutoff_day=200, oulad_dir=oulad_dir)
    s1 = _row(df, 1)
    assert s1["vle_total_clicks"] == 1005
    assert s1["asm_due"] == 2
    assert s1["asm_avg_score"] == 45


def test_late_submission_features(oulad_dir):
    s3 = _row(build_feature_table(cutoff_day=90, oulad_dir=oulad_dir), 3)
    assert s3["asm_late_count"] == 1
    assert s3["asm_avg_delay_days"] == 10
    assert s3["vle_active_days"] == 2
    assert s3["vle_clicks_per_day"] == 5


def test_student_without_data_before_cutoff_has_zero_counts(oulad_dir):
    s2 = _row(build_feature_table(cutoff_day=90, oulad_dir=oulad_dir), 2)
    assert s2["vle_total_clicks"] == 0
    assert s2["asm_submitted"] == 0
    assert s2["asm_submit_rate"] == 0
    assert np.isnan(s2["asm_avg_score"])   # để imputer xử lý, không điền 0 giả


def test_target_mapping(oulad_dir):
    df = build_feature_table(cutoff_day=90, oulad_dir=oulad_dir)
    assert dict(zip(df["id_student"], df["target_not_completed"])) == {1: 0, 2: 1, 3: 1, 4: 0}
    assert (df["cutoff_day"] == 90).all()


def test_has_behaviour_flag_only_uses_data_up_to_cutoff(oulad_dir):
    # Học viên 2 chỉ có log ở ngày 150 -> tại ngày 90 chưa có dữ liệu, nằm ngoài phạm vi mô hình
    df = build_feature_table(cutoff_day=90, oulad_dir=oulad_dir)
    assert dict(zip(df["id_student"], df["has_behaviour_data"])) == {1: 1, 2: 0, 3: 1, 4: 0}
    df_late = build_feature_table(cutoff_day=200, oulad_dir=oulad_dir)
    assert dict(zip(df_late["id_student"], df_late["has_behaviour_data"])) == {1: 1, 2: 1, 3: 1, 4: 0}


def test_submission_only_student_is_in_scope(tmp_path):
    info = [_info_row(7, "Pass")]
    vle = [{"code_module": "AAA", "code_presentation": "2026B", "id_student": 999, "id_site": 1,
            "date": 5, "sum_click": 1, "activity_type": "quiz"}]
    asm = [{"code_module": "AAA", "code_presentation": "2026B", "id_assessment": 11,
            "assessment_type": "TMA", "date": 30, "weight": 20}]
    stu_asm = [{"id_assessment": 11, "id_student": 7, "date_submitted": 28, "is_banked": 0, "score": 70}]
    df = build_feature_table(cutoff_day=90, oulad_dir=_write_oulad(tmp_path, info, vle, stu_asm, asm))
    assert df["has_behaviour_data"].tolist() == [1]


# ============================================================================ 2. phân mức


@pytest.mark.parametrize("p,level", [
    (0.0, "Low"), (0.2999, "Low"), (0.30, "Medium"), (0.5999, "Medium"), (0.60, "High"), (1.0, "High"),
])
def test_risk_band_boundaries(p, level):
    assert risk_band(p) == level


def test_best_threshold_maximises_f1():
    y = np.array([0, 0, 0, 1, 1, 1])
    proba = np.array([0.1, 0.2, 0.45, 0.5, 0.8, 0.9])
    assert train_risk_model.best_threshold(y, proba) == 0.46


# ============================================================================ 3. out-of-fold


class MemorizingClassifier(ClassifierMixin, BaseEstimator):
    """Trả về xác suất 1.0 cho dòng đã thấy khi huấn luyện, 0.0 cho dòng chưa thấy.
    Nếu dự báo bị rò rỉ in-sample, xác suất sẽ có giá trị 1.0."""

    def fit(self, X, y):
        self.seen_ = set(X["studied_credits"].tolist())
        self.classes_ = np.array([0, 1])
        return self

    def predict_proba(self, X):
        p = np.array([1.0 if v in self.seen_ else 0.0 for v in X["studied_credits"]])
        return np.column_stack([1 - p, p])


def _synthetic_scope(n=50, seed=0):
    rng = np.random.default_rng(seed)
    df = pd.DataFrame({c: rng.normal(size=n) for c in NUMERIC_FEATURES})
    df["studied_credits"] = np.arange(n)  # khóa duy nhất cho mỗi dòng
    for c in CATEGORICAL_FEATURES:
        df[c] = "x"
    df["code_module"] = "AAA"
    df["code_presentation"] = "2026B"
    df["id_student"] = np.arange(n) + 1000
    df["has_behaviour_data"] = 1
    df["target_not_completed"] = np.array([0, 1] * (n // 2))
    return df


def test_out_of_fold_never_scores_a_row_with_a_model_that_saw_it():
    df = _synthetic_scope()
    proba = out_of_fold_proba(MemorizingClassifier(), df[NUMERIC_FEATURES], df["target_not_completed"].values)
    assert not np.isnan(proba).any()
    assert (proba == 0.0).all()


def test_deploy_mode_is_in_sample_by_contrast():
    df = _synthetic_scope()
    model = MemorizingClassifier().fit(df[NUMERIC_FEATURES], df["target_not_completed"].values)
    meta = {"numeric_features": NUMERIC_FEATURES, "categorical_features": [],
            "decision_threshold": 0.5, "cutoff_day": 90, "model_name": "Mem", "model_version": "1"}
    out = predict(df.assign(asm_due=0, asm_submitted=0, asm_avg_score=0, vle_total_clicks=0,
                            vle_active_days=0), model, meta, mode="deploy")
    assert (out["risk_probability"] == 1.0).all()
    assert (out["prediction_mode"] == predict_risk.MODE_DEPLOY).all()


def test_oof_mode_requires_estimator():
    df = _synthetic_scope()
    meta = {"numeric_features": NUMERIC_FEATURES, "categorical_features": [],
            "decision_threshold": 0.5, "cutoff_day": 90, "model_name": "m", "model_version": "1"}
    with pytest.raises(ValueError):
        predict(df, None, meta, estimator=None, mode="oof")


# ============================================================================ 4. hợp đồng đầu ra


ETL_COLUMNS = {"id_student", "code_module", "code_presentation", "risk_probability", "predicted_label",
               "predicted_risk_level", "cutoff_day", "model_name", "model_version"}
API_COLUMNS = {"predicted_risk_level", "code_module", "risk_probability"}
LEGACY_COLUMNS = [
    "code_module", "code_presentation", "id_student", "has_behaviour_data", "vle_total_clicks",
    "vle_active_days", "asm_submitted", "asm_due", "asm_avg_score", "risk_probability",
    "predicted_label", "predicted_risk_level", "cutoff_day", "model_name", "model_version",
]


def test_output_columns_keep_legacy_order_and_only_append():
    assert OUTPUT_COLUMNS[:len(LEGACY_COLUMNS)] == LEGACY_COLUMNS
    assert ETL_COLUMNS | API_COLUMNS <= set(OUTPUT_COLUMNS)


def test_predict_end_to_end_with_real_pipeline(oulad_dir):
    """Chạy pipeline thật (HistGradientBoosting + calibration) trên bảng đặc trưng có học viên
    thiếu dữ liệu, kiểm tra cột, kiểu và quy tắc gán nhãn."""
    base = build_feature_table(cutoff_day=90, oulad_dir=oulad_dir)
    scoped = _synthetic_scope(n=40, seed=1)
    for c in base.columns:
        if c not in scoped.columns:
            scoped[c] = base[c].iloc[0]
    df = pd.concat([scoped[base.columns], base[base["has_behaviour_data"] == 0]], ignore_index=True)

    estimator = train_risk_model.with_calibration(
        train_risk_model.candidate_models()["LogisticRegression"], "sigmoid")
    meta = {"numeric_features": NUMERIC_FEATURES, "categorical_features": CATEGORICAL_FEATURES,
            "decision_threshold": 0.5, "cutoff_day": 90, "model_name": "LogisticRegression",
            "model_version": "test"}
    out = predict(df, None, meta, estimator=estimator, mode="oof")

    assert list(out.columns) == OUTPUT_COLUMNS
    assert len(out) == len(df)
    scored = out[out["has_behaviour_data"] == 1]
    unscored = out[out["has_behaviour_data"] == 0]
    assert scored["risk_probability"].between(0, 1).all()
    assert (scored["prediction_mode"] == predict_risk.MODE_OOF).all()
    assert (scored["predicted_label"] == (scored["risk_probability"] >= 0.5).astype(int)).all()
    assert (scored["predicted_risk_level"] == scored["risk_probability"].map(risk_band)).all()
    assert unscored["risk_probability"].isna().all()
    assert (unscored["predicted_label"] == -1).all()
    assert (unscored["predicted_risk_level"] == "Insufficient Data").all()
    assert (unscored["prediction_mode"] == predict_risk.MODE_NOT_SCORED).all()


# ============================================================================ 5. calibration


def test_with_calibration_none_returns_unfitted_clone():
    base = train_risk_model.candidate_models()["LogisticRegression"]
    est = train_risk_model.with_calibration(base, "none")
    assert est is not base
    assert type(est) is type(base)


def test_select_calibration_reports_all_methods_and_picks_lowest_brier():
    rng = np.random.default_rng(3)
    df = _synthetic_scope(n=200, seed=3)
    y = rng.integers(0, 2, size=200)
    df["asm_avg_score"] = y * 30 + rng.normal(scale=20, size=200)   # tín hiệu có nhiễu
    X = df[NUMERIC_FEATURES + CATEGORICAL_FEATURES]
    result = train_risk_model.select_calibration(
        train_risk_model.candidate_models()["LogisticRegression"],
        X.iloc[:150], y[:150], X.iloc[150:], y[150:], verbose=False)
    methods = [r["method"] for r in result["rows"]]
    assert methods == list(train_risk_model.CALIBRATION_METHODS)
    best = min(result["rows"], key=lambda r: (r["cv_brier"], r["cv_log_loss"]))
    assert result["best"]["method"] == best["method"]
    assert all(not k.startswith("_") for r in result["rows"] for k in r)


# ============================================================================ 6. artefact thật

MODEL_FILE = predict_risk.MODEL_PATH
PRED_FILE = predict_risk.OUTPUT_CSV
REPORT_FILE = os.path.join(train_risk_model.REPORT_DIR, "model_evaluation.json")
HAS_ARTIFACTS = all(os.path.exists(p) for p in (MODEL_FILE, PRED_FILE, REPORT_FILE))


@pytest.mark.skipif(not HAS_ARTIFACTS, reason="Chưa chạy train_risk_model.py / predict_risk.py")
def test_real_model_bundle_supports_oof_and_calibration():
    bundle = joblib.load(MODEL_FILE)
    assert "estimator" in bundle
    meta = bundle["metadata"]
    assert meta["calibration"] in train_risk_model.CALIBRATION_METHODS
    with open(REPORT_FILE, encoding="utf-8") as fh:
        report = json.load(fh)
    assert report["calibration"]["selected"] == meta["calibration"]
    assert report["f1_target_met"] is True

    # Bảng so sánh có đúng 1 dòng mô hình cuối, khớp với chỉ số test trong báo cáo
    comparison = pd.read_csv(os.path.join(train_risk_model.REPORT_DIR, "model_comparison.csv"))
    final = comparison[comparison["model"].str.contains("mô hình cuối", regex=False)]
    assert len(final) == 1
    assert final["calibration"].iloc[0] == meta["calibration"]
    assert final["threshold"].iloc[0] == meta["decision_threshold"]
    assert final["test_f1"].iloc[0] == report["test_metrics"]["f1"]
    assert final["test_brier"].iloc[0] == report["test_metrics"]["brier"]


@pytest.mark.skipif(not HAS_ARTIFACTS, reason="Chưa chạy train_risk_model.py / predict_risk.py")
def test_real_predictions_are_out_of_fold_and_consistent():
    pred = pd.read_csv(PRED_FILE)
    meta = joblib.load(MODEL_FILE)["metadata"]
    assert list(pred.columns) == OUTPUT_COLUMNS
    assert pred[KEY].duplicated().sum() == 0
    assert str(pred["model_version"].iloc[0]) == str(meta["model_version"])
    scored = pred[pred["has_behaviour_data"] == 1]
    assert (scored["prediction_mode"] == predict_risk.MODE_OOF).all()
    assert (scored["predicted_risk_level"] == scored["risk_probability"].map(risk_band)).all()
    assert (scored["predicted_label"]
            == (scored["risk_probability"] >= meta["decision_threshold"]).astype(int)).all()
    unscored = pred[pred["has_behaviour_data"] == 0]
    assert (unscored["predicted_risk_level"] == "Insufficient Data").all()


# ============================================================================ 7. vận hành


def test_model_version_is_12_digits_and_sorts_like_time():
    from datetime import datetime

    versions = [train_risk_model.make_model_version(datetime(2026, m, d, h, mi))
                for m, d, h, mi in [(1, 2, 3, 4), (9, 30, 23, 59), (12, 1, 0, 0), (12, 14, 13, 18)]]
    assert all(len(v) == 12 and v.isdigit() for v in versions)
    # So sánh chuỗi (như MAX(model_version) trong SQL) cho cùng thứ tự với thời gian
    assert versions == sorted(versions)
    assert max(versions) == "202612141318"


@pytest.mark.skipif(not HAS_ARTIFACTS, reason="Chưa chạy train_risk_model.py / predict_risk.py")
def test_real_model_version_format():
    meta = joblib.load(MODEL_FILE)["metadata"]
    assert len(meta["model_version"]) == 12 and meta["model_version"].isdigit()


def test_scripts_print_vietnamese_on_non_utf8_console(tmp_path):
    """Giả lập console Windows cp1252: sau configure_utf8_console() in tiếng Việt không bị lỗi."""
    import subprocess
    import sys

    ml_dir = os.path.dirname(train_risk_model.__file__)
    code = ("import sys; sys.path.insert(0, r'%s'); import features; "
            "features.configure_utf8_console(); print('Đã dự báo học viên')" % ml_dir)
    env = {**os.environ, "PYTHONIOENCODING": "cp1252", "PYTHONUTF8": "0"}
    result = subprocess.run([sys.executable, "-c", code], env=env, capture_output=True)
    assert result.returncode == 0, result.stderr.decode("utf-8", "replace")
    assert "Đã dự báo học viên" in result.stdout.decode("utf-8")

    # Đối chứng: không gọi configure_utf8_console() thì lỗi (đúng lỗi đã gặp trước đây)
    bad = subprocess.run([sys.executable, "-c", "print('Đã dự báo')"], env=env, capture_output=True)
    assert bad.returncode != 0


@pytest.mark.parametrize("module", [train_risk_model, predict_risk])
def test_main_configures_utf8_console(module):
    import inspect

    assert "configure_utf8_console()" in inspect.getsource(module.main)
