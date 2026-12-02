import json
import os

import pandas as pd


PRIORITY_WEIGHTS = {
    "global_trend": 0.25,
    "local_demand": 0.25,
    "training_gap": 0.25,
    "future_potential": 0.15,
    "feasibility": 0.10,
}

ACTIONABLE_CASES = {
    "Khoảng trống đào tạo đáng chú ý",
    "Lĩnh vực có tiềm năng phát triển",
    "Thiếu hụt về chiều sâu đào tạo",
}

FUTURE_TREND_SCORE = {
    "Increasing": 1.0,
    "Stable": 0.5,
    "Decreasing": 0.0,
}

PROGRAM_DEFINITIONS = [
    {
        "id": "ai-data-mlops",
        "name": "Trí tuệ nhân tạo, Khoa học dữ liệu & MLOps",
        "english_name": "AI, Applied Data Science & MLOps",
        "field": "AI & Data Science",
        "groups": ["AI & Data Science", "Programming & Backend", "Cloud & DevOps"],
        "duration": "Dự kiến 2 học kỳ; cần thẩm định khối lượng tín chỉ.",
        "format": "Chương trình chuyên sâu / chứng chỉ nghề nghiệp; kết hợp bài giảng, phòng lab và đồ án.",
        "audience": "Sinh viên CNTT, khoa học dữ liệu và kỹ sư phần mềm có nền tảng lập trình.",
        "entry_requirements": "Khuyến nghị có kiến thức lập trình cơ bản, đại số tuyến tính và xác suất thống kê; cần đơn vị đào tạo xác nhận điều kiện tuyển sinh.",
        "objectives": [
            "Trang bị năng lực xử lý dữ liệu và xây dựng quy trình học máy có thể tái lập.",
            "Lựa chọn, huấn luyện và đánh giá mô hình AI theo bài toán thực tế.",
            "Đóng gói và triển khai mô hình vào môi trường vận hành có giám sát.",
        ],
        "learning_outcomes": {
            "knowledge": "Giải thích được quy trình phân tích dữ liệu, học máy, học sâu và vòng đời triển khai mô hình.",
            "professional_skills": "Sử dụng Python, thư viện học máy và công cụ triển khai để xây dựng giải pháp AI.",
            "practical_skills": "Thực hiện tiền xử lý dữ liệu, đánh giá mô hình, đóng gói và kiểm thử ứng dụng.",
            "workplace_application": "Hoàn thành một đồ án AI có tài liệu, mã nguồn, quy trình triển khai và tiêu chí đánh giá.",
        },
        "modules": [
            {
                "title": "Python và nền tảng phân tích dữ liệu",
                "content": "Lập trình Python, xử lý dữ liệu dạng bảng và quy trình phân tích khám phá.",
                "skills": ["Python", "Pandas", "Data Analysis", "Statistics"],
            },
            {
                "title": "Học máy và đánh giá mô hình",
                "content": "Chuẩn bị dữ liệu, xây dựng pipeline, lựa chọn thuật toán và đánh giá mô hình.",
                "skills": ["Machine Learning", "Scikit-Learn"],
            },
            {
                "title": "AI ứng dụng, học sâu và xử lý ngôn ngữ",
                "content": "Ứng dụng AI, mạng học sâu và kỹ thuật xử lý ngôn ngữ trên bài toán được thẩm định.",
                "skills": ["Artificial Intelligence", "PyTorch", "TensorFlow", "Deep Learning", "NLP"],
            },
            {
                "title": "Đóng gói, triển khai và vận hành mô hình",
                "content": "Quản lý mã nguồn, đóng gói môi trường, triển khai dịch vụ và kiểm thử khả năng vận hành.",
                "skills": ["Docker", "Git", "AWS", "Azure", "GCP", "CI/CD", "Kubernetes"],
            },
            {
                "title": "Đồ án tích hợp AI",
                "content": "Tích hợp dữ liệu, mô hình, dịch vụ triển khai và báo cáo đánh giá trong một sản phẩm mẫu.",
                "skills": ["Machine Learning", "Data Analysis", "Artificial Intelligence", "Docker"],
            },
        ],
        "implementation": {
            "faculty": "Giảng viên AI / khoa học dữ liệu, kỹ sư phần mềm và chuyên gia triển khai mô hình; cần thẩm định nhân lực thực tế.",
            "facilities": "Phòng máy, môi trường thực hành dữ liệu và hạ tầng tính toán phù hợp với quy mô lớp.",
            "technology": "Python, công cụ học máy, Git, Docker và môi trường cloud; lựa chọn phiên bản/cấp phép theo ngân sách.",
            "industry": "Kết nối doanh nghiệp để cung cấp bài toán, dữ liệu được phép sử dụng và phản biện đồ án.",
            "validation": "Rà soát quyền sử dụng dữ liệu, yêu cầu bảo mật, năng lực giảng viên, chi phí GPU/cloud và tiêu chí đánh giá mô hình.",
        },
    },
    {
        "id": "cloud-platform",
        "name": "Điện toán đám mây & Kỹ thuật nền tảng",
        "english_name": "Cloud & Platform Engineering",
        "field": "Cloud & DevOps",
        "groups": ["Cloud & DevOps"],
        "duration": "Dự kiến 2 học kỳ; cần thẩm định khối lượng tín chỉ.",
        "format": "Chương trình chuyên sâu / chứng chỉ nghề nghiệp; trọng tâm thực hành và triển khai.",
        "audience": "Sinh viên CNTT, kỹ sư hệ thống và lập trình viên muốn phát triển năng lực triển khai dịch vụ.",
        "entry_requirements": "Khuyến nghị có kiến thức hệ điều hành, mạng máy tính, Git và lập trình cơ bản; cần đơn vị đào tạo xác nhận điều kiện tuyển sinh.",
        "objectives": [
            "Trang bị kiến thức về kiến trúc và dịch vụ điện toán đám mây.",
            "Phát triển năng lực đóng gói, triển khai và vận hành ứng dụng.",
            "Rèn luyện kỹ năng lựa chọn nền tảng theo yêu cầu kỹ thuật và chi phí.",
        ],
        "learning_outcomes": {
            "knowledge": "Mô tả được thành phần cloud, mô hình triển khai và quy trình phát hành phần mềm.",
            "professional_skills": "Sử dụng dịch vụ cloud và công cụ container để triển khai ứng dụng có kiểm soát.",
            "practical_skills": "Thiết lập môi trường, đóng gói dịch vụ, quản lý mã nguồn và xử lý sự cố triển khai cơ bản.",
            "workplace_application": "Xây dựng được môi trường triển khai mẫu có tài liệu cấu hình, kiểm thử và dự toán tài nguyên.",
        },
        "modules": [
            {
                "title": "Nền tảng cloud và kiến trúc dịch vụ",
                "content": "Mô hình dịch vụ cloud, kiến trúc ứng dụng và thực hành trên nền tảng được cơ sở đào tạo lựa chọn.",
                "skills": ["AWS", "Azure", "GCP", "Cloud Computing"],
            },
            {
                "title": "Linux, Git và đóng gói ứng dụng",
                "content": "Quản lý mã nguồn, cấu hình môi trường và đóng gói ứng dụng bằng container.",
                "skills": ["Git", "Docker"],
            },
            {
                "title": "Tự động hóa triển khai và điều phối",
                "content": "Khái niệm pipeline, cấu hình triển khai và điều phối workload; phạm vi cần đối chiếu với nhu cầu tuyển dụng thực tế.",
                "skills": ["CI/CD", "Kubernetes", "Docker"],
            },
            {
                "title": "Đồ án triển khai dịch vụ cloud",
                "content": "Triển khai ứng dụng mẫu, kiểm thử khả năng vận hành và trình bày phương án chi phí.",
                "skills": ["AWS", "Azure", "GCP", "Docker", "Git"],
            },
        ],
        "implementation": {
            "faculty": "Giảng viên hệ thống / mạng và kỹ sư cloud; cần thẩm định kinh nghiệm vận hành thực tế.",
            "facilities": "Phòng lab có kết nối mạng ổn định, máy ảo hoặc tài khoản cloud sandbox với hạn mức chi phí.",
            "technology": "Linux, Git, Docker và nền tảng cloud được chọn; cần đánh giá chính sách cấp phép và giới hạn tài khoản.",
            "industry": "Hợp tác doanh nghiệp cloud / vận hành hệ thống để phản biện kiến trúc và bài tập triển khai.",
            "validation": "Rà soát chi phí cloud, bảo mật tài khoản, quản lý secrets, hạn mức thực hành và cập nhật chứng chỉ nhà cung cấp.",
        },
    },
    {
        "id": "data-engineering-bi",
        "name": "Kỹ thuật dữ liệu & Phân tích kinh doanh",
        "english_name": "Data Engineering & Business Intelligence",
        "field": "Data Engineering & BI",
        "groups": ["Database & BI", "Data Engineering & Big Data"],
        "duration": "Dự kiến 2 học kỳ; cần thẩm định khối lượng tín chỉ.",
        "format": "Chương trình chuyên sâu / chứng chỉ nghề nghiệp; kết hợp pipeline dữ liệu và đồ án BI.",
        "audience": "Sinh viên hệ thống thông tin, chuyên viên phân tích nghiệp vụ và người làm dữ liệu có nền tảng SQL.",
        "entry_requirements": "Khuyến nghị có kiến thức cơ sở dữ liệu và SQL; cần đơn vị đào tạo xác nhận điều kiện tuyển sinh.",
        "objectives": [
            "Phát triển năng lực thiết kế mô hình và kho dữ liệu phục vụ phân tích.",
            "Xây dựng quy trình ETL và điều phối tác vụ dữ liệu.",
            "Chuyển dữ liệu thành báo cáo và insight có thể sử dụng trong quyết định nghiệp vụ.",
        ],
        "learning_outcomes": {
            "knowledge": "Giải thích được mô hình dữ liệu, kiến trúc kho dữ liệu, ETL và nguyên tắc BI.",
            "professional_skills": "Thiết kế truy vấn, mô hình dữ liệu và quy trình xử lý dữ liệu theo yêu cầu báo cáo.",
            "practical_skills": "Xây dựng pipeline thực hành và dashboard có chú giải về nguồn, chỉ số và phạm vi.",
            "workplace_application": "Trình bày một sản phẩm dữ liệu tích hợp từ nguồn đầu vào tới báo cáo phục vụ nghiệp vụ.",
        },
        "modules": [
            {
                "title": "SQL, cơ sở dữ liệu và mô hình hóa",
                "content": "Truy vấn, chuẩn hóa và thiết kế mô hình dữ liệu cho phân tích.",
                "skills": ["SQL", "PostgreSQL", "Data Modeling"],
            },
            {
                "title": "Kho dữ liệu và quy trình ETL",
                "content": "Thiết kế kho dữ liệu, làm sạch dữ liệu và xây dựng pipeline có lịch chạy.",
                "skills": ["Data Warehouse", "ETL Pipeline", "Apache Airflow"],
            },
            {
                "title": "Xử lý dữ liệu quy mô lớn",
                "content": "Làm quen công cụ xử lý phân tán theo quy mô và hạ tầng thực tế của cơ sở đào tạo.",
                "skills": ["Apache Spark", "Hadoop", "Big Data"],
            },
            {
                "title": "Phân tích và trực quan hóa dữ liệu",
                "content": "Xây dựng dashboard, chọn biểu đồ và truyền đạt insight với bối cảnh và nguồn dữ liệu rõ ràng.",
                "skills": ["Tableau", "Power BI", "Excel", "Business Intelligence"],
            },
            {
                "title": "Đồ án tích hợp dữ liệu và BI",
                "content": "Thực hiện quy trình từ nguồn dữ liệu tới dashboard và bảo vệ quyết định thiết kế.",
                "skills": ["Data Warehouse", "ETL Pipeline", "Tableau", "Power BI"],
            },
        ],
        "implementation": {
            "faculty": "Giảng viên cơ sở dữ liệu / BI và chuyên gia data engineering; cần thẩm định kinh nghiệm thực tế.",
            "facilities": "Máy chủ hoặc môi trường cloud lab, bộ dữ liệu thực hành được cấp phép và công cụ BI phù hợp.",
            "technology": "PostgreSQL, công cụ ETL / orchestration và Tableau hoặc Power BI theo điều kiện bản quyền.",
            "industry": "Kết nối doanh nghiệp để xác thực use case, tiêu chuẩn dữ liệu và tiêu chí dashboard.",
            "validation": "Rà soát nguồn dữ liệu, bảo vệ dữ liệu cá nhân, license công cụ, quy mô hạ tầng và khả năng duy trì pipeline.",
        },
    },
]


