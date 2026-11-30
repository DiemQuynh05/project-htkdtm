"""
Kiểm thử module phân tích khoảng trống đào tạo.
Chạy (từ thư mục nhom05-65httt):  python -m pytest src/skill_gap/tests -v
"""

import json
import math
import os
import unicodedata

import numpy as np
import pandas as pd
import pytest

from analysis import (
    CASE_DEPTH, CASE_INSUFFICIENT, CASE_MET, CASE_NOTABLE, CASE_POTENTIAL, GapConfig, analyze_curriculum,
    analyze_global_trends, analyze_vn_demand, assess_confidence, classify_case, classify_gaps,
    extract_job_skills, infer_depth, two_proportion_pvalue,
)
from extract import extract_skills, normalize_skill_name, normalize_text, split_skill_list
from taxonomy import SKILLS, WEF_ITEM_SKILLS, validate_taxonomy

import run_skill_gap

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
REAL_FILES = all(os.path.exists(p) for p in [run_skill_gap.DEFAULT_WEF, run_skill_gap.DEFAULT_JOBS])


# =============================================================================== taxonomy


def test_taxonomy_is_valid():
    assert validate_taxonomy() == []


def test_every_wef_item_in_data_is_declared():
    if not REAL_FILES:
        pytest.skip("không có dữ liệu WEF")
    wef = pd.read_csv(run_skill_gap.DEFAULT_WEF)
    missing = set(wef["item_name"]) - set(WEF_ITEM_SKILLS)
    assert not missing, f"Mục WEF chưa khai báo ánh xạ: {missing}"


# =============================================================================== extract


@pytest.mark.parametrize("text,expected", [
    ("Python, SQL, Docker", {"Python", "SQL", "Docker"}),
    ("Thành thạo PostgreSQL", {"PostgreSQL"}),            # không được khớp nhầm SQL
    ("NoSQL, MySQL", set()),                              # không có trong từ điển, không khớp SQL
    ("Dashboard Power BI", {"Power BI"}),                 # không khớp thêm 'BI'
    ("BI Analyst", {"Business Intelligence"}),
    ("Apache Spark và Spark Streaming", {"Apache Spark"}),
    ("Xây dựng ETL Pipeline", {"ETL Pipeline"}),
    ("HTML, CSS", set()),                                 # 'ML' trong HTML không phải Machine Learning
    ("JavaScript developer", set()),                      # không khớp Java
    ("Excellent communication", set()),                   # không khớp Excel
    ("AI/ML Researcher", {"Artificial Intelligence", "Machine Learning"}),
    ("Kỹ sư Trí tuệ Nhân tạo", {"Artificial Intelligence"}),
    ("KỸ SƯ TRÍ TUỆ NHÂN TẠO", {"Artificial Intelligence"}),
    ("Ai cũng có thể học", set()),                        # 'Ai' (đại từ) không phải AI
    ("Tuyển dụng tại Hà Nội", set()),                     # 'ai' trong 'tại' không khớp
    ("***MACHINE LEARNING ENGINEER***", {"Machine Learning"}),
    ("học máy và học sâu", {"Machine Learning", "Deep Learning"}),
    ("Kiến thức về CI/CD và Kubernetes", {"CI/CD", "Kubernetes"}),
    ("Scikit-Learn, scikit learn, sklearn", {"Scikit-Learn"}),
])
def test_extract_skills(text, expected):
    assert extract_skills(text) == expected


@pytest.mark.parametrize("value", [None, float("nan"), "", "   ", np.nan])
def test_extract_skills_empty_input(value):
    assert extract_skills(value) == set()


def test_extract_handles_unicode_nfd():
    nfd = unicodedata.normalize("NFD", "Phân tích dữ liệu")
    assert nfd != "Phân tích dữ liệu"
    assert extract_skills(nfd) == {"Data Analysis"}


