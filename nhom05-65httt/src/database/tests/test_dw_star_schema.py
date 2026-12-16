"""
Kiểm thử tích hợp toàn diện cho Data Warehouse Star Schema, SQL ETL và toàn bộ BI Views
(phụ trách: Nguyễn Quang Đức - Data Warehouse & BI).

Kiểm tra trên PostgreSQL thật (dùng database tạm, tự xóa sau khi chạy):
- Chạy đầy đủ pipeline SQL: schema_postgresql.sql -> dw_star_schema.sql -> dw_etl_from_staging.sql
  -> dw_views_academic.sql -> dw_views_quality.sql -> dw_views_careers.sql
  -> dw_ml_risk_predictions.sql -> dw_skill_gap.sql.
- Kiểm tra view mới dw.v_bi_vle_engagement tổng hợp tương tác từ dw.fact_vle_engagement.
- Kiểm tra dw.v_bi_vn_vs_global_trends khớp chính xác ranh giới từ (không khớp nhầm 'Go' với 'Google'
  hay 'Git' với 'digital').
- Xác nhận toàn bộ 17 Superset datasets (cột + biểu thức metric có trọng số) chạy không lỗi trên view thật.
- Kiểm tra hàm verify_warehouse_integrity() trong etl_warehouse.py.

Chạy (khi container PostgreSQL đang bật):
    $env:TEST_PG_ADMIN_DSN = "postgresql://postgres:postgrespassword@127.0.0.1:55432/postgres"
    python -m pytest src/database/tests -v
"""

import importlib.util
import os
import uuid

import pytest
import yaml

psycopg = pytest.importorskip("psycopg")

ADMIN_DSN = os.getenv("TEST_PG_ADMIN_DSN")
pytestmark = pytest.mark.skipif(not ADMIN_DSN, reason="Chưa đặt TEST_PG_ADMIN_DSN")

SQL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATASET_DIR = os.path.join(
    os.path.dirname(SQL_DIR), "bi", "superset_dashboards", "datasets", "Training_Analytics_DW"
)
ALL_DATASET_FILES = sorted(
    f for f in os.listdir(DATASET_DIR) if f.endswith(".yaml")
)


def _sql(name: str) -> str:
    with open(os.path.join(SQL_DIR, name), encoding="utf-8") as fh:
        return fh.read()


