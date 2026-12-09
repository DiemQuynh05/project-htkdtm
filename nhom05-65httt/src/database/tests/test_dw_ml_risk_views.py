"""
Kiểm thử tích hợp trên PostgreSQL thật cho phần đưa dự báo ML vào Data Warehouse:
- dw.v_bi_high_risk_students / dw.v_bi_academic_kpi lấy mức nguy cơ từ mô hình ML
  (dw.fact_risk_prediction), KHÔNG lấy từ fact_ket_qua_hoc_tap.risk_level (gán từ final_result).
- Chỉ dùng phiên bản mô hình mới nhất.
- Chạy lại dw_ml_risk_predictions.sql không xóa dữ liệu dự báo và không xóa view phụ thuộc.
- Các cột khai báo trong dataset Superset có tồn tại trong view thật.

Mỗi lần chạy tạo một database tạm (htkdtm_test_<ngẫu nhiên>) rồi xóa đi, nên không đụng
vào database training_analytics đang dùng.

Cần biến môi trường TEST_PG_ADMIN_DSN trỏ tới một PostgreSQL có quyền CREATE DATABASE, ví dụ:
    $env:TEST_PG_ADMIN_DSN = "postgresql://postgres:postgrespassword@127.0.0.1:55432/postgres"
    python -m pytest src/database/tests -v
Không có biến này thì toàn bộ tệp được bỏ qua (skip).
"""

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

OLD_VERSION = "202601010000"
NEW_VERSION = "202611270032"

# (id_student, final_result, risk_level gán từ final_result trong fact, dự báo ML phiên bản mới)
#   dự báo ML = (risk_probability, predicted_label, predicted_risk_level) hoặc None nếu không có
ENROLLMENTS = [
    # Thực tế Pass (risk_level fact = Low) nhưng ML cảnh báo High -> danh sách phải theo ML
    (1, "Pass", "Low", (0.91, 1, "High")),
    # Thực tế Withdrawn (risk_level fact = High) nhưng ML dự báo Low
    (2, "Withdrawn", "High", (0.05, 0, "Low")),
    (3, "Fail", "Medium", (0.45, 1, "Medium")),
    (4, "Distinction", "Low", (None, -1, "Insufficient Data")),
    # Không có bản ghi dự báo nào
    (5, "Withdrawn", "High", None),
]


def _sql(name):
    with open(os.path.join(SQL_DIR, name), encoding="utf-8") as fh:
        return fh.read()


@pytest.fixture(scope="module")
def conn():
    db_name = f"htkdtm_test_{uuid.uuid4().hex[:8]}"
    with psycopg.connect(ADMIN_DSN, autocommit=True) as admin:
        admin.execute(f'CREATE DATABASE "{db_name}"')
    test_dsn = psycopg.conninfo.make_conninfo(ADMIN_DSN, dbname=db_name)
    connection = psycopg.connect(test_dsn, autocommit=True)
    try:
        connection.execute(_sql("dw_star_schema.sql"))
        _insert_fixtures(connection)
        connection.execute(_sql("dw_views_academic.sql"))
        connection.execute(_sql("dw_ml_risk_predictions.sql"))
        yield connection
    finally:
        connection.close()
        with psycopg.connect(ADMIN_DSN, autocommit=True) as admin:
            admin.execute(f'DROP DATABASE IF EXISTS "{db_name}" WITH (FORCE)')


def _insert_fixtures(c):
    c.execute(
        "INSERT INTO dw.dim_semester (code_presentation, academic_year, semester_term, semester_label) "
        "VALUES ('2026B', 2026, 'Spring (B)', 'HK 2026 - B')"
    )
    c.execute(
        "INSERT INTO dw.dim_course (course_code, source_system, code_module, code_presentation, course_title) "
        "VALUES ('AAA-2026B', 'OULAD', 'AAA', '2026B', 'Module AAA')"
    )
    for sid, result, fact_risk, pred in ENROLLMENTS:
        c.execute(
            "INSERT INTO dw.dim_student (id_student, gender, region, highest_education, age_band) "
            "VALUES (%s, 'M', 'R', 'HE', '0-35')",
            (sid,),
        )
        completed = 1 if result in ("Pass", "Distinction") else 0
        c.execute(
            """
            INSERT INTO dw.fact_ket_qua_hoc_tap (student_sk, course_sk, semester_sk, total_clicks, active_days,
                avg_score, assessments_completed, final_result, is_completed, is_dropout, risk_level)
            SELECT s.student_sk, 1, 1, 10 * %s, %s, 50, 2, %s, %s, %s, %s
            FROM dw.dim_student s WHERE s.id_student = %s
            """,
            (sid, sid, result, completed, 1 - completed, fact_risk, sid),
        )
        # Phiên bản mô hình cũ luôn ghi High: nếu view lẫn phiên bản cũ thì test sẽ phát hiện
        c.execute(
            """
            INSERT INTO dw.fact_risk_prediction (student_sk, course_sk, model_name, model_version, cutoff_day,
                risk_probability, predicted_label, predicted_risk_level)
            SELECT student_sk, 1, 'OldModel', %s, 60, 0.99, 1, 'High' FROM dw.dim_student WHERE id_student = %s
            """,
            (OLD_VERSION, sid),
        )
        if pred is not None:
            prob, label, level = pred
            c.execute(
                """
                INSERT INTO dw.fact_risk_prediction (student_sk, course_sk, model_name, model_version,
                    cutoff_day, risk_probability, predicted_label, predicted_risk_level)
                SELECT student_sk, 1, 'HistGradientBoosting', %s, 90, %s, %s, %s
                FROM dw.dim_student WHERE id_student = %s
                """,
                (NEW_VERSION, prob, label, level, sid),
            )


