"""
Phân tích khoảng trống đào tạo (Training / Skill Gap Analysis).

    4.1 analyze_global_trends      : xu hướng kỹ năng toàn cầu (WEF)
    4.2 analyze_vn_demand          : nhu cầu kỹ năng tại Việt Nam (VietJobs)
    4.3 analyze_curriculum         : thực trạng chương trình đào tạo
    4.4 classify_gaps              : đối chiếu 3 nguồn -> phân loại khoảng trống + mức tin cậy

Mọi hàm nhận/trả pandas.DataFrame, không đọc/ghi file -> dễ kiểm thử. Đọc/ghi file nằm ở
run_skill_gap.py.
"""

import math
import re
from dataclasses import dataclass, field

import numpy as np
import pandas as pd

from extract import extract_skills, normalize_text, split_skill_list
from taxonomy import WEF_ITEM_SKILLS, skill_group

# ----------------------------------------------------------------------------- cấu hình


@dataclass
class GapConfig:
    # 4.1 Toàn cầu
    demand_level_score: dict = field(default_factory=lambda: {
        "very high": 1.0, "high": 0.75, "moderate": 0.5, "medium": 0.5, "low": 0.25, "declining": 0.0})
    global_high: float = 0.70          # global_score >= ngưỡng -> High
    global_medium: float = 0.45        # >= ngưỡng -> Medium, còn lại Low
    # 4.2 Việt Nam
    vn_high_share: float = 0.10        # xuất hiện trong >= 10% tin tuyển dụng -> High
    vn_medium_share: float = 0.03      # >= 3% -> Medium
    min_support: int = 10              # số tin tối thiểu để kết luận về xu hướng
    strong_support: int = 50           # số tin để coi là bằng chứng mạnh
    min_months_trend: int = 3          # số tháng tối thiểu để tính xu hướng
    trend_rel_change: float = 0.10     # thay đổi tương đối >= 10% ...
    trend_alpha: float = 0.05          # ... VÀ có ý nghĩa thống kê (p < 0.05) -> Increasing / Decreasing
    # 4.3 Chương trình đào tạo
    min_courses_survey: int = 20       # quy mô khảo sát tối thiểu để tin cậy kết luận "chưa có"
    # 4.4 Trọng số điểm ưu tiên
    w_global: float = 0.35
    w_vn: float = 0.35
    w_trend: float = 0.15
    w_gap: float = 0.15


DEPTH_LABELS = {0: "Chưa tìm thấy", 1: "Cơ bản", 2: "Vận dụng", 3: "Chuyên sâu"}
TREND_SCORE = {"Increasing": 1.0, "Stable": 0.5, "Decreasing": 0.0, "Insufficient": 0.5}

CASE_NOTABLE = "Khoảng trống đào tạo đáng chú ý"
CASE_POTENTIAL = "Lĩnh vực có tiềm năng phát triển"
CASE_DEPTH = "Thiếu hụt về chiều sâu đào tạo"
CASE_MET = "Đào tạo đã đáp ứng tương đối"
CASE_INSUFFICIENT = "Chưa đủ cơ sở đề xuất"

RECOMMENDATION = {
    CASE_NOTABLE: "Ưu tiên nghiên cứu chương trình mới",
    CASE_POTENTIAL: "Đề xuất chương trình đào tạo đón đầu",
    CASE_DEPTH: "Đề xuất chương trình chuyên sâu hoặc bổ sung học phần",
    CASE_MET: "Duy trì, cập nhật nội dung định kỳ",
    CASE_INSUFFICIENT: "Tiếp tục theo dõi và thu thập dữ liệu",
}


def _require(df: pd.DataFrame, cols, name: str):
    missing = [c for c in cols if c not in df.columns]
    if missing:
        raise ValueError(f"[{name}] thiếu cột bắt buộc: {missing}")


def _level(score, high, medium):
    if pd.isna(score):
        return "Unknown"
    if score >= high:
        return "High"
    if score >= medium:
        return "Medium"
    return "Low"