def _read_csv(data_dir, filename, required_columns):
    path = os.path.join(data_dir, filename)
    if not os.path.exists(path):
        raise FileNotFoundError(f"Thiếu tệp đầu vào {filename}; hãy chạy lại src/skill_gap/run_skill_gap.py.")
    try:
        frame = pd.read_csv(path, encoding="utf-8-sig")
    except pd.errors.EmptyDataError as exc:
        raise ValueError(f"Tệp {filename} không có dữ liệu hoặc header hợp lệ.") from exc
    missing_columns = sorted(set(required_columns) - set(frame.columns))
    if missing_columns:
        raise ValueError(f"Tệp {filename} thiếu cột bắt buộc: {', '.join(missing_columns)}.")
    if frame.empty:
        raise ValueError(f"Tệp {filename} không có bản ghi để phân tích.")
    return frame


def _json_records(frame, limit=None):
    if limit is not None:
        frame = frame.head(limit)
    return json.loads(frame.to_json(orient="records", force_ascii=False))


def _score_components(skills, max_job_share):
    global_values = pd.to_numeric(skills["global_score"], errors="coerce").dropna()
    demand_values = pd.to_numeric(skills["share"], errors="coerce").dropna()
    depth_values = pd.to_numeric(skills["max_depth"], errors="coerce").dropna()
    trend_values = skills["global_direction"].map(FUTURE_TREND_SCORE).dropna()

    scores = {
        "global_trend": float(global_values.mean()) if not global_values.empty else None,
        "local_demand": (
            float((demand_values / max_job_share).clip(0, 1).mean())
            if not demand_values.empty and max_job_share > 0 else None
        ),
        "training_gap": (
            float((1 - depth_values.clip(0, 3) / 3).mean())
            if not depth_values.empty else None
        ),
        "future_potential": float(trend_values.mean()) if not trend_values.empty else None,
        "feasibility": None,
    }
    known_weight = sum(
        PRIORITY_WEIGHTS[key] for key, value in scores.items() if value is not None
    )
    weighted_score = sum(
        PRIORITY_WEIGHTS[key] * value
        for key, value in scores.items()
        if value is not None
    )
    scores_percent = {
        key: round(value * 100, 1) if value is not None else None
        for key, value in scores.items()
    }
    return {
        "components": scores_percent,
        "available_weight_pct": round(known_weight * 100, 1),
        "provisional_score": round(weighted_score / known_weight * 100, 1) if known_weight else None,
    }


