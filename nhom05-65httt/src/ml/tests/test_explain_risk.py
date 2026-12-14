"""
Kiểm thử giải thích lý do cảnh báo (src/ml/explain_risk.py).
Chạy (từ thư mục nhom05-65httt):  python -m pytest src/ml/tests -v
"""
import os

import joblib
import numpy as np
import pandas as pd
import pytest
from sklearn.base import BaseEstimator, ClassifierMixin

import explain_risk
import predict_risk
from explain_risk import (ACTIONS, BEHAVIOURAL, DEFAULT_ACTION, FEATURE_GROUPS, KEY,
                          MIN_CONTRIBUTION, OUTPUT_COLUMNS, group_contributions,
                          reference_profile, summarise_row)
from features import CATEGORICAL_FEATURES, NUMERIC_FEATURES


class ScoreOnlyModel(BaseEstimator, ClassifierMixin):
    """Mô hình giả: nguy cơ chỉ phụ thuộc điểm TB (điểm < 50 -> nguy cơ cao)."""

    def fit(self, X, y):
        self.classes_ = np.array([0, 1])
        return self

    def predict_proba(self, X):
        p = np.where(X["asm_avg_score"].to_numpy() < 50, 0.9, 0.1)
        return np.column_stack([1 - p, p])


def _frame(scores):
    n = len(scores)
    data = {c: np.zeros(n) for c in NUMERIC_FEATURES}
    data.update({c: ["x"] * n for c in CATEGORICAL_FEATURES})
    data["asm_avg_score"] = scores
    return pd.DataFrame(data)


def test_feature_groups_cover_only_model_features_without_overlap():
    cols = [c for _, _, group_cols, _ in FEATURE_GROUPS for c in group_cols]
    assert len(cols) == len(set(cols))
    assert set(cols) <= set(NUMERIC_FEATURES) | set(CATEGORICAL_FEATURES)


def test_every_behavioural_group_has_an_action():
    assert BEHAVIOURAL == set(ACTIONS)


def test_reference_profile_uses_only_completers():
    X = _frame([90.0, 80.0, 10.0, 20.0])
    y = np.array([0, 0, 1, 1])
    ref = reference_profile(X, y, NUMERIC_FEATURES, CATEGORICAL_FEATURES)
    assert ref["asm_avg_score"] == 85.0


def test_contribution_points_at_the_feature_driving_risk():
    X = _frame([20.0, 90.0])
    ref = {c: 0.0 for c in NUMERIC_FEATURES}
    ref.update({c: "x" for c in CATEGORICAL_FEATURES})
    ref["asm_avg_score"] = 85.0
    contrib = group_contributions(ScoreOnlyModel().fit(X, None), X, ref)
    assert contrib.loc[0, "low_scores"] == pytest.approx(0.8)
    assert contrib.loc[1, "low_scores"] == pytest.approx(0.0)
    others = [g for g, *_ in FEATURE_GROUPS if g != "low_scores"]
    assert (contrib.loc[:, others].abs() < 1e-12).all().all()
    assert list(contrib["_base"]) == pytest.approx([0.9, 0.1])


def _row():
    return pd.Series({c: 0 for c in NUMERIC_FEATURES} | {c: "x" for c in CATEGORICAL_FEATURES}
                     | {"asm_due": 4, "asm_avg_score": 35, "asm_min_score": 20})


def test_summarise_row_keeps_top_reasons_above_threshold_in_order():
    contrib = pd.Series({"low_scores": 0.5, "few_submissions": 0.2, "demographics": 0.06,
                         "course": MIN_CONTRIBUTION / 2, "_base": 0.9})
    rec = summarise_row(contrib, _row(), "High")
    assert [rec["reason_1"], rec["reason_2"], rec["reason_3"]] == \
        ["low_scores", "few_submissions", "demographics"]
    assert rec["reason_1_detail"] == "Điểm TB 35/100, thấp nhất 20"
    assert rec["suggested_action"] == ACTIONS["low_scores"]


