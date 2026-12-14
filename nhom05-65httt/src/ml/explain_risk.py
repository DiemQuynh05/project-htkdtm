"""
Giải thích dự báo nguy cơ cho từng học viên và gợi ý can thiệp.
Phụ trách: Nguyễn Anh Quân - 2351160541 (AI & Machine Learning, Nhóm 05)

Phương pháp: ablation theo nhóm đặc trưng (group feature ablation).
    Với mỗi học viên và mỗi nhóm đặc trưng g (ví dụ "điểm bài đánh giá"):
        đóng góp(g) = P(nguy cơ | hồ sơ thật) - P(nguy cơ | nhóm g thay bằng giá trị tham chiếu)
    Giá trị tham chiếu = trung vị (số) / giá trị phổ biến nhất (phân loại) của các học viên
    HOÀN THÀNH khóa học trong tập huấn luyện. Đóng góp dương = nhóm đặc trưng đó làm tăng nguy cơ
    so với một học viên hoàn thành điển hình.

Để nhất quán với xác suất trong student_risk_predictions.csv (dự báo out-of-fold), mỗi học viên
được giải thích bằng ĐÚNG mô hình out-of-fold đã dự báo cho họ (cùng fold, cùng seed).

Lưu ý: đây là giải thích hành vi của MÔ HÌNH (tương quan), không phải quan hệ nhân quả.
Gợi ý can thiệp chỉ dựa trên các nhóm hành vi học tập, không dựa trên nhân khẩu học.

Đầu ra: data/processed/ml/student_risk_explanations.csv
Chạy (sau predict_risk.py):
    python src/ml/explain_risk.py
"""

import os
import sys

import numpy as np
import pandas as pd
from sklearn.base import clone
from sklearn.model_selection import StratifiedKFold

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from features import ACTIVITY_TYPES, build_feature_table, configure_utf8_console  # noqa: E402
from predict_risk import OOF_FOLDS, OUTPUT_DIR, SEED, TARGET, load_bundle  # noqa: E402

EXPLANATIONS_CSV = os.path.join(OUTPUT_DIR, "student_risk_explanations.csv")
KEY = ["code_module", "code_presentation", "id_student"]
MIN_CONTRIBUTION = 0.05   # chỉ coi là "lý do" nếu làm tăng xác suất nguy cơ >= 5 điểm %
TOP_K = 3

# (mã nhóm, tên hiển thị, các đặc trưng, có phải hành vi học tập không)
FEATURE_GROUPS = [
    ("low_scores", "Điểm bài đánh giá thấp",
     ["asm_avg_score", "asm_min_score", "asm_weighted_score"], True),
    ("few_submissions", "Nộp ít bài đánh giá",
     ["asm_submitted", "asm_submit_rate"], True),
    ("late_submissions", "Nộp bài trễ",
     ["asm_late_count", "asm_avg_delay_days"], True),
    ("low_engagement", "Ít tương tác trên hệ thống học tập",
     ["vle_total_clicks", "vle_active_days", "vle_n_records", "vle_clicks_per_day"]
     + [f"vle_clicks_{a}" for a in ACTIVITY_TYPES], True),
    ("inactive_recently", "Ngừng truy cập từ sớm", ["vle_last_active_day"], True),
    ("study_history", "Lịch sử học tập (học lại, số tín chỉ)",
     ["num_of_prev_attempts", "studied_credits"], False),
    ("demographics", "Đặc điểm nhân khẩu học",
     ["gender", "region", "highest_education", "imd_band", "age_band", "disability"], False),
    ("course", "Đặc thù học phần", ["code_module"], False),
]
GROUP_LABELS = {g[0]: g[1] for g in FEATURE_GROUPS}
BEHAVIOURAL = {g[0] for g in FEATURE_GROUPS if g[3]}

ACTIONS = {
    "low_scores": "Phụ đạo, ôn tập lại nội dung của các bài đánh giá điểm thấp",
    "few_submissions": "Liên hệ nhắc nộp bài còn thiếu; xem xét gia hạn nếu có lý do chính đáng",
    "late_submissions": "Theo dõi tiến độ hằng tuần, hỗ trợ lập kế hoạch học tập",
    "low_engagement": "Liên hệ trực tiếp để tìm hiểu lý do ít tham gia học trực tuyến",
    "inactive_recently": "Liên hệ ngay: học viên đã lâu không truy cập hệ thống",
}
DEFAULT_ACTION = "Cố vấn học tập trao đổi với học viên để xác định nhu cầu hỗ trợ"

OUTPUT_COLUMNS = KEY + [
    "risk_probability_check", "reason_1", "reason_1_label", "reason_1_detail", "reason_1_contribution",
    "reason_2", "reason_2_label", "reason_2_detail", "reason_2_contribution",
    "reason_3", "reason_3_label", "reason_3_detail", "reason_3_contribution",
    "suggested_action",
]


def _fmt(v, digits=0):
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "không có"
    return f"{v:,.{digits}f}".replace(",", ".")


