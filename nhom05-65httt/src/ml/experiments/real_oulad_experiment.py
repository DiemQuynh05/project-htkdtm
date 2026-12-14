"""
Thí nghiệm: chạy lại quy trình mô hình dự báo nguy cơ trên bộ OULAD GỐC (Open University).
Phụ trách: Nguyễn Anh Quân - 2351160541 (AI & Machine Learning, Nhóm 05)

Mục đích: dữ liệu OULAD trong data/processed/oulad/ là dữ liệu mô phỏng (điểm số và lượt click
được sinh theo final_result), nên F1 ~ 0.98 không phản ánh hiệu năng thật. Script này dùng
đúng đặc trưng (features.py), cách chọn mô hình và hiệu chỉnh xác suất (train_risk_model.py)
trên dữ liệu thật để có con số trung thực cho báo cáo.

KHÔNG thay đổi mô hình đang triển khai, file dự báo hay Data Warehouse. Kết quả ghi vào
src/ml/reports/real_oulad/.

Dữ liệu gốc (CC BY 4.0, ~450 MB sau giải nén) không đưa vào repo. Tải tại:
    https://archive.ics.uci.edu/dataset/349/open+university+learning+analytics+dataset
rồi giải nén để có studentInfo.csv, studentVle.csv, vle.csv, studentAssessment.csv,
assessments.csv, studentRegistration.csv.

Chạy (từ thư mục nhom05-65httt):
    python src/ml/experiments/real_oulad_experiment.py --raw-dir <thư_mục_OULAD_gốc> --work-dir <thư_mục_tạm>

Khác biệt so với dữ liệu mô phỏng:
- studentVle gốc không có activity_type -> ghép từ vle.csv theo id_site.
- score có thể trống -> để NaN.
- Học viên đã hủy đăng ký (date_unregistration) TRƯỚC hoặc ĐÚNG ngày dự báo bị loại: tại thời
  điểm dự báo nhà trường đã biết họ rút, nên không cần dự báo và nếu giữ lại sẽ làm kết quả đẹp giả.
"""

import argparse
import json
import os
import sys
import time

import numpy as np
import pandas as pd

ML_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ML_DIR)

import train_risk_model as T  # noqa: E402
from features import configure_utf8_console  # noqa: E402

OUT_DIR = os.path.join(ML_DIR, "reports", "real_oulad")
REQUIRED = ["studentInfo.csv", "studentVle.csv", "vle.csv", "studentAssessment.csv",
            "assessments.csv", "studentRegistration.csv"]
KEY = ["code_module", "code_presentation", "id_student"]


def adapt_raw_oulad(raw_dir: str, work_dir: str, max_day: int) -> pd.DataFrame:
    """Chuyển OULAD gốc sang các tệp *_cleaned.csv mà features.load_raw_tables() đọc.

    Chỉ giữ log VLE có date <= max_day (mốc lớn nhất cần đánh giá) để giảm dung lượng.
    Trả về bảng đăng ký (studentRegistration) để loại học viên đã rút trước mốc dự báo.
    """
    missing = [f for f in REQUIRED if not os.path.exists(os.path.join(raw_dir, f))]
    if missing:
        raise FileNotFoundError(f"Thiếu tệp OULAD gốc trong {raw_dir}: {missing}")
    os.makedirs(work_dir, exist_ok=True)

    info = pd.read_csv(os.path.join(raw_dir, "studentInfo.csv"))
    info.to_csv(os.path.join(work_dir, "studentInfo_cleaned.csv"), index=False)

    asm = pd.read_csv(os.path.join(raw_dir, "assessments.csv"))
    asm["date"] = pd.to_numeric(asm["date"], errors="coerce")
    asm.to_csv(os.path.join(work_dir, "assessments_cleaned.csv"), index=False)

    stu_asm = pd.read_csv(os.path.join(raw_dir, "studentAssessment.csv"))
    stu_asm["score"] = pd.to_numeric(stu_asm["score"], errors="coerce")
    stu_asm.to_csv(os.path.join(work_dir, "studentAssessment_cleaned.csv"), index=False)

    sites = pd.read_csv(os.path.join(raw_dir, "vle.csv"),
                        usecols=["id_site", "code_module", "code_presentation", "activity_type"])
    vle_out = os.path.join(work_dir, "studentVle_cleaned.csv")
    total, kept = 0, 0
    for i, chunk in enumerate(pd.read_csv(os.path.join(raw_dir, "studentVle.csv"), chunksize=2_000_000)):
        total += len(chunk)
        chunk = chunk[chunk["date"] <= max_day]
        chunk = chunk.merge(sites, on=["id_site", "code_module", "code_presentation"], how="left")
        kept += len(chunk)
        chunk.to_csv(vle_out, mode="w" if i == 0 else "a", header=(i == 0), index=False)
    print(f"[i] studentVle: giữ {kept:,}/{total:,} bản ghi có date <= {max_day}")

    reg = pd.read_csv(os.path.join(raw_dir, "studentRegistration.csv"))
    reg["date_unregistration"] = pd.to_numeric(reg["date_unregistration"], errors="coerce")
    return reg


