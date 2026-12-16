"""
Data Warehouse ETL Pipeline (Staging -> Star Schema)
Dự án: Hệ thống quản lý đào tạo thông minh (HTKDTM - Nhóm 05)
Phụ trách: Nguyễn Quang Đức (Data Warehouse & BI)

Chức năng:
1. Khởi tạo lược đồ Star Schema (dw.*) từ dw_star_schema.sql
2. Nạp toàn bộ dữ liệu sạch từ data/processed/ vào các bảng staging (public.*)
   (khắc phục giới hạn 500 dòng của seed mẫu, nạp đầy đủ VietJobs, OULAD, Course Reviews, WEF)
3. Tổng hợp dữ liệu tương tác VLE (studentVle_cleaned.csv) theo activity_type vào dw.fact_vle_engagement
4. Thực thi dw_etl_from_staging.sql để đồng bộ Dimensions & Facts trong schema dw
5. Khởi tạo/cập nhật toàn bộ BI Views cho 3 Dashboards trên Apache Superset
"""

import argparse
import json
import os
import sys
from typing import Optional
import pandas as pd
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
PROCESSED_DIR = os.path.join(BASE_DIR, "data", "processed")
SQL_DIR = os.path.dirname(os.path.abspath(__file__))
ENV_FILE = os.path.join(BASE_DIR, "src", "backend", ".env")

load_dotenv(ENV_FILE)

DB_NAME = os.getenv("DB_NAME", "training_analytics")
DB_USER = os.getenv("DB_USER", "postgres")
DB_PASSWORD = os.getenv("DB_PASSWORD", "postgrespassword")
DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_PORT = os.getenv("DB_PORT", "5432")


def get_connection():
    """Tạo kết nối PostgreSQL sử dụng psycopg (v3) hoặc psycopg2."""
    try:
        import psycopg
        return psycopg.connect(
            host=DB_HOST,
            port=DB_PORT,
            dbname=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD,
        )
    except ImportError:
        import psycopg2
        return psycopg2.connect(
            host=DB_HOST,
            port=DB_PORT,
            dbname=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD,
        )


def execute_sql_file(conn, filename: str):
    """Đọc và thực thi một tệp SQL trong thư mục src/database."""
    filepath = os.path.join(SQL_DIR, filename)
    if not os.path.exists(filepath):
        print(f"[!] Không tìm thấy tệp SQL: {filepath}")
        return
    with open(filepath, "r", encoding="utf-8") as f:
        sql_content = f.read()
    with conn.cursor() as cur:
        cur.execute(sql_content)
    conn.commit()
    print(f"[OK] Đã thực thi {filename}")


def _execute_batch(cur, sql: str, rows: list, chunk_size: int = 1000):
    """Thực thi batch INSERT với kích thước lô để tăng tốc nạp và tránh quá tải bộ nhớ."""
    for start in range(0, len(rows), chunk_size):
        batch = rows[start : start + chunk_size]
        if batch:
            cur.executemany(sql, batch)