def test_extract_multiple_texts_union():
    assert extract_skills("Python Developer", "Yêu cầu: Docker") == {"Python", "Docker"}


def test_normalize_text():
    assert normalize_text("  a \n\t b  ") == "a b"
    assert normalize_text(None) == ""
    assert normalize_text(float("nan")) == ""


def test_split_skill_list():
    assert split_skill_list("Python, SQL | Docker; Git\nAWS") == ["Python", "SQL", "Docker", "Git", "AWS"]
    assert split_skill_list(None) == []
    assert split_skill_list(" , ,") == []


def test_normalize_skill_name():
    assert normalize_skill_name("apache spark") == "Apache Spark"
    assert normalize_skill_name("POWER BI") == "Power BI"
    assert normalize_skill_name("Underwater basket weaving") is None


# =============================================================================== 4.2 VN demand


def _jobs(rows):
    return pd.DataFrame(rows, columns=["job_id", "job_title", "required_skills", "job_description",
                                       "posted_date", "industry"])


def test_frequency_counts_each_job_once():
    jobs = _jobs([
        ["J1", "Python Developer", "Python, python, PYTHON", "Cần Python giỏi", "2026-01-05", "IT"],
        ["J2", "Data Analyst", "SQL", "", "2026-01-06", "IT"],
        ["J3", "Kế toán", "", "Không yêu cầu kỹ năng", "2026-01-07", "Tài chính"],
    ])
    res = analyze_vn_demand(jobs, GapConfig(min_support=1))
    freq = res["skills"].set_index("skill")["frequency"]
    assert freq["Python"] == 1
    assert freq["SQL"] == 1
    assert freq["Data Analysis"] == 1
    assert res["n_jobs"] == 3
    assert res["skills"].set_index("skill").loc["Python", "share"] == round(1 / 3, 4)
    assert res["job_skills"]["job_id"].nunique() == 2   # J3 không có kỹ năng


def test_duplicate_job_ids_removed():
    jobs = _jobs([["J1", "Python Developer", "Python", "", "2026-01-01", "IT"]] * 3)
    res = analyze_vn_demand(jobs)
    assert res["n_jobs"] == 1
    assert res["skills"].iloc[0]["share"] == 1.0


def test_vn_missing_job_id_raises():
    with pytest.raises(ValueError, match="job_id"):
        analyze_vn_demand(pd.DataFrame({"job_title": ["Python"]}))


def test_vn_no_text_columns_raises():
    with pytest.raises(ValueError):
        extract_job_skills(pd.DataFrame({"job_id": ["J1"]}))


def test_vn_empty_dataframe():
    res = analyze_vn_demand(_jobs([]))
    assert res["n_jobs"] == 0
    assert res["skills"].empty


def test_vn_without_dates_or_industry():
    jobs = pd.DataFrame({"job_id": ["J1", "J2"], "required_skills": ["Python", "Python, SQL"]})
    res = analyze_vn_demand(jobs, GapConfig(min_support=1))
    assert set(res["skills"]["vn_trend"]) == {"Insufficient"}
    assert res["by_industry"].empty
    assert res["months"] == []


def test_vn_invalid_dates_ignored():
    jobs = _jobs([["J1", "", "Python", "", "not-a-date", "IT"],
                  ["J2", "", "Python", "", "2026-02-01", "IT"]])
    res = analyze_vn_demand(jobs)
    assert res["months"] == ["2026-02"]
    assert res["skills"].iloc[0]["frequency"] == 2


def _trend_jobs(shares, per_month=200, skill="Docker"):
    rows, k = [], 0
    for i, sh in enumerate(shares):
        n_skill = int(round(sh * per_month))
        for j in range(per_month):
            k += 1
            rows.append([f"J{k}", "Engineer", skill if j < n_skill else "Excel", "",
                         f"2026-{i + 1:02d}-10", "IT"])
    return _jobs(rows)