# ----------------------------------------------------------------------------- 4.1


def analyze_global_trends(wef: pd.DataFrame, cfg: GapConfig = GapConfig()):
    """Xu hướng kỹ năng toàn cầu từ WEF.

    Trả về (items, skills):
      items  : 1 dòng / mục WEF với importance_score, direction, mapped_skills
      skills : 1 dòng / kỹ năng chuẩn với global_score, global_level, global_direction,
               related_items (nhóm nghề / xu hướng liên quan), related_sectors
    """
    _require(wef, ["category", "item_name", "growth_rate_pct", "global_demand_level"], "WEF")
    items = wef.copy()
    items["item_name"] = items["item_name"].map(normalize_text)
    items = items[items["item_name"] != ""].drop_duplicates("item_name").reset_index(drop=True)
    items["growth_rate_pct"] = pd.to_numeric(items["growth_rate_pct"], errors="coerce")

    level = items["global_demand_level"].map(lambda v: cfg.demand_level_score.get(normalize_text(v).lower()))
    # Tăng trưởng: xếp hạng phần trăm trong các mục có tăng trưởng dương; mục giảm -> 0
    pos = items["growth_rate_pct"].where(items["growth_rate_pct"] > 0)
    growth_rank = pos.rank(pct=True).fillna(0.0)
    items["level_score"] = level
    items["growth_score"] = growth_rank.round(4)
    items["importance_score"] = (0.5 * level.fillna(0) + 0.5 * growth_rank).round(4)
    items.loc[level.isna() & items["growth_rate_pct"].isna(), "importance_score"] = np.nan
    items["direction"] = np.select(
        [items["growth_rate_pct"] > 0, items["growth_rate_pct"] < 0], ["Increasing", "Decreasing"], "Unknown")
    items["mapped_skills"] = items["item_name"].map(lambda n: ", ".join(WEF_ITEM_SKILLS.get(n, [])))
    items["is_mapped"] = items["mapped_skills"] != ""
    items["is_emerging_field"] = (
        items["category"].isin(["Emerging Jobs", "Technology Adoption"]) & (items["direction"] == "Increasing"))

    rows = []
    for _, it in items.iterrows():
        for s in WEF_ITEM_SKILLS.get(it["item_name"], []):
            rows.append({"skill": s, "item_name": it["item_name"], "category": it["category"],
                         "importance_score": it["importance_score"], "growth_rate_pct": it["growth_rate_pct"],
                         "direction": it["direction"], "sector": it.get("primary_sector", None),
                         "vietnam_relevance": it.get("vietnam_relevance", None)})
    link = pd.DataFrame(rows, columns=["skill", "item_name", "category", "importance_score", "growth_rate_pct",
                                       "direction", "sector", "vietnam_relevance"])
    if link.empty:
        skills = pd.DataFrame(columns=["skill", "global_score", "global_level", "global_direction",
                                       "max_growth_rate_pct", "n_related_items", "related_items",
                                       "related_sectors", "wef_vietnam_relevance"])
    else:
        g = link.groupby("skill")
        skills = pd.DataFrame({
            "global_score": g["importance_score"].max(),
            "max_growth_rate_pct": g["growth_rate_pct"].max(),
            "n_related_items": g["item_name"].nunique(),
            "related_items": g["item_name"].agg(lambda x: "; ".join(sorted(set(x)))),
            "related_sectors": g["sector"].agg(lambda x: "; ".join(sorted({str(v) for v in x if pd.notna(v)}))),
            "wef_vietnam_relevance": g["vietnam_relevance"].agg(
                lambda x: "; ".join(sorted({str(v) for v in x if pd.notna(v)}))),
            "global_direction": g["direction"].agg(
                lambda x: "Increasing" if (x == "Increasing").any() else
                ("Decreasing" if (x == "Decreasing").all() else "Unknown")),
        }).reset_index()
        skills["global_level"] = skills["global_score"].map(
            lambda v: _level(v, cfg.global_high, cfg.global_medium))
    skills["skill_group"] = skills["skill"].map(skill_group)
    return items, skills.sort_values("global_score", ascending=False, na_position="last").reset_index(drop=True)