def load_full_staging_data(conn):
    """Nạp đầy đủ dữ liệu sạch từ CSV vào các bảng staging (public.*) theo lô (batch)."""
    cur = conn.cursor()

    # 1. OULAD Courses
    courses_csv = os.path.join(PROCESSED_DIR, "oulad", "courses_cleaned.csv")
    if os.path.exists(courses_csv):
        df = pd.read_csv(courses_csv)
        rows = [
            (r.code_module, r.code_presentation, int(r.module_presentation_length))
            for r in df.itertuples(index=False)
        ]
        _execute_batch(
            cur,
            """
            INSERT INTO public.dim_course (code_module, code_presentation, module_presentation_length)
            VALUES (%s, %s, %s)
            ON CONFLICT (code_module, code_presentation) DO NOTHING
            """,
            rows,
        )
        print(f"[+] Staging dim_course: {len(rows)} dòng")

    # 2. OULAD StudentInfo
    student_csv = os.path.join(PROCESSED_DIR, "oulad", "studentInfo_cleaned.csv")
    if os.path.exists(student_csv):
        df = pd.read_csv(student_csv)
        rows = [
            (
                int(r.id_student), r.code_module, r.code_presentation,
                r.gender, r.region, r.highest_education,
                None if pd.isna(r.imd_band) else str(r.imd_band),
                r.age_band, int(r.num_of_prev_attempts),
                int(r.studied_credits), r.disability, r.final_result,
            )
            for r in df.itertuples(index=False)
        ]
        _execute_batch(
            cur,
            """
            INSERT INTO public.dim_student (
                id_student, code_module, code_presentation, gender, region,
                highest_education, imd_band, age_band, num_of_prev_attempts,
                studied_credits, disability, final_result
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (code_module, code_presentation, id_student) DO NOTHING
            """,
            rows,
        )
        print(f"[+] Staging dim_student: {len(rows)} dòng")

    # 3. OULAD Assessments
    ass_csv = os.path.join(PROCESSED_DIR, "oulad", "assessments_cleaned.csv")
    if os.path.exists(ass_csv):
        df = pd.read_csv(ass_csv)
        rows = [
            (
                int(r.id_assessment), r.code_module, r.code_presentation,
                r.assessment_type,
                None if pd.isna(r.date) else int(r.date),
                float(r.weight),
            )
            for r in df.itertuples(index=False)
        ]
        _execute_batch(
            cur,
            """
            INSERT INTO public.dim_assessment (
                id_assessment, code_module, code_presentation, assessment_type, date, weight
            ) VALUES (%s, %s, %s, %s, %s, %s)
            ON CONFLICT (id_assessment) DO NOTHING
            """,
            rows,
        )
        print(f"[+] Staging dim_assessment: {len(rows)} dòng")

    # 4. OULAD StudentAssessment
    sa_csv = os.path.join(PROCESSED_DIR, "oulad", "studentAssessment_cleaned.csv")
    if os.path.exists(sa_csv):
        df = pd.read_csv(sa_csv)
        rows = [
            (
                int(r.id_assessment), int(r.id_student),
                int(r.date_submitted), int(r.is_banked),
                None if pd.isna(r.score) else float(r.score),
            )
            for r in df.itertuples(index=False)
        ]
        _execute_batch(
            cur,
            """
            INSERT INTO public.fact_student_assessment (
                id_assessment, id_student, date_submitted, is_banked, score
            ) VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (id_assessment, id_student) DO NOTHING
            """,
            rows,
        )
        print(f"[+] Staging fact_student_assessment: {len(rows)} dòng")

    # 5. OULAD Student Features Analytics
    feat_csv = os.path.join(PROCESSED_DIR, "oulad", "student_features_analytics.csv")
    if os.path.exists(feat_csv):
        df = pd.read_csv(feat_csv)
        rows = [
            (
                int(r.id_student), r.code_module, r.code_presentation,
                r.gender, r.region, r.highest_education, r.age_band,
                int(r.studied_credits), r.final_result,
                int(r.total_clicks), int(r.active_days),
                float(r.avg_score), int(r.assessments_completed), r.risk_level,
            )
            for r in df.itertuples(index=False)
        ]
        _execute_batch(
            cur,
            """
            INSERT INTO public.fact_student_learning_analytics (
                id_student, code_module, code_presentation, gender, region,
                highest_education, age_band, studied_credits, final_result,
                total_clicks, active_days, avg_score, assessments_completed, risk_level
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (code_module, code_presentation, id_student) DO NOTHING
            """,
            rows,
        )
        print(f"[+] Staging fact_student_learning_analytics: {len(rows)} dòng")

    # 6. Course Reviews
    rev_csv = os.path.join(PROCESSED_DIR, "course_reviews", "course_reviews_cleaned.csv")
    if os.path.exists(rev_csv):
        df = pd.read_csv(rev_csv)
        rows = [
            (
                r.review_id, r.course_id, r.course_title,
                r.provider, r.category, float(r.rating),
                r.sentiment, r.language, r.review_text,
                r.review_date, r.learner_level, int(r.helpful_count),
            )
            for r in df.itertuples(index=False)
        ]
        _execute_batch(
            cur,
            """
            INSERT INTO public.fact_course_reviews (
                review_id, course_id, course_title, provider, category,
                rating, sentiment, language, review_text, review_date,
                learner_level, helpful_count
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (review_id) DO NOTHING
            """,
            rows,
        )
        print(f"[+] Staging fact_course_reviews: {len(rows)} dòng")

    # 7. VietJobs
    vj_csv = os.path.join(PROCESSED_DIR, "vietjobs", "vietjobs_cleaned.csv")
    if os.path.exists(vj_csv):
        df = pd.read_csv(vj_csv)
        rows = [
            (
                r.job_id, r.job_title, r.company_name, r.location,
                r.industry, r.required_skills,
                None if pd.isna(r.salary_min_mil) else float(r.salary_min_mil),
                None if pd.isna(r.salary_max_mil) else float(r.salary_max_mil),
                bool(r.is_salary_negotiable), r.experience_level,
                r.education_level, r.posted_date, r.source, r.job_description,
            )
            for r in df.itertuples(index=False)
        ]
        _execute_batch(
            cur,
            """
            INSERT INTO public.fact_job_postings (
                job_id, job_title, company_name, location, industry,
                required_skills, salary_min_mil, salary_max_mil,
                is_salary_negotiable, experience_level, education_level,
                posted_date, source, job_description
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (job_id) DO NOTHING
            """,
            rows,
        )
        print(f"[+] Staging fact_job_postings: {len(rows)} dòng")

    # 8. WEF Trends
    wef_csv = os.path.join(PROCESSED_DIR, "wef", "wef_trends_cleaned.csv")
    if os.path.exists(wef_csv):
        df = pd.read_csv(wef_csv)
        rows = [
            (
                r.trend_id, r.report_source, r.category, r.item_name,
                float(r.growth_rate_pct), r.global_demand_level,
                r.primary_sector, int(r.reskilling_months),
                r.vietnam_relevance, r.trend_description,
            )
            for r in df.itertuples(index=False)
        ]
        _execute_batch(
            cur,
            """
            INSERT INTO public.wef_global_trends (
                trend_id, report_source, category, item_name,
                growth_rate_pct, global_demand_level, primary_sector,
                reskilling_months, vietnam_relevance, trend_description
            ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (trend_id) DO NOTHING
            """,
            rows,
        )
        print(f"[+] Staging wef_global_trends: {len(rows)} dòng")

    conn.commit()
    cur.close()