def test_trend_increasing_significant():
    res = analyze_vn_demand(_trend_jobs([0.10, 0.12, 0.20, 0.28, 0.30]))
    row = res["skills"].set_index("skill").loc["Docker"]
    assert row["vn_trend"] == "Increasing"
    assert row["trend_p_value"] < 0.05


def test_trend_decreasing_significant():
    res = analyze_vn_demand(_trend_jobs([0.40, 0.38, 0.30, 0.20, 0.18]))
    assert res["skills"].set_index("skill").loc["Docker", "vn_trend"] == "Decreasing"


def test_trend_noise_is_stable():
    res = analyze_vn_demand(_trend_jobs([0.20, 0.21, 0.19, 0.20, 0.21]))
    assert res["skills"].set_index("skill").loc["Docker", "vn_trend"] == "Stable"


def test_trend_large_change_but_small_sample_is_not_significant():
    # 2 -> 4 tin/tháng trên 20 tin: tăng 100% nhưng không có ý nghĩa thống kê
    res = analyze_vn_demand(_trend_jobs([0.10, 0.10, 0.15, 0.20, 0.20], per_month=20), GapConfig(min_support=5))
    assert res["skills"].set_index("skill").loc["Docker", "vn_trend"] == "Stable"


def test_trend_insufficient_months_or_support():
    res = analyze_vn_demand(_trend_jobs([0.1, 0.3]))  # chỉ 2 tháng
    assert res["skills"].set_index("skill").loc["Docker", "vn_trend"] == "Insufficient"
    res = analyze_vn_demand(_trend_jobs([0.01] * 5, per_month=100))  # 5 tin < min_support 10
    assert res["skills"].set_index("skill").loc["Docker", "vn_trend"] == "Insufficient"


def test_two_proportion_pvalue():
    assert two_proportion_pvalue(10, 100, 10, 100) == 1.0
    assert math.isnan(two_proportion_pvalue(1, 0, 1, 10))
    assert two_proportion_pvalue(0, 100, 0, 100) == 1.0
    # 20% vs 30% với n=500 mỗi nhóm: p ≈ 0.0002
    assert two_proportion_pvalue(100, 500, 150, 500) < 0.001


def test_by_group_and_industry():
    jobs = _jobs([["J1", "", "Python, Docker", "", "2026-01-01", "IT"],
                  ["J2", "", "Docker", "", "2026-01-01", "Bank"]])
    res = analyze_vn_demand(jobs)
    g = res["by_group"].set_index("skill_group")["jobs_requiring_group"]
    assert g["Cloud & DevOps"] == 2 and g["Programming & Backend"] == 1
    bi = res["by_industry"].set_index(["industry", "skill"])["share_in_industry"]
    assert bi[("IT", "Docker")] == 1.0 and bi[("Bank", "Docker")] == 1.0


# =============================================================================== 4.1 global


def _wef(rows):
    return pd.DataFrame(rows, columns=["category", "item_name", "growth_rate_pct", "global_demand_level",
                                       "primary_sector", "vietnam_relevance"])


def test_global_trends_levels_and_direction():
    wef = _wef([
        ["Technology Adoption", "Cloud Computing Platforms", 86, "Very High", "IT", "High"],
        ["Emerging Jobs", "Robotics Engineer", 22, "Moderate", "Manufacturing", "Medium"],
        ["Declining Jobs", "Data Entry Clerk", -32, "Declining", "Admin", "High"],
        ["Emerging Jobs", "Unknown New Job", 10, "High", "X", "Low"],
    ])
    items, skills = analyze_global_trends(wef)
    s = skills.set_index("skill")
    assert s.loc["AWS", "global_level"] == "High"
    assert s.loc["Robotics & Automation", "global_level"] in ("Medium", "Low")
    assert s.loc["AWS", "global_direction"] == "Increasing"
    it = items.set_index("item_name")
    assert it.loc["Data Entry Clerk", "direction"] == "Decreasing"
    assert it.loc["Data Entry Clerk", "importance_score"] == 0.0
    assert not it.loc["Unknown New Job", "is_mapped"]
    assert it.loc["Cloud Computing Platforms", "is_emerging_field"]
    assert not it.loc["Data Entry Clerk", "is_emerging_field"]