# ----------------------------------------------------------------------------- 4.2


def extract_job_skills(jobs: pd.DataFrame) -> pd.DataFrame:
    """Bảng cầu nối 1 dòng / (tin tuyển dụng, kỹ năng) - mỗi kỹ năng tính tối đa 1 lần / tin.

    Nguồn: job_title + required_skills + job_description (cột nào không có thì bỏ qua).
    """
    _require(jobs, ["job_id"], "VietJobs")
    text_cols = [c for c in ["job_title", "required_skills", "job_description"] if c in jobs.columns]
    if not text_cols:
        raise ValueError("[VietJobs] cần ít nhất một trong các cột job_title / required_skills / job_description")
    rows = []
    for _, r in jobs.iterrows():
        texts = [r[c] for c in text_cols if c != "required_skills"]
        if "required_skills" in text_cols:
            texts += split_skill_list(r["required_skills"])
        for s in extract_skills(*texts):
            rows.append({"job_id": r["job_id"], "skill": s})
    return pd.DataFrame(rows, columns=["job_id", "skill"]).drop_duplicates()


def two_proportion_pvalue(x1: int, n1: int, x2: int, n2: int) -> float:
    """p-value hai phía của kiểm định z hai tỷ lệ (H0: p1 == p2)."""
    if n1 <= 0 or n2 <= 0:
        return np.nan
    p_pool = (x1 + x2) / (n1 + n2)
    se = math.sqrt(p_pool * (1 - p_pool) * (1 / n1 + 1 / n2))
    if se == 0:
        return 1.0 if x1 / n1 == x2 / n2 else 0.0
    z = (x2 / n2 - x1 / n1) / se
    return float(math.erfc(abs(z) / math.sqrt(2)))


def _monthly_trend(series: pd.DataFrame, freq: int, cfg: GapConfig):
    """series: DataFrame theo tháng (đã sắp xếp) gồm cột frequency, jobs_in_month.

    So sánh nửa đầu và nửa sau của giai đoạn quan sát:
      - rel_change = (share_sau - share_đầu) / share_đầu
      - p_value    = kiểm định z hai tỷ lệ trên số tin thực tế
    Increasing/Decreasing khi |rel_change| >= trend_rel_change VÀ p_value < trend_alpha.
    Trả (label, slope, rel_change, p_value).
    """
    n = len(series)
    if n < cfg.min_months_trend or freq < cfg.min_support:
        return "Insufficient", np.nan, np.nan, np.nan
    share = (series["frequency"] / series["jobs_in_month"]).values.astype(float)
    slope = float(np.polyfit(np.arange(n, dtype=float), share, 1)[0])
    half = n // 2
    head, tail = series.iloc[:half], series.iloc[n - half:]
    x1, n1 = int(head["frequency"].sum()), int(head["jobs_in_month"].sum())
    x2, n2 = int(tail["frequency"].sum()), int(tail["jobs_in_month"].sum())
    first, last = x1 / n1, x2 / n2
    rel = (last - first) / first if first > 0 else (np.inf if last > 0 else 0.0)
    p = two_proportion_pvalue(x1, n1, x2, n2)
    significant = p < cfg.trend_alpha
    if significant and rel >= cfg.trend_rel_change:
        label = "Increasing"
    elif significant and rel <= -cfg.trend_rel_change:
        label = "Decreasing"
    else:
        label = "Stable"
    return label, round(slope, 6), (round(float(rel), 4) if np.isfinite(rel) else rel), round(p, 4)