def load_vle_engagement_to_dw(conn):
    """Tổng hợp dữ liệu VLE (studentVle_cleaned.csv) theo activity_type vào dw.fact_vle_engagement."""
    vle_csv = os.path.join(PROCESSED_DIR, "oulad", "studentVle_cleaned.csv")
    if not os.path.exists(vle_csv):
        return

    df_vle = pd.read_csv(vle_csv)
    agg = (
        df_vle.groupby(["id_student", "code_module", "code_presentation", "activity_type"], as_index=False)
        .agg(total_clicks=("sum_click", "sum"), active_days_count=("date", "nunique"))
    )

    cur = conn.cursor()
    cur.execute("SELECT id_student, student_sk FROM dw.dim_student")
    student_map = dict(cur.fetchall())

    cur.execute("SELECT course_code, course_sk FROM dw.dim_course WHERE source_system = 'OULAD'")
    course_map = dict(cur.fetchall())

    rows = []
    for r in agg.itertuples(index=False):
        s_sk = student_map.get(int(r.id_student))
        c_sk = course_map.get(f"{r.code_module}-{r.code_presentation}")
        if s_sk and c_sk:
            rows.append((s_sk, c_sk, r.activity_type, int(r.total_clicks), int(r.active_days_count)))

    _execute_batch(
        cur,
        """
        INSERT INTO dw.fact_vle_engagement (
            student_sk, course_sk, activity_type, total_clicks, active_days_count
        ) VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT (student_sk, course_sk, activity_type) DO UPDATE SET
            total_clicks = EXCLUDED.total_clicks,
            active_days_count = EXCLUDED.active_days_count
        """,
        rows,
    )

    conn.commit()
    cur.close()
    print(f"[+] DW fact_vle_engagement: {len(rows)} dòng tổng hợp từ {len(df_vle)} log VLE")