def reason_detail(group: str, row: pd.Series) -> str:
    """Câu mô tả bằng số liệu thật của học viên cho từng nhóm lý do."""
    if group == "low_scores":
        return f"Điểm TB {_fmt(row['asm_avg_score'])}/100, thấp nhất {_fmt(row['asm_min_score'])}"
    if group == "few_submissions":
        return f"Đã nộp {_fmt(row['asm_submitted'])}/{_fmt(row['asm_due'])} bài đến hạn"
    if group == "late_submissions":
        return f"{_fmt(row['asm_late_count'])} bài nộp trễ, trễ TB {_fmt(row['asm_avg_delay_days'], 1)} ngày"
    if group == "low_engagement":
        return (f"{_fmt(row['vle_total_clicks'])} lượt truy cập trong "
                f"{_fmt(row['vle_active_days'])} ngày hoạt động")
    if group == "inactive_recently":
        return f"Truy cập lần cuối ngày {_fmt(row['vle_last_active_day'])} của khóa học"
    if group == "study_history":
        return f"{_fmt(row['num_of_prev_attempts'])} lần học lại, {_fmt(row['studied_credits'])} tín chỉ"
    if group == "course":
        return f"Học phần {row['code_module']}"
    return "Theo hồ sơ nhân khẩu học"


def reference_profile(X: pd.DataFrame, y: np.ndarray, numeric, categorical) -> dict:
    """Hồ sơ của học viên hoàn thành điển hình (chỉ dùng tập huấn luyện của fold)."""
    done = X[y == 0]
    ref = {c: done[c].median() for c in numeric}
    ref.update({c: done[c].mode(dropna=True).iloc[0] for c in categorical})
    return ref


def group_contributions(model, X: pd.DataFrame, ref: dict, groups=FEATURE_GROUPS) -> pd.DataFrame:
    """Trả về DataFrame (n_rows x n_groups): P(thật) - P(nhóm thay bằng tham chiếu)."""
    base = model.predict_proba(X)[:, 1]
    out = {}
    for code, _, cols, _ in groups:
        cols = [c for c in cols if c in X.columns]
        X_ref = X.copy()
        for c in cols:
            X_ref[c] = ref[c]
        out[code] = base - model.predict_proba(X_ref)[:, 1]
    contrib = pd.DataFrame(out, index=X.index)
    contrib["_base"] = base
    return contrib


def summarise_row(contrib: pd.Series, row: pd.Series, level: str) -> dict:
    groups = contrib.drop(labels="_base").sort_values(ascending=False)
    top = [(g, c) for g, c in groups.items() if c >= MIN_CONTRIBUTION][:TOP_K]
    rec = {}
    for i in range(TOP_K):
        g, c = top[i] if i < len(top) else (None, None)
        rec[f"reason_{i + 1}"] = g
        rec[f"reason_{i + 1}_label"] = GROUP_LABELS.get(g) if g else None
        rec[f"reason_{i + 1}_detail"] = reason_detail(g, row) if g else None
        rec[f"reason_{i + 1}_contribution"] = round(float(c), 4) if g else None
    if level in ("High", "Medium"):
        behavioural = [g for g, _ in top if g in BEHAVIOURAL]
        rec["suggested_action"] = ACTIONS[behavioural[0]] if behavioural else DEFAULT_ACTION
    else:
        rec["suggested_action"] = None
    return rec


def explain(df: pd.DataFrame, estimator, meta: dict, predictions: pd.DataFrame = None) -> pd.DataFrame:
    numeric, categorical = meta["numeric_features"], meta["categorical_features"]
    feats = numeric + categorical
    scope = df[df["has_behaviour_data"] == 1].reset_index(drop=True)
    X, y = scope[feats], scope[TARGET].values

    contrib = pd.DataFrame(index=scope.index)
    cv = StratifiedKFold(n_splits=OOF_FOLDS, shuffle=True, random_state=SEED)
    parts = []
    for train_idx, test_idx in cv.split(X, y):
        model = clone(estimator).fit(X.iloc[train_idx], y[train_idx])
        ref = reference_profile(X.iloc[train_idx], y[train_idx], numeric, categorical)
        parts.append(group_contributions(model, X.iloc[test_idx], ref))
    contrib = pd.concat(parts).sort_index()

    if predictions is not None:
        levels = scope[KEY].merge(predictions[KEY + ["predicted_risk_level"]], on=KEY, how="left")
        level_list = levels["predicted_risk_level"].tolist()
    else:
        level_list = [None] * len(scope)

    rows = []
    for i, row in scope.iterrows():
        rec = {k: row[k] for k in KEY}
        rec["risk_probability_check"] = round(float(contrib.at[i, "_base"]), 4)
        rec.update(summarise_row(contrib.loc[i], row, level_list[i]))
        rows.append(rec)
    return pd.DataFrame(rows, columns=OUTPUT_COLUMNS)


def main():
    configure_utf8_console()
    bundle = load_bundle()
    meta, estimator = bundle["metadata"], bundle.get("estimator")
    if estimator is None:
        raise SystemExit("Model chưa có 'estimator'. Chạy lại src/ml/train_risk_model.py.")
    pred_csv = os.path.join(OUTPUT_DIR, "student_risk_predictions.csv")
    predictions = pd.read_csv(pred_csv) if os.path.exists(pred_csv) else None

    df = build_feature_table(cutoff_day=meta["cutoff_day"])
    out = explain(df, estimator, meta, predictions)
    out.to_csv(EXPLANATIONS_CSV, index=False)
    print(f"[OK] Đã giải thích {len(out)} học viên -> {EXPLANATIONS_CSV}")
    flagged = out.merge(predictions[KEY + ["predicted_risk_level"]], on=KEY) if predictions is not None else out
    if predictions is not None:
        flagged = flagged[flagged["predicted_risk_level"].isin(["High", "Medium"])]
    print("Lý do chính của học viên nguy cơ Cao/Trung bình:")
    print(flagged["reason_1_label"].fillna("(không có lý do nổi bật)").value_counts().to_string())


if __name__ == "__main__":
    main()