def _high_risk_rows(c):
    cur = c.execute(
        "SELECT id_student, risk_level, risk_probability, model_version, cutoff_day, risk_source "
        "FROM dw.v_bi_high_risk_students"
    )
    return cur.fetchall()


# ------------------------------------------------------------------ Mục 2


def test_risk_level_comes_from_latest_ml_prediction(conn):
    rows = {r[0]: r for r in _high_risk_rows(conn)}
    assert len(rows) == len(ENROLLMENTS)  # mỗi lượt học xuất hiện đúng 1 lần
    assert rows[1][1] == "High"  # fact ghi Low, ML ghi High
    assert rows[2][1] == "Low"  # fact ghi High, ML ghi Low
    assert rows[3][1] == "Medium"
    assert rows[4][1] == "Insufficient Data"
    for sid in (1, 2, 3, 4):
        assert rows[sid][3] == NEW_VERSION
        assert rows[sid][4] == 90
        assert rows[sid][5] == "Mô hình ML"


def test_enrollment_without_prediction_is_not_predicted(conn):
    rows = {r[0]: r for r in _high_risk_rows(conn)}
    # Không có dự báo ở phiên bản mới -> không lấy phiên bản cũ, không suy ra từ final_result
    assert rows[5][1] == "Not Predicted"
    assert rows[5][2] is None
    assert rows[5][3] is None
    assert rows[5][5] == "Chưa có dự báo ML"


def test_list_is_ordered_high_first_then_by_probability(conn):
    levels = [r[1] for r in _high_risk_rows(conn)]
    assert levels == ["High", "Medium", "Low", "Insufficient Data", "Not Predicted"]


def test_kpi_counts_follow_ml(conn):
    high, medium, low = conn.execute(
        "SELECT high_risk_students, medium_risk_students, low_risk_students FROM dw.v_bi_academic_kpi"
    ).fetchone()
    # Theo fact.risk_level sẽ là High=2, Medium=1, Low=2; theo ML phiên bản mới là 1/1/1
    assert (high, medium, low) == (1, 1, 1)


def test_backend_homepage_query_counts_ml_high_risk(conn):
    # Cùng câu truy vấn mà dashboard.views.dashboard dùng cho thẻ "Học viên nguy cơ cao"
    count = conn.execute(
        "SELECT COUNT(DISTINCT id_student) FROM dw.v_bi_high_risk_students WHERE risk_level = 'High'"
    ).fetchone()[0]
    assert count == 1


def test_rerunning_ml_sql_keeps_predictions_and_dependent_views(conn):
    before = conn.execute("SELECT COUNT(*) FROM dw.fact_risk_prediction").fetchone()[0]
    conn.execute(_sql("dw_ml_risk_predictions.sql"))
    after = conn.execute("SELECT COUNT(*) FROM dw.fact_risk_prediction").fetchone()[0]
    assert before == after > 0
    views = {
        r[0]
        for r in conn.execute(
            "SELECT table_name FROM information_schema.views WHERE table_schema = 'dw'"
        ).fetchall()
    }
    assert {"v_bi_high_risk_students", "v_bi_academic_kpi", "v_bi_ml_risk_predictions",
            "v_bi_ml_risk_summary"} <= views


# ------------------------------------------------------------------ Mục 1


def test_ml_summary_view_uses_latest_model_only(conn):
    rows = conn.execute(
        "SELECT predicted_risk_level, student_count FROM dw.v_bi_ml_risk_summary"
    ).fetchall()
    assert dict(rows) == {"High": 1, "Medium": 1, "Low": 1, "Insufficient Data": 1}


def test_ml_high_risk_kpi_metric(conn):
    # Biểu thức của saved metric high_risk_count trong dataset v_bi_ml_risk_summary
    with open(os.path.join(DATASET_DIR, "v_bi_ml_risk_summary.yaml"), encoding="utf-8") as fh:
        metric = next(m for m in yaml.safe_load(fh)["metrics"] if m["metric_name"] == "high_risk_count")
    value = conn.execute(f"SELECT {metric['expression']} FROM dw.v_bi_ml_risk_summary").fetchone()[0]
    assert value == 1


@pytest.mark.parametrize(
    "dataset_file",
    ["v_bi_high_risk_students.yaml", "v_bi_ml_risk_predictions.yaml", "v_bi_ml_risk_summary.yaml",
     "v_bi_academic_kpi.yaml"],
)
def test_superset_dataset_columns_and_metrics_run_on_real_view(conn, dataset_file):
    with open(os.path.join(DATASET_DIR, dataset_file), encoding="utf-8") as fh:
        ds = yaml.safe_load(fh)
    view = f'{ds["schema"]}.{ds["table_name"]}'
    real_cols = {
        r[0]
        for r in conn.execute(
            "SELECT column_name FROM information_schema.columns WHERE table_schema = %s AND table_name = %s",
            (ds["schema"], ds["table_name"]),
        ).fetchall()
    }
    declared = {c["column_name"] for c in ds["columns"]}
    assert declared <= real_cols, f"Cột không có trong view: {declared - real_cols}"
    for m in ds.get("metrics") or []:
        conn.execute(f"SELECT {m['expression']} FROM {view}").fetchone()