def load_risk_predictions_to_dw(conn):
    """Nạp kết quả dự báo nguy cơ của mô hình ML (Nguyễn Anh Quân) vào dw.fact_risk_prediction.

    Nguồn: data/processed/ml/student_risk_predictions.csv (sinh bởi src/ml/predict_risk.py).
    """
    pred_csv = os.path.join(PROCESSED_DIR, "ml", "student_risk_predictions.csv")
    if not os.path.exists(pred_csv):
        print("[i] Chưa có student_risk_predictions.csv -> bỏ qua nạp dự báo ML "
              "(chạy src/ml/train_risk_model.py và src/ml/predict_risk.py trước).")
        return

    df = pd.read_csv(pred_csv)
    cur = conn.cursor()
    cur.execute("SELECT id_student, student_sk FROM dw.dim_student")
    student_map = dict(cur.fetchall())
    cur.execute("SELECT course_code, course_sk FROM dw.dim_course WHERE source_system = 'OULAD'")
    course_map = dict(cur.fetchall())

    rows = []
    for r in df.itertuples(index=False):
        s_sk = student_map.get(int(r.id_student))
        c_sk = course_map.get(f"{r.code_module}-{r.code_presentation}")
        if not (s_sk and c_sk):
            continue
        prob = None if pd.isna(r.risk_probability) else float(r.risk_probability)
        rows.append((
            s_sk, c_sk, r.model_name, str(r.model_version), int(r.cutoff_day),
            prob, int(r.predicted_label), r.predicted_risk_level,
        ))

    _execute_batch(
        cur,
        """
        INSERT INTO dw.fact_risk_prediction (
            student_sk, course_sk, model_name, model_version, cutoff_day,
            risk_probability, predicted_label, predicted_risk_level
        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
        ON CONFLICT (student_sk, course_sk, model_version) DO UPDATE SET
            risk_probability = EXCLUDED.risk_probability,
            predicted_label = EXCLUDED.predicted_label,
            predicted_risk_level = EXCLUDED.predicted_risk_level,
            predicted_at = CURRENT_TIMESTAMP
        """,
        rows,
    )

    conn.commit()
    cur.close()
    print(f"[+] DW fact_risk_prediction: {len(rows)}/{len(df)} dự báo ML")


SKILL_GAP_COLUMNS = [
    # (cột trong CSV, cột trong dw.fact_skill_gap)
    ("skill", "skill_name"), ("skill_group", "skill_group"),
    ("global_score", "global_score"), ("global_level", "global_level"),
    ("global_direction", "global_direction"), ("max_growth_rate_pct", "max_growth_rate_pct"),
    ("related_items", "related_items"),
    ("frequency", "vn_frequency"), ("share", "vn_share"), ("vn_level", "vn_level"),
    ("vn_trend", "vn_trend"), ("trend_rel_change", "trend_rel_change"),
    ("n_courses", "n_courses"), ("n_programs", "n_programs"), ("max_depth", "max_depth"),
    ("coverage_status", "coverage_status"),
    ("case", "gap_case"), ("recommendation", "recommendation"), ("priority_score", "priority_score"),
    ("confidence", "confidence"), ("confidence_reasons", "confidence_reasons"), ("scope_note", "scope_note"),
]