@pytest.fixture(scope="module")
def dw_conn():
    db_name = f"htkdtm_dw_test_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(ADMIN_DSN, autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{db_name}"')
    test_dsn = psycopg.conninfo.make_conninfo(ADMIN_DSN, dbname=db_name)
    conn = psycopg.connect(test_dsn, autocommit=True)
    try:
        conn.execute(_sql("schema_postgresql.sql"))
        conn.execute(_sql("dw_star_schema.sql"))
        _seed_staging(conn)
        conn.execute(_sql("dw_etl_from_staging.sql"))
        _seed_vle_and_extensions(conn)
        conn.execute(_sql("dw_views_academic.sql"))
        conn.execute(_sql("dw_views_quality.sql"))
        conn.execute(_sql("dw_views_careers.sql"))
        conn.execute(_sql("dw_ml_risk_predictions.sql"))
        conn.execute(_sql("dw_skill_gap.sql"))
        _seed_skill_gap(conn)
        yield conn
    finally:
        conn.close()
        with psycopg.connect(ADMIN_DSN, autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{db_name}" WITH (FORCE)')


def _seed_staging(c):
    c.execute(
        "INSERT INTO public.dim_course (code_module, code_presentation, module_presentation_length) "
        "VALUES ('AAA', '2026B', 240)"
    )
    c.execute(
        "INSERT INTO public.dim_student (id_student, code_module, code_presentation, gender, region, "
        "highest_education, imd_band, age_band, num_of_prev_attempts, studied_credits, disability, final_result) "
        "VALUES (101, 'AAA', '2026B', 'M', 'North', 'HE', '50-60%', '0-35', 0, 60, 'N', 'Pass'), "
        "       (102, 'AAA', '2026B', 'F', 'South', 'A Level', '30-40%', '35-55', 1, 60, 'N', 'Withdrawn')"
    )
    c.execute(
        "INSERT INTO public.dim_assessment (id_assessment, code_module, code_presentation, assessment_type, date, weight) "
        "VALUES (1, 'AAA', '2026B', 'TMA', 30, 50.0), (2, 'AAA', '2026B', 'Exam', 240, 50.0)"
    )
    c.execute(
        "INSERT INTO public.fact_student_assessment (id_assessment, id_student, date_submitted, is_banked, score) "
        "VALUES (1, 101, 28, 0, 82.0), (2, 101, 238, 0, 75.0), (1, 102, 35, 0, 25.0)"
    )
    c.execute(
        "INSERT INTO public.fact_student_learning_analytics (id_student, code_module, code_presentation, "
        "gender, region, highest_education, age_band, studied_credits, final_result, total_clicks, "
        "active_days, avg_score, assessments_completed, risk_level) "
        "VALUES (101, 'AAA', '2026B', 'M', 'North', 'HE', '0-35', 60, 'Pass', 320, 45, 78.5, 4, 'Low'), "
        "       (102, 'AAA', '2026B', 'F', 'South', 'A Level', '35-55', 60, 'Withdrawn', 15, 3, 25.0, 1, 'High')"
    )
    c.execute(
        "INSERT INTO public.fact_course_reviews (review_id, course_id, course_title, provider, category, "
        "rating, sentiment, language, review_text, review_date, learner_level, helpful_count) "
        "VALUES ('R1', 'CRS_1', 'Data Engineering', 'Coursera', 'Data & AI', 4.8, 'Positive', 'vi', "
        "        'Khóa học rất tốt', '2026-03-01', 'Intermediate', 12), "
        "       ('R2', 'CRS_2', 'SQL Cơ bản', 'Coursera', 'Data & AI', 2.4, 'Negative', 'vi', "
        "        'Tốc độ giảng nhanh và thiếu bài tập thực hành', '2026-03-05', 'Beginner', 5)"
    )
    c.execute(
        "INSERT INTO public.fact_job_postings (job_id, job_title, company_name, location, industry, "
        "required_skills, salary_min_mil, salary_max_mil, is_salary_negotiable, experience_level, "
        "education_level, posted_date, source, job_description) "
        "VALUES ('J1', 'Data Engineer', 'FPT', 'Hà Nội', 'Công nghệ thông tin / Phần mềm', "
        "        'Python, Go, Git, C++', 20.0, 30.0, FALSE, '2 - 5 năm', 'Đại học', '2026-03-10', 'VietJobs', 'JD 1'), "
        "       ('J2', 'BI Analyst', 'VNG', 'TP. Hồ Chí Minh', 'Dịch vụ Dữ liệu & AI', "
        "        'SQL, Power BI', 18.0, 26.0, FALSE, '1 - 2 năm', 'Đại học', '2026-03-12', 'ITviec', 'JD 2')"
    )
    c.execute(
        "INSERT INTO public.wef_global_trends (trend_id, report_source, category, item_name, "
        "growth_rate_pct, global_demand_level, primary_sector, reskilling_months, vietnam_relevance, trend_description) "
        "VALUES ('W1', 'WEF 2025', 'Core Skills', 'Python & Data Engineering', 35.0, 'Very High', "
        "        'Technology', 6, 'High', 'Python and SQL for analytics'), "
        "       ('W2', 'WEF 2025', 'Emerging Jobs', 'Digital Transformation Specialist', 28.0, 'High', "
        "        'Cross-Industry', 6, 'High', 'Google Cloud and digital strategy without golang')"
    )


def _seed_vle_and_extensions(c):
    c.execute(
        """
        INSERT INTO dw.fact_vle_engagement (student_sk, course_sk, activity_type, total_clicks, active_days_count)
        SELECT ds.student_sk, dc.course_sk, 'oucontent', 180, 20
        FROM dw.dim_student ds, dw.dim_course dc
        WHERE ds.id_student = 101 AND dc.course_code = 'AAA-2026B'
        """
    )
    c.execute(
        """
        INSERT INTO dw.fact_risk_prediction (student_sk, course_sk, model_name, model_version, cutoff_day,
            risk_probability, predicted_label, predicted_risk_level)
        SELECT ds.student_sk, dc.course_sk, 'HistGradientBoosting', '202612010000', 90, 0.85, 1, 'High'
        FROM dw.dim_student ds, dw.dim_course dc
        WHERE ds.id_student = 102 AND dc.course_code = 'AAA-2026B'
        """
    )


def _seed_skill_gap(c):
    c.execute(
        """
        INSERT INTO dw.fact_skill_gap (
            skill_name, skill_group, global_score, global_level, global_direction,
            vn_frequency, vn_share, vn_level, vn_trend, n_courses, n_programs, max_depth,
            coverage_status, gap_case, recommendation, priority_score, confidence
        ) VALUES (
            'Apache Spark', 'AI & Data Engineering', 0.85, 'High', 'Growing',
            45, 0.25, 'High', 'Stable', 0, 0, 0,
            'Chưa có trong CTĐT', 'Khoảng trống đào tạo đáng chú ý',
            'Bổ sung học phần Big Data với Apache Spark', 0.9125, 'High'
        )
        """
    )


def test_vle_engagement_view_aggregates_properly(dw_conn):
    row = dw_conn.execute(
        "SELECT activity_type, final_result, active_students, total_clicks "
        "FROM dw.v_bi_vle_engagement"
    ).fetchone()
    assert row == ("oucontent", "Pass", 1, 180)


def test_vn_vs_global_trends_uses_word_boundaries_no_false_positives(dw_conn):
    rows = dict(
        dw_conn.execute(
            "SELECT trend_id, vn_related_job_mentions FROM dw.v_bi_vn_vs_global_trends"
        ).fetchall()
    )
    # W1 khớp chính xác Python (J1) + SQL (J2) -> 2 mentions
    assert rows["W1"] == 2
    # W2 chỉ có từ 'Google' và 'digital', KHÔNG được khớp nhầm kỹ năng 'Go' hay 'Git' -> 0 mentions
    assert rows["W2"] == 0


@pytest.mark.parametrize("dataset_file", ALL_DATASET_FILES)
def test_all_superset_datasets_columns_and_metrics_run_on_real_dw(dw_conn, dataset_file):
    with open(os.path.join(DATASET_DIR, dataset_file), encoding="utf-8") as fh:
        ds = yaml.safe_load(fh)
    view = f'{ds["schema"]}.{ds["table_name"]}'
    real_cols = {
        r[0]
        for r in dw_conn.execute(
            "SELECT column_name FROM information_schema.columns "
            "WHERE table_schema = %s AND table_name = %s",
            (ds["schema"], ds["table_name"]),
        ).fetchall()
    }
    declared = {c["column_name"] for c in ds["columns"]}
    assert declared <= real_cols, f"{dataset_file}: cột thiếu trong {view}: {declared - real_cols}"
    for m in ds.get("metrics") or []:
        dw_conn.execute(f"SELECT {m['expression']} FROM {view}").fetchone()


def test_verify_warehouse_integrity_reports_all_tables_and_views(dw_conn):
    spec = importlib.util.spec_from_file_location(
        "etl_warehouse", os.path.join(SQL_DIR, "etl_warehouse.py")
    )
    etl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(etl)

    summary = etl.verify_warehouse_integrity(dw_conn)
    assert len(summary["tables"]) >= 19  # 9 dimensions + 9 facts + etl_run_log
    assert len(summary["views"]) >= 17
    assert summary["tables"]["fact_ket_qua_hoc_tap"] == 2
    assert summary["tables"]["fact_vle_engagement"] == 1
    assert summary["tables"]["fact_skill_gap"] == 1


def test_etl_run_log_records_start_and_finish_and_cli_incremental(dw_conn):
    spec = importlib.util.spec_from_file_location(
        "etl_warehouse", os.path.join(SQL_DIR, "etl_warehouse.py")
    )
    etl = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(etl)

    assert etl._parse_args([]).incremental is False
    assert etl._parse_args(["--incremental"]).incremental is True

    run_id = etl.record_etl_run_start(dw_conn, "incremental", notes="test audit")
    summary = etl.verify_warehouse_integrity(dw_conn)
    etl.record_etl_run_finish(dw_conn, run_id, "success", summary=summary)

    row = dw_conn.execute(
        "SELECT run_mode, status, total_dw_rows, finished_at IS NOT NULL "
        "FROM dw.etl_run_log WHERE run_id = %s",
        (run_id,),
    ).fetchone()
    assert row[0] == "incremental"
    assert row[1] == "success"
    assert row[2] > 0
    assert row[3] is True