def test_global_skill_takes_max_over_items():
    wef = _wef([
        ["Technology Adoption", "Cloud Computing Platforms", 86, "Very High", "IT", "High"],
        ["Emerging Jobs", "DevOps & Cloud Architect", 5, "Moderate", "Cloud", "High"],
    ])
    items, skills = analyze_global_trends(wef)
    s = skills.set_index("skill")
    best = items["importance_score"].max()
    assert s.loc["AWS", "global_score"] == best
    assert s.loc["AWS", "n_related_items"] == 2
    assert "DevOps & Cloud Architect" in s.loc["AWS", "related_items"]
    assert "Kubernetes" in s.index and s.loc["Kubernetes", "n_related_items"] == 1


def test_global_missing_columns_raises():
    with pytest.raises(ValueError, match="WEF"):
        analyze_global_trends(pd.DataFrame({"item_name": ["x"]}))


def test_global_unknown_level_and_bad_growth():
    wef = _wef([["Core Skills", "Creative Thinking & Innovation", "n/a", "???", "Cross", "High"]])
    items, skills = analyze_global_trends(wef)
    assert math.isnan(items.loc[0, "importance_score"])
    assert skills.loc[0, "global_level"] == "Unknown"


def test_global_no_mapped_items():
    items, skills = analyze_global_trends(_wef([["Emerging Jobs", "Fintech Engineer", 28, "High", "Fin", "High"]]))
    assert skills.empty and "global_level" in skills.columns


# =============================================================================== 4.3 curriculum


def _cur(rows, sample=0):
    df = pd.DataFrame(rows, columns=["program_name", "course_name", "description", "learning_outcomes",
                                     "depth_level"])
    df["institution"] = "Trường A"
    df["is_sample"] = sample
    return df


def test_curriculum_declared_and_inferred_depth():
    cur = _cur([
        ["HTTT", "Học máy nâng cao", "", "Huấn luyện mô hình Machine Learning", None],   # suy luận 3
        ["HTTT", "Nhập môn Python", "", "", 1],                                          # khai báo 1
        ["HTTT", "Cơ sở dữ liệu", "Thực hành SQL", "Viết truy vấn SQL", 2],              # khai báo 2
    ])
    res = analyze_curriculum(cur)
    cov = res["coverage"].set_index("skill")
    assert cov.loc["Machine Learning", "max_depth"] == 3
    assert cov.loc["Python", "max_depth"] == 1
    assert cov.loc["SQL", "max_depth"] == 2
    assert res["scope"] == {"n_programs": 1, "n_courses": 3, "institutions": ["Trường A"], "is_sample_data": False}


def test_curriculum_description_only_is_capped_at_basic():
    cur = _cur([["HTTT", "Kho dữ liệu", "Có giới thiệu thêm về Docker", "Thiết kế data warehouse", 3]])
    cov = analyze_curriculum(cur)["coverage"].set_index("skill")
    assert cov.loc["Data Warehouse", "max_depth"] == 3
    assert cov.loc["Docker", "max_depth"] == 1


def test_curriculum_invalid_depth_falls_back_to_inference():
    cur = _cur([["HTTT", "Đồ án Python", "", "", 7], ["HTTT", "Docker cơ bản", "", "", "abc"]])
    cov = analyze_curriculum(cur)["coverage"].set_index("skill")
    assert cov.loc["Python", "max_depth"] == 3   # 'đồ án'
    assert cov.loc["Docker", "max_depth"] == 1   # 'cơ bản'