def skill_gap_rows(df: pd.DataFrame) -> list:
    """Chuyển DataFrame skill_gap_analysis thành danh sách tuple để INSERT (NaN/inf -> NULL)."""
    import math

    missing = [c for c, _ in SKILL_GAP_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError(f"skill_gap_analysis.csv thiếu cột: {missing}")
    rows = []
    for rec in df[[c for c, _ in SKILL_GAP_COLUMNS]].itertuples(index=False):
        vals = []
        for v in rec:
            if v is None or (isinstance(v, float) and (math.isnan(v) or math.isinf(v))):
                vals.append(None)
            elif hasattr(v, "item"):          # numpy scalar -> kiểu Python
                vals.append(v.item())
            else:
                vals.append(v)
        rows.append(tuple(vals))
    return rows


def load_skill_gap_to_dw(conn):
    """Nạp kết quả phân tích khoảng trống đào tạo vào dw.fact_skill_gap."""
    csv_path = os.path.join(PROCESSED_DIR, "skill_gap", "skill_gap_analysis.csv")
    if not os.path.exists(csv_path):
        print("[i] Chưa có skill_gap_analysis.csv -> bỏ qua (chạy src/skill_gap/run_skill_gap.py trước).")
        return
    rows = skill_gap_rows(pd.read_csv(csv_path, encoding="utf-8-sig"))
    cols = ", ".join(c for _, c in SKILL_GAP_COLUMNS)
    placeholders = ", ".join(["%s"] * len(SKILL_GAP_COLUMNS))
    updates = ", ".join(f"{c} = EXCLUDED.{c}" for _, c in SKILL_GAP_COLUMNS if c != "skill_name")
    cur = conn.cursor()
    cur.executemany(
        f"INSERT INTO dw.fact_skill_gap ({cols}) VALUES ({placeholders}) "
        f"ON CONFLICT (skill_name) DO UPDATE SET {updates}, loaded_at = CURRENT_TIMESTAMP",
        rows,
    )
    conn.commit()
    cur.close()
    print(f"[+] DW fact_skill_gap: {len(rows)} kỹ năng")


ETL_LOG_DDL = """
CREATE SCHEMA IF NOT EXISTS dw;
CREATE TABLE IF NOT EXISTS dw.etl_run_log (
    run_id BIGSERIAL PRIMARY KEY,
    run_mode VARCHAR(20) NOT NULL,
    started_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    finished_at TIMESTAMP,
    status VARCHAR(20) NOT NULL,
    total_dw_rows BIGINT DEFAULT 0,
    table_counts JSONB,
    notes TEXT
);
"""


def _table_exists(conn, schema: str, table: str) -> bool:
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT EXISTS (
                SELECT 1
                FROM information_schema.tables
                WHERE table_schema = %s AND table_name = %s
            )
            """,
            (schema, table),
        )
        return bool(cur.fetchone()[0])


def ensure_etl_log_table(conn):
    """Đảm bảo bảng kiểm toán dw.etl_run_log tồn tại mà không xóa lịch sử cũ."""
    with conn.cursor() as cur:
        cur.execute(ETL_LOG_DDL)
    conn.commit()


def record_etl_run_start(conn, run_mode: str, notes: str = "") -> int:
    """Ghi nhận bắt đầu một phiên chạy ETL vào dw.etl_run_log."""
    ensure_etl_log_table(conn)
    with conn.cursor() as cur:
        cur.execute(
            """
            INSERT INTO dw.etl_run_log (run_mode, status, notes)
            VALUES (%s, 'running', %s)
            RETURNING run_id
            """,
            (run_mode, notes or None),
        )
        run_id = int(cur.fetchone()[0])
    conn.commit()
    return run_id


def record_etl_run_finish(conn, run_id: int, status: str, summary: Optional[dict] = None, notes: str = ""):
    """Cập nhật kết quả hoàn tất / lỗi của phiên chạy ETL vào dw.etl_run_log."""
    table_counts = (summary or {}).get("tables", {})
    total_rows = sum(v for k, v in table_counts.items() if k != "etl_run_log")
    with conn.cursor() as cur:
        cur.execute(
            """
            UPDATE dw.etl_run_log
            SET finished_at = CURRENT_TIMESTAMP,
                status = %s,
                total_dw_rows = %s,
                table_counts = %s::jsonb,
                notes = COALESCE(NULLIF(%s, ''), notes)
            WHERE run_id = %s
            """,
            (status, total_rows, json.dumps(table_counts), notes, run_id),
        )
    conn.commit()


def verify_warehouse_integrity(conn) -> dict:
    """Đối soát số dòng của các bảng dw.* và xác nhận toàn bộ BI Views truy vấn không lỗi."""
    summary = {"tables": {}, "views": {}}
    with conn.cursor() as cur:
        cur.execute(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'dw' AND table_type = 'BASE TABLE'
            ORDER BY table_name
            """
        )
        tables = [row[0] for row in cur.fetchall()]
        print("\n--- ĐỐI SOÁT SỐ BẢN GHI DATA WAREHOUSE (schema dw) ---")
        for tbl in tables:
            cur.execute(f'SELECT COUNT(*) FROM dw."{tbl}"')
            cnt = cur.fetchone()[0]
            summary["tables"][tbl] = cnt
            print(f"  [TABLE] dw.{tbl:<32} : {cnt:>8} dòng")

        cur.execute(
            """
            SELECT table_name
            FROM information_schema.views
            WHERE table_schema = 'dw'
            ORDER BY table_name
            """
        )
        views = [row[0] for row in cur.fetchall()]
        print("\n--- KIỂM TRA TRUY VẤN BI VIEWS (schema dw) ---")
        for view in views:
            cur.execute(f'SELECT COUNT(*) FROM dw."{view}"')
            cnt = cur.fetchone()[0]
            summary["views"][view] = cnt
            print(f"  [VIEW ] dw.{view:<32} : {cnt:>8} dòng")
    return summary


