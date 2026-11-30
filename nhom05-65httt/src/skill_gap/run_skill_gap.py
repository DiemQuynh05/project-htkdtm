"""
Chạy toàn bộ quy trình phân tích khoảng trống đào tạo (4.1 -> 4.4) và xuất kết quả.

Đầu vào (mặc định):
    data/processed/wef/wef_trends_cleaned.csv           (4.1)
    data/processed/vietjobs/vietjobs_cleaned.csv        (4.2)
    data/reference/curriculum/curriculum_sample.csv     (4.3 - DỮ LIỆU MẪU, thay bằng đề cương thật)
Đầu ra: data/processed/skill_gap/
    global_trend_items.csv, global_skill_trends.csv     (4.1)
    vn_skill_demand.csv, vn_skill_monthly.csv,
    vn_skill_groups.csv, vn_skill_by_industry.csv       (4.2)
    curriculum_course_skills.csv, curriculum_coverage.csv (4.3)
    skill_gap_analysis.csv, skill_gap_summary.json      (4.4)

Chạy (từ thư mục nhom05-65httt):
    python src/skill_gap/run_skill_gap.py
    python src/skill_gap/run_skill_gap.py --curriculum duong_dan/de_cuong_that.csv
"""

import argparse
import json
import os
import sys
from datetime import datetime

import pandas as pd

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from analysis import (  # noqa: E402
    RECOMMENDATION, GapConfig, analyze_curriculum, analyze_global_trends, analyze_vn_demand, classify_gaps,
)
from taxonomy import validate_taxonomy  # noqa: E402

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
DEFAULT_WEF = os.path.join(BASE_DIR, "data", "processed", "wef", "wef_trends_cleaned.csv")
DEFAULT_JOBS = os.path.join(BASE_DIR, "data", "processed", "vietjobs", "vietjobs_cleaned.csv")
DEFAULT_CURRICULUM = os.path.join(BASE_DIR, "data", "reference", "curriculum", "curriculum_sample.csv")
DEFAULT_OUT = os.path.join(BASE_DIR, "data", "processed", "skill_gap")

EMPTY_CURRICULUM = pd.DataFrame(columns=["program_name", "course_name"])


def display_path(path: str) -> str:
    """Đường dẫn tương đối so với thư mục nhóm nếu được; khác ổ đĩa (Windows) thì trả đường dẫn tuyệt đối."""
    try:
        return os.path.relpath(path, BASE_DIR)
    except ValueError:
        return os.path.abspath(path)


def read_csv_safe(path: str, name: str, required: bool = True) -> pd.DataFrame:
    if not os.path.exists(path):
        if required:
            raise FileNotFoundError(f"[{name}] không tìm thấy tệp: {path}")
        print(f"[!] [{name}] không tìm thấy {path} -> coi như chưa có dữ liệu.")
        return None
    df = pd.read_csv(path, encoding="utf-8-sig")
    if df.empty:
        print(f"[!] [{name}] tệp rỗng: {path}")
    return df