def test_no_action_for_low_risk_and_default_action_without_behavioural_reason():
    contrib = pd.Series({"demographics": 0.3, "low_scores": 0.0, "_base": 0.4})
    assert summarise_row(contrib, _row(), "Low")["suggested_action"] is None
    rec = summarise_row(contrib, _row(), "Medium")
    assert rec["reason_1"] == "demographics" and rec["reason_2"] is None
    assert rec["suggested_action"] == DEFAULT_ACTION


# ---------------------------------------------------------------------------- artefact thật

EXPL_FILE = explain_risk.EXPLANATIONS_CSV
HAS_EXPL = all(os.path.exists(p) for p in (EXPL_FILE, predict_risk.OUTPUT_CSV, predict_risk.MODEL_PATH))


@pytest.mark.skipif(not HAS_EXPL, reason="Chưa chạy explain_risk.py")
def test_real_explanations_match_out_of_fold_predictions():
    expl = pd.read_csv(EXPL_FILE)
    pred = pd.read_csv(predict_risk.OUTPUT_CSV)
    assert list(expl.columns) == OUTPUT_COLUMNS
    assert expl[KEY].duplicated().sum() == 0
    scored = pred[pred["has_behaviour_data"] == 1]
    assert len(expl) == len(scored)
    merged = scored.merge(expl, on=KEY, how="inner")
    assert len(merged) == len(scored)
    # Mô hình giải thích chính là mô hình fold đã sinh xác suất out-of-fold
    assert (merged["risk_probability"] - merged["risk_probability_check"]).abs().max() < 1e-3
    flagged = merged[merged["predicted_risk_level"].isin(["High", "Medium"])]
    assert flagged["suggested_action"].notna().all()
    assert merged.loc[merged["predicted_risk_level"] == "Low", "suggested_action"].isna().all()
    assert (merged["reason_1_contribution"].dropna() >= MIN_CONTRIBUTION).all()
    assert joblib.load(predict_risk.MODEL_PATH)["metadata"]["cutoff_day"] == 90


# ---------------------------------------------------------------------------- thí nghiệm OULAD gốc


def test_adapt_raw_oulad_joins_activity_type_and_drops_late_logs(tmp_path):
    import sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "experiments"))
    import real_oulad_experiment as R

    raw, work = tmp_path / "raw", tmp_path / "work"
    raw.mkdir()
    k = {"code_module": ["AAA"], "code_presentation": ["2013J"]}
    pd.DataFrame(k | {"id_student": [1], "final_result": ["Pass"]}).to_csv(raw / "studentInfo.csv", index=False)
    pd.DataFrame(k | {"id_assessment": [7], "assessment_type": ["TMA"], "date": ["?"], "weight": [10]}
                 ).to_csv(raw / "assessments.csv", index=False)
    pd.DataFrame({"id_assessment": [7], "id_student": [1], "date_submitted": [20], "is_banked": [0],
                  "score": ["?"]}).to_csv(raw / "studentAssessment.csv", index=False)
    pd.DataFrame({"id_site": [5], "code_module": ["AAA"], "code_presentation": ["2013J"],
                  "activity_type": ["quiz"], "week_from": [None], "week_to": [None]}
                 ).to_csv(raw / "vle.csv", index=False)
    pd.DataFrame({"code_module": ["AAA"] * 2, "code_presentation": ["2013J"] * 2, "id_student": [1, 1],
                  "id_site": [5, 5], "date": [10, 200], "sum_click": [3, 4]}).to_csv(raw / "studentVle.csv", index=False)
    pd.DataFrame(k | {"id_student": [1], "date_registration": [-5], "date_unregistration": ["?"]}
                 ).to_csv(raw / "studentRegistration.csv", index=False)

    reg = R.adapt_raw_oulad(str(raw), str(work), max_day=90)
    vle = pd.read_csv(work / "studentVle_cleaned.csv")
    assert list(vle["date"]) == [10]
    assert list(vle["activity_type"]) == ["quiz"]
    assert pd.read_csv(work / "assessments_cleaned.csv")["date"].isna().all()
    assert pd.read_csv(work / "studentAssessment_cleaned.csv")["score"].isna().all()
    assert reg["date_unregistration"].isna().all()