def test_curriculum_skills_of_interest_and_not_found():
    cur = _cur([["HTTT", "Nhập môn Python", "", "", 1]])
    cov = analyze_curriculum(cur, skills_of_interest={"Python", "Kubernetes"})["coverage"].set_index("skill")
    assert cov.loc["Kubernetes", "coverage_status"] == "Chưa tìm thấy"
    assert cov.loc["Kubernetes", "n_courses"] == 0


def test_curriculum_empty_and_minimal_columns():
    res = analyze_curriculum(pd.DataFrame(columns=["program_name", "course_name"]), skills_of_interest={"SQL"})
    assert res["scope"]["n_courses"] == 0
    assert res["coverage"].iloc[0]["max_depth"] == 0


def test_curriculum_missing_columns_raises():
    with pytest.raises(ValueError, match="Curriculum"):
        analyze_curriculum(pd.DataFrame({"course_name": ["x"]}))


def test_curriculum_sample_flag_detected():
    assert analyze_curriculum(_cur([["P", "Python", "", "", 1]], sample=1))["scope"]["is_sample_data"]
    df = _cur([["P", "Python", "", "", 1]])
    df["is_sample"] = "True"
    assert analyze_curriculum(df)["scope"]["is_sample_data"]


def test_infer_depth_keywords():
    assert infer_depth("Học sâu nâng cao") == 3
    assert infer_depth("Thực hành xây dựng web") == 2
    assert infer_depth("Nhập môn") == 1
    assert infer_depth("Không có từ khóa", None) == 1


# =============================================================================== 4.4 classification


@pytest.mark.parametrize("g,vn,trend,depth,freq,expected", [
    ("High", "High", "Stable", 0, 300, CASE_NOTABLE),
    ("High", "High", "Stable", 2, 300, CASE_DEPTH),
    ("Unknown", "High", "Stable", 0, 300, CASE_DEPTH),       # VN cao, chưa có, toàn cầu chưa rõ
    ("High", "Medium", "Increasing", 1, 100, CASE_POTENTIAL),
    ("High", "Low", "Increasing", 0, 20, CASE_POTENTIAL),
    ("High", "High", "Increasing", 3, 300, CASE_MET),
    ("High", "Medium", "Increasing", 3, 100, CASE_INSUFFICIENT),  # đã chuyên sâu -> không cần đón đầu
    ("High", "Low", "Stable", 0, 0, CASE_INSUFFICIENT),
    ("Low", "Low", "Decreasing", 0, 5, CASE_INSUFFICIENT),
    ("High", "High", "Stable", 0, 5, CASE_INSUFFICIENT),     # 'High' nhưng < min_support -> không tin
    ("High", "High", "Increasing", np.nan, 300, CASE_NOTABLE),
])
def test_classify_case(g, vn, trend, depth, freq, expected):
    assert classify_case(g, vn, trend, depth, freq) == expected


def test_confidence_sample_data_forced_low_and_scope_note():
    scope = {"n_courses": 100, "n_programs": 5, "institutions": ["A"], "is_sample_data": True}
    level, reasons, note = assess_confidence({"frequency": 500, "global_level": "High", "max_depth": 0,
                                              "vn_trend": "Stable"}, scope)
    assert level == "Low"
    assert "MẪU" in reasons
    assert "KHÔNG đồng nghĩa" in note


def test_confidence_high_with_strong_evidence():
    scope = {"n_courses": 100, "n_programs": 5, "institutions": ["A", "B"], "is_sample_data": False}
    level, reasons, note = assess_confidence({"frequency": 500, "global_level": "High", "max_depth": 2,
                                              "vn_trend": "Stable"}, scope)
    assert level == "High" and reasons == ""
    assert "KHÔNG đồng nghĩa" not in note


def test_confidence_low_with_weak_evidence():
    scope = {"n_courses": 3, "n_programs": 1, "institutions": [], "is_sample_data": False}
    level, reasons, _ = assess_confidence({"frequency": 2, "global_level": "Unknown", "max_depth": 0,
                                           "vn_trend": "Insufficient"}, scope)
    assert level == "Low"
    assert "ít bằng chứng" in reasons and "khảo sát chương trình nhỏ" in reasons