def analyze_vn_demand(jobs: pd.DataFrame, cfg: GapConfig = GapConfig()):
    """Nhu cầu kỹ năng tại Việt Nam.

    Frequency_i = Σ_j I(skill_i ∈ job_j)  (đếm số tin có chứa kỹ năng, mỗi tin tối đa 1 lần)
    share_i     = Frequency_i / N

    Trả về dict: skills, monthly, by_group, by_industry, job_skills, n_jobs, months
    """
    _require(jobs, ["job_id"], "VietJobs")
    jobs = jobs.drop_duplicates("job_id").copy()
    n_jobs = len(jobs)
    js = extract_job_skills(jobs) if n_jobs else pd.DataFrame(columns=["job_id", "skill"])

    has_date = "posted_date" in jobs.columns
    if has_date:
        jobs["month"] = pd.to_datetime(jobs["posted_date"], errors="coerce", format="mixed").dt.to_period("M").astype(str)
        jobs.loc[jobs["month"] == "NaT", "month"] = np.nan
    else:
        jobs["month"] = np.nan

    freq = js.groupby("skill")["job_id"].nunique().rename("frequency")
    skills = freq.reset_index()
    skills["share"] = (skills["frequency"] / n_jobs).round(4) if n_jobs else 0.0
    skills["skill_group"] = skills["skill"].map(skill_group)

    # Xu hướng theo tháng
    months = sorted(m for m in jobs["month"].dropna().unique())
    jobs_per_month = jobs.dropna(subset=["month"]).groupby("month")["job_id"].nunique()
    jm = js.merge(jobs[["job_id", "month"]], on="job_id").dropna(subset=["month"])
    monthly = (jm.groupby(["skill", "month"])["job_id"].nunique().rename("frequency").reset_index())
    if not monthly.empty:
        full = pd.MultiIndex.from_product([skills["skill"], months], names=["skill", "month"])
        monthly = monthly.set_index(["skill", "month"]).reindex(full, fill_value=0).reset_index()
        monthly["jobs_in_month"] = monthly["month"].map(jobs_per_month)
        monthly["share"] = (monthly["frequency"] / monthly["jobs_in_month"]).round(4)

    trend_rows = []
    for _, r in skills.iterrows():
        series = (monthly[monthly["skill"] == r["skill"]].sort_values("month")
                  if not monthly.empty else pd.DataFrame(columns=["frequency", "jobs_in_month"]))
        label, slope, rel, p = _monthly_trend(series, int(r["frequency"]), cfg)
        trend_rows.append({"skill": r["skill"], "vn_trend": label, "trend_slope": slope,
                           "trend_rel_change": rel, "trend_p_value": p})
    skills = skills.merge(pd.DataFrame(trend_rows, columns=["skill", "vn_trend", "trend_slope",
                                                            "trend_rel_change", "trend_p_value"]),
                          on="skill", how="left")
    skills["vn_level"] = skills["share"].map(lambda v: _level(v, cfg.vn_high_share, cfg.vn_medium_share))
    skills["rank"] = skills["frequency"].rank(ascending=False, method="min").astype(int)
    skills = skills.sort_values(["frequency", "skill"], ascending=[False, True]).reset_index(drop=True)

    # Phân nhóm theo lĩnh vực kỹ năng và theo ngành tuyển dụng
    jsg = js.assign(skill_group=js["skill"].map(skill_group))
    by_group = (jsg.groupby("skill_group")["job_id"].nunique().rename("jobs_requiring_group").reset_index())
    by_group["share"] = (by_group["jobs_requiring_group"] / n_jobs).round(4) if n_jobs else 0.0
    by_group = by_group.sort_values("jobs_requiring_group", ascending=False).reset_index(drop=True)
    if "industry" in jobs.columns:
        ji = js.merge(jobs[["job_id", "industry"]], on="job_id")
        by_industry = ji.groupby(["industry", "skill"])["job_id"].nunique().rename("frequency").reset_index()
        jobs_per_ind = jobs.groupby("industry")["job_id"].nunique()
        by_industry["share_in_industry"] = (
            by_industry["frequency"] / by_industry["industry"].map(jobs_per_ind)).round(4)
    else:
        by_industry = pd.DataFrame(columns=["industry", "skill", "frequency", "share_in_industry"])

    return {"skills": skills, "monthly": monthly, "by_group": by_group, "by_industry": by_industry,
            "job_skills": js, "n_jobs": n_jobs, "months": months}