def run_warehouse_etl(incremental: bool = False):
    requested_mode = "incremental" if incremental else "full"
    print(f"=== BẮT ĐẦU QUY TRÌNH ETL DATA WAREHOUSE (NGUYỄN QUANG ĐỨC) [mode={requested_mode}] ===")
    try:
        conn = get_connection()
    except Exception as exc:
        print(f"[!] Không thể kết nối PostgreSQL ({DB_HOST}:{DB_PORT}/{DB_NAME}): {exc}")
        print("[i] Gợi ý: Kiểm tra DB_PORT trong src/backend/.env (55432 cho stack BI Docker trong src/bi/, hoặc 5432 cho PostgreSQL cục bộ).")
        sys.exit(1)

    run_id = None
    try:
        effective_incremental = incremental
        if incremental and not (
            _table_exists(conn, "public", "dim_course")
            and _table_exists(conn, "dw", "fact_ket_qua_hoc_tap")
        ):
            print("[i] Chưa có lược đồ staging/dw -> tự động khởi tạo đầy đủ lần đầu.")
            effective_incremental = False

        run_mode = "incremental" if effective_incremental else "full"
        run_id = record_etl_run_start(conn, run_mode)

        if not effective_incremental:
            execute_sql_file(conn, "schema_postgresql.sql")
            execute_sql_file(conn, "dw_star_schema.sql")

        load_full_staging_data(conn)
        execute_sql_file(conn, "dw_etl_from_staging.sql")
        load_vle_engagement_to_dw(conn)
        execute_sql_file(conn, "dw_views_academic.sql")
        execute_sql_file(conn, "dw_views_quality.sql")
        execute_sql_file(conn, "dw_views_careers.sql")
        execute_sql_file(conn, "dw_ml_risk_predictions.sql")
        load_risk_predictions_to_dw(conn)

        if not effective_incremental or not _table_exists(conn, "dw", "fact_skill_gap"):
            execute_sql_file(conn, "dw_skill_gap.sql")
        load_skill_gap_to_dw(conn)

        summary = verify_warehouse_integrity(conn)
        record_etl_run_finish(conn, run_id, "success", summary=summary)
        print(f"[OK] Đã ghi nhật ký kiểm toán ETL (dw.etl_run_log.run_id={run_id}, mode={run_mode})")
        print("=== HOÀN TẤT ETL DATA WAREHOUSE & BI VIEWS ===")
    except Exception as exc:
        conn.rollback()
        if run_id is not None:
            try:
                record_etl_run_finish(conn, run_id, "failed", notes=str(exc))
            except Exception:
                pass
        raise
    finally:
        conn.close()


def _parse_args(argv=None):
    parser = argparse.ArgumentParser(
        description="ETL nạp dữ liệu sạch vào PostgreSQL Data Warehouse (schema dw)."
    )
    parser.add_argument(
        "--incremental",
        action="store_true",
        help="Nạp tăng trưởng (UPSERT), giữ lại dữ liệu hiện có và lịch sử model_version ML thay vì DROP/tạo lại bảng.",
    )
    return parser.parse_args(argv)


if __name__ == "__main__":
    args = _parse_args()
    run_warehouse_etl(incremental=args.incremental)