def _build_programs(gaps, summary):
    min_support = int(summary.get("config", {}).get("min_support", 10))
    max_job_share = float(pd.to_numeric(gaps["share"], errors="coerce").fillna(0).max())
    proposals = []

    for definition in PROGRAM_DEFINITIONS:
        all_related = gaps[gaps["skill_group"].isin(definition["groups"])].copy()
        focus = all_related[all_related["case"].isin(ACTIONABLE_CASES)].copy()
        if focus.empty:
            continue

        score = _score_components(focus, max_job_share)
        focus = focus.sort_values(
            ["priority_score", "frequency"], ascending=[False, False], na_position="last"
        )
        skills = _json_records(focus)
        related_records = _json_records(all_related)
        gap_counts = focus["case"].value_counts().to_dict()
        uncovered = focus[pd.to_numeric(focus["n_courses"], errors="coerce").fillna(0) == 0]
        high_demand = focus[
            (focus["vn_level"] == "High")
            & (pd.to_numeric(focus["frequency"], errors="coerce").fillna(0) >= min_support)
        ]

        modules = []
        related_names = set(all_related["skill"].dropna().astype(str))
        for module_index, module in enumerate(definition["modules"], start=1):
            module_skills = [name for name in module["skills"] if name in related_names]
            if module_skills:
                modules.append({
                    "order": module_index,
                    "title": module["title"],
                    "content": module["content"],
                    "skills": module_skills,
                })

        confidence_levels = {"Low": 1, "Medium": 2, "High": 3}
        confidence_values = [
            value for value in focus["confidence"].dropna().astype(str).tolist()
            if value in confidence_levels
        ]
        confidence = (
            min(confidence_values, key=lambda value: confidence_levels[value])
            if confidence_values else "Chưa đủ dữ liệu"
        )
        confidence_reasons = sorted({
            reason.strip()
            for value in focus["confidence_reasons"].dropna().astype(str)
            for reason in value.split(";")
            if reason.strip()
        })

        proposals.append({
            "id": definition["id"],
            "name": definition["name"],
            "english_name": definition["english_name"],
            "field": definition["field"],
            "groups": definition["groups"],
            "duration": definition["duration"],
            "format": definition["format"],
            "audience": definition["audience"],
            "entry_requirements": definition["entry_requirements"],
            "objectives": definition["objectives"],
            "learning_outcomes": definition["learning_outcomes"],
            "implementation": definition["implementation"],
            "modules": modules,
            "focus_skills": skills,
            "related_skills": related_records,
            "skill_count": int(focus["skill"].nunique()),
            "notable_gap_count": int(gap_counts.get("Khoảng trống đào tạo đáng chú ý", 0)),
            "depth_gap_count": int(gap_counts.get("Thiếu hụt về chiều sâu đào tạo", 0)),
            "potential_count": int(gap_counts.get("Lĩnh vực có tiềm năng phát triển", 0)),
            "uncovered_count": int(uncovered["skill"].nunique()),
            "high_demand_count": int(high_demand["skill"].nunique()),
            "priority_components": score["components"],
            "available_weight_pct": score["available_weight_pct"],
            "provisional_score": score["provisional_score"],
            "confidence": confidence,
            "confidence_reasons": confidence_reasons,
            "priority_rank": None,
            "priority_level": "Chưa đủ dữ liệu",
            "basis": {
                "global_trend_skills": _json_records(
                    focus[focus["global_direction"] == "Increasing"].sort_values(
                        "global_score", ascending=False, na_position="last"
                    )[["skill", "global_score", "global_direction", "max_growth_rate_pct"]],
                    5,
                ),
                "local_demand_skills": _json_records(
                    focus.sort_values("frequency", ascending=False, na_position="last")[
                        ["skill", "frequency", "share", "vn_level", "vn_trend"]
                    ],
                    5,
                ),
                "coverage_skills": _json_records(
                    focus[["skill", "n_courses", "n_programs", "max_depth", "coverage_status", "courses"]]
                    .sort_values(["max_depth", "n_courses"], ascending=[True, True]),
                    8,
                ),
                "confidence_reasons": confidence_reasons,
            },
            "content_origin": (
                "Nhóm kỹ năng và điểm thành phần được tính từ dữ liệu Skill Gap. "
                "Tên, mục tiêu và khung học phần là đề xuất theo quy tắc do dự án xây dựng, "
                "không phải nội dung do mô hình AI sinh."
            ),
        })

    proposals.sort(
        key=lambda item: (
            item["provisional_score"] is None,
            -(item["provisional_score"] or 0),
            item["name"],
        )
    )
    count = len(proposals)
    index = 0
    while index < count:
        score = proposals[index]["provisional_score"]
        end = index + 1
        while end < count and proposals[end]["provisional_score"] == score:
            end += 1
        if score is None:
            for proposal in proposals[index:end]:
                proposal["priority_rank"] = None
                proposal["priority_level"] = "Chưa đủ dữ liệu"
        else:
            average_rank = ((index + 1) + end) / 2
            relative_position = (average_rank - 0.5) / count
            if relative_position <= 1 / 3:
                priority_level = "Cao"
            elif relative_position <= 2 / 3:
                priority_level = "Trung bình"
            else:
                priority_level = "Thấp"
            for proposal in proposals[index:end]:
                proposal["priority_rank"] = index + 1
                proposal["priority_level"] = priority_level
        index = end
    return proposals