# ----------------------------------------------------------------------------- 4.3

_DEPTH_KEYWORDS = [
    (3, r"chuyên sâu|nâng cao|advanced|đồ án|capstone|thực tập|chuyên đề|research|nghiên cứu"),
    (2, r"ứng dụng|thực hành|xây dựng|triển khai|lab|project|dự án|vận dụng|phát triển"),
    (1, r"nhập môn|cơ bản|cơ sở|giới thiệu|tổng quan|introduction|fundamentals|đại cương"),
]


def infer_depth(*texts) -> int:
    """Suy luận mức chuyên sâu của học phần (1-3) từ từ khóa khi đề cương không ghi depth_level."""
    t = " ".join(normalize_text(x) for x in texts).lower()
    for level, pat in _DEPTH_KEYWORDS:
        if re.search(pat, t):
            return level
    return 1


def analyze_curriculum(curriculum: pd.DataFrame, skills_of_interest=None):
    """Thực trạng chương trình đào tạo.

    Trả về dict:
      course_skills : 1 dòng / (học phần, kỹ năng) với depth & nguồn bằng chứng
      coverage      : 1 dòng / kỹ năng: số học phần, số chương trình, độ sâu lớn nhất, trạng thái
      scope         : quy mô khảo sát (số chương trình, học phần, cơ sở, dữ liệu mẫu hay thật)
    """
    _require(curriculum, ["program_name", "course_name"], "Curriculum")
    cur = curriculum.copy()
    for c in ["description", "learning_outcomes", "institution", "depth_level", "is_sample", "program_id"]:
        if c not in cur.columns:
            cur[c] = np.nan
    cur["program_id"] = cur["program_id"].fillna(cur["program_name"])
    rows = []
    for _, r in cur.iterrows():
        in_name = extract_skills(r["course_name"])
        in_desc = extract_skills(r["description"])
        in_lo = extract_skills(r["learning_outcomes"])
        declared = pd.to_numeric(pd.Series([r["depth_level"]]), errors="coerce").iloc[0]
        depth = int(declared) if pd.notna(declared) and 1 <= declared <= 3 else infer_depth(
            r["course_name"], r["description"], r["learning_outcomes"])
        for s in in_name | in_desc | in_lo:
            evidence = [n for n, st in [("tên học phần", in_name), ("chuẩn đầu ra", in_lo),
                                        ("mô tả", in_desc)] if s in st]
            # Chỉ nhắc trong mô tả (không có ở tên / chuẩn đầu ra) -> tối đa mức Cơ bản
            eff_depth = depth if (s in in_name or s in in_lo) else min(depth, 1)
            rows.append({"program_id": r["program_id"], "program_name": r["program_name"],
                         "institution": r["institution"], "course_code": r.get("course_code", np.nan),
                         "course_name": r["course_name"], "skill": s, "depth": eff_depth,
                         "depth_source": "khai báo" if pd.notna(declared) else "suy luận từ từ khóa",
                         "evidence": ", ".join(evidence)})
    cs = pd.DataFrame(rows, columns=["program_id", "program_name", "institution", "course_code", "course_name",
                                     "skill", "depth", "depth_source", "evidence"])
    if cs.empty:
        coverage = pd.DataFrame(columns=["skill", "n_courses", "n_programs", "max_depth", "courses"])
    else:
        g = cs.groupby("skill")
        coverage = pd.DataFrame({
            "n_courses": g["course_name"].nunique(),
            "n_programs": g["program_id"].nunique(),
            "max_depth": g["depth"].max(),
            "courses": g["course_name"].agg(lambda x: "; ".join(sorted(set(x)))),
        }).reset_index()
    if skills_of_interest is not None:
        coverage = (pd.DataFrame({"skill": sorted(set(skills_of_interest))})
                    .merge(coverage, on="skill", how="left"))
    coverage["n_courses"] = coverage["n_courses"].fillna(0).astype(int)
    coverage["n_programs"] = coverage["n_programs"].fillna(0).astype(int)
    coverage["max_depth"] = coverage["max_depth"].fillna(0).astype(int)
    coverage["courses"] = coverage["courses"].fillna("")
    coverage["coverage_status"] = coverage["max_depth"].map(DEPTH_LABELS)

    is_sample = cur["is_sample"].fillna(0).astype(str).str.lower().isin(["1", "true", "yes", "1.0"])
    scope = {
        "n_programs": int(cur["program_id"].nunique()),
        "n_courses": int(len(cur)),
        "institutions": sorted({str(x) for x in cur["institution"].dropna()}),
        "is_sample_data": bool(is_sample.any()),
    }
    return {"course_skills": cs, "coverage": coverage, "scope": scope}