def run(wef_path=DEFAULT_WEF, jobs_path=DEFAULT_JOBS, curriculum_path=DEFAULT_CURRICULUM,
        out_dir=DEFAULT_OUT, cfg: GapConfig = None, write: bool = True) -> dict:
    cfg = cfg or GapConfig()
    errors = validate_taxonomy()
    if errors:
        raise ValueError("Cấu hình taxonomy không hợp lệ:\n  " + "\n  ".join(errors))

    wef = read_csv_safe(wef_path, "WEF")
    jobs = read_csv_safe(jobs_path, "VietJobs")
    curriculum = read_csv_safe(curriculum_path, "Curriculum", required=False)
    if curriculum is None:
        curriculum = EMPTY_CURRICULUM

    # 4.1
    g_items, g_skills = analyze_global_trends(wef, cfg)
    # 4.2
    vn = analyze_vn_demand(jobs, cfg)
    # 4.3
    interest = set(g_skills["skill"]) | set(vn["skills"]["skill"])
    cur = analyze_curriculum(curriculum, skills_of_interest=interest)
    # 4.4
    gap = classify_gaps(g_skills, vn["skills"], cur["coverage"], cur["scope"], cfg)

    summary = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "inputs": {"wef": display_path(wef_path), "vietjobs": display_path(jobs_path),
                   "curriculum": (display_path(curriculum_path)
                                  if os.path.exists(curriculum_path) else None)},
        "survey_scope": {
            "wef_items": int(len(g_items)),
            "wef_items_mapped_to_skills": int(g_items["is_mapped"].sum()),
            "n_jobs": vn["n_jobs"],
            "job_months": vn["months"],
            "jobs_with_at_least_one_skill": int(vn["job_skills"]["job_id"].nunique()),
            "curriculum": cur["scope"],
        },
        "config": cfg.__dict__,
        "global_emerging_fields": g_items.loc[g_items["is_emerging_field"]]
            .sort_values("importance_score", ascending=False)["item_name"].tolist(),
        "global_declining_fields": g_items.loc[g_items["direction"] == "Decreasing", "item_name"].tolist(),
        "vn_top_skills": vn["skills"].head(10)[["skill", "frequency", "share", "vn_trend"]].to_dict("records"),
        "case_counts": {c: int((gap["case"] == c).sum()) for c in RECOMMENDATION},
        "recommendations": gap[gap["case"].isin(list(RECOMMENDATION)[:3])]
            .head(10)[["skill", "case", "recommendation", "priority_score", "confidence"]].to_dict("records"),
        "warnings": [],
    }
    if cur["scope"]["is_sample_data"]:
        summary["warnings"].append("Dữ liệu chương trình đào tạo là dữ liệu MẪU; mọi kết luận ở bước 4.3-4.4 "
                                   "chỉ mang tính minh họa.")
    if cur["scope"]["n_courses"] == 0:
        summary["warnings"].append("Chưa có dữ liệu chương trình đào tạo; mọi kỹ năng được coi là 'Chưa tìm thấy'.")
    unmatched = vn["n_jobs"] - summary["survey_scope"]["jobs_with_at_least_one_skill"]
    if unmatched:
        summary["warnings"].append(f"{unmatched} tin tuyển dụng không trích xuất được kỹ năng nào trong từ điển.")

    result = {"global_items": g_items, "global_skills": g_skills, "vn": vn, "curriculum": cur,
              "gap": gap, "summary": summary}
    if write:
        os.makedirs(out_dir, exist_ok=True)
        outputs = {
            "global_trend_items.csv": g_items, "global_skill_trends.csv": g_skills,
            "vn_skill_demand.csv": vn["skills"], "vn_skill_monthly.csv": vn["monthly"],
            "vn_skill_groups.csv": vn["by_group"], "vn_skill_by_industry.csv": vn["by_industry"],
            "curriculum_course_skills.csv": cur["course_skills"], "curriculum_coverage.csv": cur["coverage"],
            "skill_gap_analysis.csv": gap,
        }
        for name, df in outputs.items():
            df.to_csv(os.path.join(out_dir, name), index=False, encoding="utf-8-sig")
        with open(os.path.join(out_dir, "skill_gap_summary.json"), "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2, default=str)
    return result


def main():
    ap = argparse.ArgumentParser(description="Phân tích khoảng trống đào tạo (Skill Gap)")
    ap.add_argument("--wef", default=DEFAULT_WEF)
    ap.add_argument("--jobs", default=DEFAULT_JOBS)
    ap.add_argument("--curriculum", default=DEFAULT_CURRICULUM)
    ap.add_argument("--out", default=DEFAULT_OUT)
    ap.add_argument("--min-support", type=int, default=GapConfig.min_support)
    ap.add_argument("--vn-high-share", type=float, default=GapConfig.vn_high_share)
    args = ap.parse_args()

    cfg = GapConfig(min_support=args.min_support, vn_high_share=args.vn_high_share)
    res = run(args.wef, args.jobs, args.curriculum, args.out, cfg)
    s = res["summary"]
    print("=== PHÂN TÍCH KHOẢNG TRỐNG ĐÀO TẠO ===")
    print(f"[4.1] WEF: {s['survey_scope']['wef_items']} mục, {s['survey_scope']['wef_items_mapped_to_skills']} "
          f"mục ánh xạ được sang kỹ năng")
    print(f"[4.2] VietJobs: {s['survey_scope']['n_jobs']} tin, {len(res['vn']['skills'])} kỹ năng, "
          f"tháng {', '.join(s['survey_scope']['job_months'])}")
    sc = s["survey_scope"]["curriculum"]
    print(f"[4.3] Chương trình: {sc['n_courses']} học phần / {sc['n_programs']} chương trình "
          f"(mẫu: {sc['is_sample_data']})")
    print("[4.4] Phân loại:")
    for k, v in s["case_counts"].items():
        print(f"      - {k}: {v}")
    for w in s["warnings"]:
        print(f"[!] {w}")
    print(f"[OK] Kết quả: {args.out}")


if __name__ == "__main__":
    main()