def test_classify_gaps_end_to_end_small():
    g_items, g_skills = analyze_global_trends(_wef([
        ["Technology Adoption", "Cloud Computing Platforms", 86, "Very High", "IT", "High"],
        ["Core Skills", "Creative Thinking & Innovation", 40, "Very High", "Cross", "High"],
    ]))
    jobs = _jobs([[f"J{i}", "Engineer", "AWS, SQL" if i % 2 else "AWS", "", "2026-01-01", "IT"]
                  for i in range(40)])
    vn = analyze_vn_demand(jobs)
    cur = analyze_curriculum(_cur([["HTTT", "Cơ sở dữ liệu", "", "Viết truy vấn SQL", 2]]),
                             skills_of_interest=set(g_skills["skill"]) | set(vn["skills"]["skill"]))
    gap = classify_gaps(g_skills, vn["skills"], cur["coverage"], cur["scope"]).set_index("skill")
    assert gap.loc["AWS", "case"] == CASE_NOTABLE
    assert gap.loc["SQL", "case"] == CASE_DEPTH
    assert gap.loc["SQL", "recommendation"] == "Đề xuất học phần / chương trình chuyên sâu"
    assert gap.loc["Creative Thinking", "case"] == CASE_INSUFFICIENT
    assert gap.loc["Creative Thinking", "frequency"] == 0
    assert gap["priority_score"].between(0, 1).all()
    # Sắp xếp: nhóm ưu tiên đứng trước nhóm chưa đủ cơ sở
    order = list(gap["case"])
    assert order.index(CASE_NOTABLE) < order.index(CASE_INSUFFICIENT)


def test_classify_gaps_no_curriculum():
    _, g_skills = analyze_global_trends(_wef([["Technology Adoption", "Cloud Computing Platforms", 86,
                                               "Very High", "IT", "High"]]))
    vn = analyze_vn_demand(_jobs([[f"J{i}", "", "AWS", "", "2026-01-01", "IT"] for i in range(20)]))
    cur = analyze_curriculum(pd.DataFrame(columns=["program_name", "course_name"]),
                             skills_of_interest=set(g_skills["skill"]))
    gap = classify_gaps(g_skills, vn["skills"], cur["coverage"], cur["scope"])
    assert (gap["coverage_status"] == "Chưa tìm thấy").all()
    assert (gap["confidence"] != "High").all()


# =============================================================================== chạy toàn bộ


@pytest.mark.skipif(not REAL_FILES, reason="không có dữ liệu thật trong repo")
def test_run_on_repo_data(tmp_path):
    res = run_skill_gap.run(out_dir=str(tmp_path))
    expected = {"global_trend_items.csv", "global_skill_trends.csv", "vn_skill_demand.csv",
                "vn_skill_monthly.csv", "vn_skill_groups.csv", "vn_skill_by_industry.csv",
                "curriculum_course_skills.csv", "curriculum_coverage.csv", "skill_gap_analysis.csv",
                "skill_gap_summary.json"}
    assert expected <= set(os.listdir(tmp_path))
    summary = json.loads((tmp_path / "skill_gap_summary.json").read_text(encoding="utf-8"))
    assert summary["survey_scope"]["n_jobs"] == res["vn"]["n_jobs"] > 0
    gap = pd.read_csv(tmp_path / "skill_gap_analysis.csv")
    assert gap["skill"].is_unique
    assert set(gap["case"]) <= {CASE_NOTABLE, CASE_POTENTIAL, CASE_DEPTH, CASE_MET, CASE_INSUFFICIENT}
    assert gap["confidence"].isin(["High", "Medium", "Low"]).all()
    assert set(gap["skill"]) <= set(SKILLS)
    # Mọi kỹ năng trong required_skills gốc phải được nhận diện
    jobs = pd.read_csv(run_skill_gap.DEFAULT_JOBS)
    raw = {s.strip() for x in jobs["required_skills"].dropna() for s in x.split(",") if s.strip()}
    assert {normalize_skill_name(s) for s in raw} - {None} == {normalize_skill_name(s) for s in raw}