# ----------------------------------------------------------------------------- 4.4


def classify_case(global_level, vn_level, vn_trend, max_depth, vn_frequency, cfg: GapConfig = GapConfig()):
    """Quy tắc phân loại (áp dụng theo thứ tự).

    1. Toàn cầu High & VN High & đào tạo chưa có (depth 0)        -> Khoảng trống đáng chú ý
    2. VN High & đào tạo chưa chuyên sâu (depth < 3)               -> Thiếu hụt chiều sâu
    3. Toàn cầu High & VN đang tăng & đào tạo chưa chuyên sâu      -> Lĩnh vực tiềm năng
    4. VN High & đào tạo chuyên sâu (depth 3)                      -> Đào tạo đã đáp ứng (bổ sung)
    5. Còn lại / thiếu bằng chứng                                   -> Chưa đủ cơ sở
    Nhu cầu VN chỉ được coi là "High"/"đang tăng" khi số tin >= min_support.
    """
    enough_vn = vn_frequency is not None and not pd.isna(vn_frequency) and vn_frequency >= cfg.min_support
    vn_high = enough_vn and vn_level == "High"
    vn_up = enough_vn and vn_trend == "Increasing"
    g_high = global_level == "High"
    depth = 0 if pd.isna(max_depth) else int(max_depth)

    if g_high and vn_high and depth == 0:
        return CASE_NOTABLE
    if vn_high and depth < 3:
        return CASE_DEPTH
    if g_high and vn_up and depth < 3:
        return CASE_POTENTIAL
    if vn_high and depth == 3:
        return CASE_MET
    return CASE_INSUFFICIENT


def assess_confidence(row, scope: dict, cfg: GapConfig = GapConfig()):
    """Mức tin cậy & ghi chú phạm vi khảo sát cho từng nhận định."""
    points, reasons = 0, []
    freq = row.get("frequency", 0) or 0
    if freq >= cfg.strong_support:
        points += 2
    elif freq >= cfg.min_support:
        points += 1
        reasons.append(f"chỉ {int(freq)} tin tuyển dụng nhắc tới")
    else:
        reasons.append(f"ít bằng chứng tuyển dụng ({int(freq)} tin < {cfg.min_support})")
    if row.get("global_level") in ("High", "Medium", "Low"):
        points += 1
    else:
        reasons.append("không có dữ liệu xu hướng toàn cầu tương ứng")
    if scope["n_courses"] >= cfg.min_courses_survey:
        points += 1
    else:
        reasons.append(f"khảo sát chương trình nhỏ ({scope['n_courses']} học phần)")
    if row.get("vn_trend") == "Insufficient":
        reasons.append("chuỗi thời gian chưa đủ để kết luận xu hướng")

    level = "High" if points >= 4 else ("Medium" if points >= 2 else "Low")
    if scope.get("is_sample_data"):
        level = "Low"
        reasons.append("dữ liệu chương trình đào tạo là dữ liệu MẪU minh họa")

    inst = ", ".join(scope["institutions"]) or "không rõ cơ sở"
    scope_note = f"Khảo sát {scope['n_courses']} học phần / {scope['n_programs']} chương trình ({inst})."
    if int(row.get("max_depth", 0) or 0) == 0:
        scope_note += (" Không tìm thấy kỹ năng trong phạm vi khảo sát - điều này KHÔNG đồng nghĩa "
                       "chương trình chưa tồn tại tại Việt Nam.")
    return level, "; ".join(reasons), scope_note