def run_cutoff(cutoff: int, work_dir: str, reg: pd.DataFrame) -> dict:
    t0 = time.time()
    df, _ = T.prepare(cutoff, oulad_dir=work_dir)
    df = df.merge(reg[KEY + ["date_unregistration"]], on=KEY, how="left")
    withdrawn_before = df["date_unregistration"].notna() & (df["date_unregistration"] <= cutoff)
    eligible = df[~withdrawn_before]
    scope = eligible[eligible["has_behaviour_data"] == 1].reset_index(drop=True)

    print(f"\n=== Mốc ngày {cutoff}: tổng {len(df):,} | đã rút trước mốc (loại) {int(withdrawn_before.sum()):,} "
          f"| trong phạm vi {len(scope):,} | tỷ lệ không hoàn thành {scope[T.TARGET].mean():.2%}")
    comparison, best_name, _, split = T.run_selection(scope)
    X_tr, X_te, y_tr, y_te, _, idx_te = split
    calib = T.select_calibration(T.candidate_models()[best_name], X_tr, y_tr, X_te, y_te)
    chosen = calib["best"]
    proba_te = chosen["_fitted"].predict_proba(X_te)[:, 1]
    final = T.metrics(y_te, proba_te, chosen["threshold"])

    te = scope.loc[idx_te].assign(pred=(proba_te >= chosen["threshold"]).astype(int))
    by_result = te.groupby("final_result")["pred"].mean().round(4).to_dict()
    baseline = comparison[comparison["model"].str.startswith("RuleBaseline")].iloc[0]
    print(f"[*] Ngày {cutoff}: {best_name} + {chosen['method']} | Test F1={final['f1']} "
          f"AUC={final['roc_auc']} | baseline F1={baseline['test_f1']} ({time.time() - t0:.0f}s)")
    return {
        "cutoff_day": cutoff,
        "n_registrations": int(len(df)),
        "n_withdrawn_before_cutoff_excluded": int(withdrawn_before.sum()),
        "n_scope": int(len(scope)),
        "n_no_behaviour_data": int((eligible["has_behaviour_data"] == 0).sum()),
        "positive_rate": round(float(scope[T.TARGET].mean()), 4),
        "best_model": best_name,
        "calibration": chosen["method"],
        "final_test_metrics": final,
        "test_detection_rate_by_final_result": by_result,
        "rule_baseline_test_f1": float(baseline["test_f1"]),
        "model_comparison": comparison.replace({np.nan: None}).to_dict(orient="records"),
        "calibration_comparison": calib["rows"],
    }


def main():
    configure_utf8_console()
    ap = argparse.ArgumentParser()
    ap.add_argument("--raw-dir", required=True, help="Thư mục chứa các tệp CSV OULAD gốc.")
    ap.add_argument("--work-dir", required=True, help="Thư mục tạm để ghi dữ liệu đã chuyển đổi.")
    ap.add_argument("--cutoffs", default="30,60,90,120")
    ap.add_argument("--out-dir", default=OUT_DIR)
    args = ap.parse_args()
    cutoffs = [int(c) for c in args.cutoffs.split(",")]

    reg = adapt_raw_oulad(args.raw_dir, args.work_dir, max(cutoffs))
    results = [run_cutoff(c, args.work_dir, reg) for c in cutoffs]

    sim_report_path = os.path.join(T.REPORT_DIR, "model_evaluation.json")
    simulated = None
    if os.path.exists(sim_report_path):
        with open(sim_report_path, encoding="utf-8") as fh:
            sim = json.load(fh)
        simulated = {"cutoff_day": sim["metadata"]["cutoff_day"], "n_scope": sim["metadata"]["n_scope"],
                     "test_metrics": sim["test_metrics"]}

    os.makedirs(args.out_dir, exist_ok=True)
    summary = pd.DataFrame([{
        "cutoff_day": r["cutoff_day"], "n_scope": r["n_scope"], "positive_rate": r["positive_rate"],
        "best_model": r["best_model"], "calibration": r["calibration"],
        "threshold": r["final_test_metrics"]["threshold"],
        "test_f1": r["final_test_metrics"]["f1"], "test_precision": r["final_test_metrics"]["precision"],
        "test_recall": r["final_test_metrics"]["recall"], "test_roc_auc": r["final_test_metrics"]["roc_auc"],
        "test_brier": r["final_test_metrics"]["brier"], "rule_baseline_test_f1": r["rule_baseline_test_f1"],
        "f1_target_met": r["final_test_metrics"]["f1"] >= T.F1_TARGET,
    } for r in results])
    summary.to_csv(os.path.join(args.out_dir, "real_oulad_summary.csv"), index=False)
    with open(os.path.join(args.out_dir, "real_oulad_evaluation.json"), "w", encoding="utf-8") as fh:
        json.dump({
            "dataset": "OULAD gốc (Kuzilek et al., 2017), CC BY 4.0, UCI ML Repository id 349",
            "exclusion_rule": "Loại học viên có date_unregistration <= cutoff_day (đã rút trước thời điểm dự báo)",
            "f1_target": T.F1_TARGET,
            "simulated_data_reference": simulated,
            "results": results,
        }, fh, ensure_ascii=False, indent=2)
    print("\n" + summary.to_string(index=False))
    print(f"[OK] Đã lưu kết quả: {args.out_dir}")


if __name__ == "__main__":
    main()