@pytest.mark.skipif(not REAL_FILES, reason="không có dữ liệu thật trong repo")
def test_run_missing_curriculum_warns(tmp_path):
    res = run_skill_gap.run(curriculum_path=str(tmp_path / "khong_ton_tai.csv"), write=False)
    assert any("Chưa có dữ liệu chương trình" in w for w in res["summary"]["warnings"])
    assert (res["gap"]["max_depth"] == 0).all()


def test_run_missing_required_file_raises(tmp_path):
    with pytest.raises(FileNotFoundError):
        run_skill_gap.run(wef_path=str(tmp_path / "x.csv"), write=False)


def test_run_handles_utf8_bom(tmp_path):
    wef = tmp_path / "wef.csv"
    _wef([["Technology Adoption", "Cloud Computing Platforms", 86, "Very High", "IT", "High"]]).to_csv(
        wef, index=False, encoding="utf-8-sig")
    jobs = tmp_path / "jobs.csv"
    _jobs([[f"J{i}", "", "AWS", "", "2026-01-01", "IT"] for i in range(12)]).to_csv(
        jobs, index=False, encoding="utf-8-sig")
    res = run_skill_gap.run(str(wef), str(jobs), str(tmp_path / "none.csv"), write=False)
    assert res["gap"].set_index("skill").loc["AWS", "case"] == CASE_NOTABLE


# =============================================================================== tích hợp DW (không cần PostgreSQL)

DB_DIR = os.path.join(BASE_DIR, "src", "database")


def _import_etl():
    import importlib.util
    pytest.importorskip("dotenv")
    spec = importlib.util.spec_from_file_location("etl_warehouse", os.path.join(DB_DIR, "etl_warehouse.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_dw_columns_match_sql_table():
    etl = _import_etl()
    sql = open(os.path.join(DB_DIR, "dw_skill_gap.sql"), encoding="utf-8").read()
    table_def = sql[sql.index("CREATE TABLE dw.fact_skill_gap"):sql.index(");", sql.index("CREATE TABLE"))]
    for _, col in etl.SKILL_GAP_COLUMNS:
        assert f"\n    {col} " in table_def, f"Cột {col} không có trong dw.fact_skill_gap"
    # Các giá trị gap_case trong view phải khớp tên trường hợp trong code
    for case in [CASE_NOTABLE, CASE_DEPTH, CASE_POTENTIAL, CASE_MET]:
        assert f"'{case}'" in sql


def test_skill_gap_rows_cleans_nan_inf_and_numpy(tmp_path):
    etl = _import_etl()
    res = run_skill_gap.run(out_dir=str(tmp_path)) if REAL_FILES else None
    if res is None:
        pytest.skip("không có dữ liệu thật")
    df = pd.read_csv(tmp_path / "skill_gap_analysis.csv", encoding="utf-8-sig")
    df.loc[0, "trend_rel_change"] = np.inf
    rows = etl.skill_gap_rows(df)
    assert len(rows) == len(df)
    assert all(len(r) == len(etl.SKILL_GAP_COLUMNS) for r in rows)
    for r in rows:
        for v in r:
            assert v is None or isinstance(v, (str, int, float, bool))
            assert not (isinstance(v, float) and (math.isnan(v) or math.isinf(v)))
    assert rows[0][etl.SKILL_GAP_COLUMNS.index(("trend_rel_change", "trend_rel_change"))] is None


def test_skill_gap_rows_missing_column_raises():
    etl = _import_etl()
    with pytest.raises(ValueError, match="thiếu cột"):
        etl.skill_gap_rows(pd.DataFrame({"skill": ["SQL"]}))