def classify_gaps(global_skills: pd.DataFrame, vn_skills: pd.DataFrame, coverage: pd.DataFrame,
                  scope: dict, cfg: GapConfig = GapConfig()) -> pd.DataFrame:
    """Đối chiếu 3 nguồn -> bảng khoảng trống đào tạo, xếp theo điểm ưu tiên."""
    all_skills = sorted(set(global_skills["skill"]) | set(vn_skills["skill"]))
    df = pd.DataFrame({"skill": all_skills})
    df = df.merge(global_skills[["skill", "global_score", "global_level", "global_direction",
                                 "max_growth_rate_pct", "related_items", "related_sectors"]],
                  on="skill", how="left")
    df = df.merge(vn_skills[["skill", "frequency", "share", "vn_level", "vn_trend", "trend_rel_change"]],
                  on="skill", how="left")
    df = df.merge(coverage[["skill", "n_courses", "n_programs", "max_depth", "coverage_status", "courses"]],
                  on="skill", how="left")
    df["skill_group"] = df["skill"].map(skill_group)
    df["global_level"] = df["global_level"].fillna("Unknown")
    df["frequency"] = df["frequency"].fillna(0).astype(int)
    df["share"] = df["share"].fillna(0.0)
    df["vn_level"] = df["vn_level"].fillna("Low")
    df["vn_trend"] = df["vn_trend"].fillna("Insufficient")
    for c in ["n_courses", "n_programs", "max_depth"]:
        df[c] = df[c].fillna(0).astype(int)
    df["coverage_status"] = df["max_depth"].map(DEPTH_LABELS)
    df["courses"] = df["courses"].fillna("")

    df["case"] = [classify_case(r.global_level, r.vn_level, r.vn_trend, r.max_depth, r.frequency, cfg)
                  for r in df.itertuples()]
    df["recommendation"] = df["case"].map(RECOMMENDATION)
    # Diễn giải cụ thể cho trường hợp thiếu chiều sâu
    mask = (df["case"] == CASE_DEPTH) & (df["max_depth"] == 0)
    df.loc[mask, "recommendation"] = "Bổ sung học phần mới (chưa tìm thấy trong chương trình khảo sát)"
    mask = (df["case"] == CASE_DEPTH) & (df["max_depth"] > 0)
    df.loc[mask, "recommendation"] = "Đề xuất học phần / chương trình chuyên sâu"

    max_share = df["share"].max() or 1.0
    df["priority_score"] = (
        cfg.w_global * df["global_score"].fillna(0)
        + cfg.w_vn * df["share"] / max_share
        + cfg.w_trend * df["vn_trend"].map(TREND_SCORE).fillna(0.5)
        + cfg.w_gap * (1 - df["max_depth"] / 3)
    ).round(4)
    df.loc[df["case"] == CASE_INSUFFICIENT, "priority_score"] = (
        df.loc[df["case"] == CASE_INSUFFICIENT, "priority_score"] * 0.5).round(4)

    conf = [assess_confidence(r._asdict(), scope, cfg) for r in df.itertuples(index=False)]
    df["confidence"] = [c[0] for c in conf]
    df["confidence_reasons"] = [c[1] for c in conf]
    df["scope_note"] = [c[2] for c in conf]

    order = {CASE_NOTABLE: 0, CASE_DEPTH: 1, CASE_POTENTIAL: 2, CASE_MET: 3, CASE_INSUFFICIENT: 4}
    df = (df.assign(_o=df["case"].map(order))
            .sort_values(["_o", "priority_score"], ascending=[True, False])
            .drop(columns="_o").reset_index(drop=True))
    return df