def build_training_recommendations(data_dir):
    analysis = _read_csv(
        data_dir,
        "skill_gap_analysis.csv",
        [
            "skill", "skill_group", "case", "recommendation", "priority_score",
            "global_score", "global_direction", "max_growth_rate_pct", "frequency",
            "share", "vn_level", "vn_trend", "n_courses", "n_programs",
            "max_depth", "coverage_status", "courses", "confidence",
            "confidence_reasons", "scope_note",
        ],
    )
    global_trends = _read_csv(
        data_dir,
        "global_skill_trends.csv",
        ["skill", "global_score", "global_direction", "max_growth_rate_pct", "skill_group"],
    )
    vietnam_demand = _read_csv(
        data_dir,
        "vn_skill_demand.csv",
        ["skill", "frequency", "share", "skill_group", "vn_level", "vn_trend"],
    )
    coverage = _read_csv(
        data_dir,
        "curriculum_coverage.csv",
        ["skill", "n_courses", "n_programs", "max_depth", "courses", "coverage_status"],
    )
    summary_path = os.path.join(data_dir, "skill_gap_summary.json")
    if not os.path.exists(summary_path):
        raise FileNotFoundError(
            "Thiếu tệp skill_gap_summary.json; hãy chạy lại src/skill_gap/run_skill_gap.py."
        )
    with open(summary_path, encoding="utf-8") as summary_file:
        summary = json.load(summary_file)

    job_count = int(summary.get("survey_scope", {}).get("n_jobs", 0))
    curriculum_scope = summary.get("survey_scope", {}).get("curriculum", {})
    job_months = summary.get("survey_scope", {}).get("job_months", [])
    config = summary.get("config", {})

    global_top = global_trends.sort_values(
        ["global_score", "skill"], ascending=[False, True], na_position="last"
    )
    vietnam_top = vietnam_demand.sort_values(
        ["frequency", "skill"], ascending=[False, True], na_position="last"
    )
    coverage_top = coverage.sort_values(
        ["n_courses", "max_depth", "skill"],
        ascending=[False, False, True],
        na_position="last",
    )
    demand_coverage = analysis.sort_values(
        ["frequency", "skill"], ascending=[False, True], na_position="last"
    ).head(10).copy()
    total_courses = int(curriculum_scope.get("n_courses", 0))
    demand_coverage["job_share_pct"] = (
        pd.to_numeric(demand_coverage["share"], errors="coerce").fillna(0) * 100
    ).round(2)
    demand_coverage["course_share_pct"] = (
        pd.to_numeric(demand_coverage["n_courses"], errors="coerce").fillna(0)
        / total_courses * 100 if total_courses else 0
    )
    demand_coverage["course_share_pct"] = demand_coverage["course_share_pct"].round(2)

    min_support = int(config.get("min_support", 10))
    min_high_share = float(config.get("vn_high_share", 0.1))
    low_coverage = analysis[
        (analysis["vn_level"] == "High")
        & (pd.to_numeric(analysis["share"], errors="coerce").fillna(0) >= min_high_share)
        & (pd.to_numeric(analysis["frequency"], errors="coerce").fillna(0) >= min_support)
        & (pd.to_numeric(analysis["max_depth"], errors="coerce").fillna(0) < 3)
    ].sort_values(["share", "frequency", "skill"], ascending=[False, False, True])

    proposals = _build_programs(analysis, summary)
    actionable = analysis[analysis["case"].isin(ACTIONABLE_CASES)]
    confidence_counts = {
        str(level): int(count)
        for level, count in analysis["confidence"].value_counts(dropna=False).items()
        if pd.notna(level)
    }
    depth_distribution = (
        coverage.assign(
            depth=pd.to_numeric(coverage["max_depth"], errors="coerce").fillna(0).astype(int)
        )["depth"].value_counts().to_dict()
    )
    source_inputs = summary.get("inputs", {})
    sources = [
        {
            "name": "World Economic Forum (WEF)",
            "path": source_inputs.get("wef"),
            "records": int(summary.get("survey_scope", {}).get("wef_items", len(global_trends))),
            "skills": int(len(global_trends)),
            "period": "Thời kỳ báo cáo không được cung cấp trong tệp đầu vào.",
            "measure": "Điểm xu hướng và mức tăng trưởng theo kỹ năng.",
        },
        {
            "name": "VietJobs",
            "path": source_inputs.get("vietjobs"),
            "records": job_count,
            "skills": int(vietnam_demand["skill"].nunique()),
            "period": (
                f"{job_months[0]} – {job_months[-1]}" if job_months
                else "Không có khoảng thời gian trong dữ liệu."
            ),
            "measure": "Tần suất kỹ năng theo số tin tuyển dụng có nhắc đến kỹ năng.",
        },
        {
            "name": "Đề cương chương trình đào tạo",
            "path": source_inputs.get("curriculum"),
            "records": int(curriculum_scope.get("n_courses", 0)),
            "programs": int(curriculum_scope.get("n_programs", 0)),
            "institutions": curriculum_scope.get("institutions", []),
            "period": "Phạm vi theo tệp đề cương đầu vào; không suy rộng ra toàn Việt Nam.",
            "is_sample_data": bool(curriculum_scope.get("is_sample_data", False)),
        },
    ]

    return {
        "generated_at": summary.get("generated_at"),
        "overview": {
            "job_count": job_count,
            "identified_skill_count": int(analysis["skill"].nunique()),
            "global_skill_count": int(global_trends["skill"].nunique()),
            "vietnam_skill_count": int(vietnam_demand["skill"].nunique()),
            "surveyed_program_count": int(curriculum_scope.get("n_programs", 0)),
            "surveyed_course_count": total_courses,
            "gap_skill_count": int(actionable["skill"].nunique()),
            "notable_gap_count": int((analysis["case"] == "Khoảng trống đào tạo đáng chú ý").sum()),
            "depth_gap_count": int((analysis["case"] == "Thiếu hụt về chiều sâu đào tạo").sum()),
            "proposed_program_count": len(proposals),
            "coverage_depth_distribution": {
                str(depth): int(depth_distribution.get(depth, 0)) for depth in range(4)
            },
            "confidence_counts": confidence_counts,
        },
        "charts": {
            "global_top10": _json_records(global_top[
                ["skill", "skill_group", "global_score", "global_direction", "max_growth_rate_pct"]
            ], 10),
            "vietnam_top10": _json_records(vietnam_top[
                ["skill", "skill_group", "frequency", "share", "vn_level", "vn_trend"]
            ], 10),
            "coverage_top10": _json_records(coverage_top[
                ["skill", "n_courses", "n_programs", "max_depth", "coverage_status"]
            ], 10),
            "demand_vs_coverage": _json_records(demand_coverage[
                [
                    "skill", "frequency", "share", "job_share_pct", "n_courses",
                    "course_share_pct", "n_programs", "max_depth", "coverage_status", "case",
                ]
            ]),
            "high_demand_low_coverage": _json_records(low_coverage[
                [
                    "skill", "skill_group", "frequency", "share", "global_level",
                    "global_direction", "n_courses", "n_programs", "max_depth",
                    "coverage_status", "case", "confidence", "confidence_reasons",
                    "scope_note",
                ]
            ], 10),
            "coverage_level_counts": [
                {"depth": depth, "label": ["Chưa tìm thấy", "Cơ bản", "Vận dụng", "Chuyên sâu"][depth],
                 "count": int(depth_distribution.get(depth, 0))}
                for depth in range(4)
            ],
        },
        "programs": proposals,
        "methodology": {
            "weights": PRIORITY_WEIGHTS,
            "components": {
                "global_trend": "Trung bình global_score (WEF), thang 0–1.",
                "local_demand": "Trung bình share / share lớn nhất trong tập kỹ năng phân tích; cùng cách chuẩn hóa điểm cầu trong skill_gap.",
                "training_gap": "Trung bình 1 - max_depth / 3; max_depth là mức độ sâu 0–3 trong đề cương.",
                "future_potential": "global_direction: Increasing=1, Stable=0.5, Decreasing=0; Unknown được để thiếu.",
                "feasibility": "Chưa có trường dữ liệu về giảng viên, hạ tầng, ngân sách hoặc đối tác; không chấm điểm.",
            },
            "score_note": (
                "Điểm tạm thời được chuẩn hóa theo tổng trọng số của các thành phần có dữ liệu; "
                "không phải điểm ưu tiên chương trình đầy đủ khi thiếu tính khả thi. "
                "Mức Cao/Trung bình/Thấp là thứ hạng tương đối giữa các đề xuất hiện tại."
            ),
            "existing_skill_gap_score": (
                "priority_score của skill_gap dùng trọng số w_global, w_vn, w_trend, w_gap trong summary.config; "
                "đây không phải điểm chương trình theo công thức 5 tiêu chí."
            ),
            "content_origin": (
                "Phân nhóm và điểm thành phần được tính từ dữ liệu. Khung chương trình là bản nháp theo quy tắc, "
                "không được sinh bởi AI; cần chuyên gia thẩm định."
            ),
        },
        "data_scope": {
            "sources": sources,
            "job_months": job_months,
            "analysis_skill_count": int(analysis["skill"].nunique()),
            "global_wef_items": int(summary.get("survey_scope", {}).get("wef_items", 0)),
            "mapped_wef_items": int(summary.get("survey_scope", {}).get("wef_items_mapped_to_skills", 0)),
            "jobs_with_skills": int(summary.get("survey_scope", {}).get("jobs_with_at_least_one_skill", 0)),
            "curriculum_is_sample": bool(curriculum_scope.get("is_sample_data", False)),
            "curriculum_institutions": curriculum_scope.get("institutions", []),
            "confidence_counts": confidence_counts,
            "warnings": summary.get("warnings", []),
            "limitations": [
                "Không tìm thấy kỹ năng trong phạm vi dữ liệu khảo sát không đồng nghĩa kỹ năng hoặc chương trình không tồn tại tại Việt Nam.",
                "Mức tin cậy lấy từ kết quả phân loại Skill Gap; không thay thế thẩm định chuyên gia.",
                "Thời lượng, điều kiện đầu vào, chuẩn đầu ra và học phần trong đề án là gợi ý để thẩm định, không phải đề cương đã được phê duyệt.",
            ],
        },
    }
