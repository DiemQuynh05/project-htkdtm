"""
Kiểm thử tĩnh bộ Dashboard-as-Code Superset (không cần Superset / PostgreSQL).

Mục đích: bắt lỗi tham chiếu trước khi import vào Superset, đặc biệt cho phần
tích hợp kết quả mô hình ML vào Dashboard 1 (Quản lý học vụ).

Chạy (từ thư mục nhom05-65httt):  python -m pytest src/bi/tests -v
"""

import importlib.util
import json
import os
import re
import zipfile

import pytest
import yaml

BI_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ASSETS_DIR = os.path.join(BI_DIR, "superset_dashboards")
SQL_DIR = os.path.join(os.path.dirname(BI_DIR), "database")

ML_DATASETS = {
    "v_bi_ml_risk_predictions": "22222222-2222-2222-2222-222222221006",
    "v_bi_ml_risk_summary": "22222222-2222-2222-2222-222222221007",
}
ML_CHART_UUIDS = {
    "33333333-3333-3333-3333-333333331007",  # KPI nguy cơ cao (ML)
    "33333333-3333-3333-3333-333333331008",  # Pie phân bố mức nguy cơ
    "33333333-3333-3333-3333-333333331009",  # Bar nguy cơ theo học phần
    "33333333-3333-3333-3333-333333331010",  # Bar đối chiếu dự báo vs thực tế
}
RISK_TABLE_CHART_UUID = "33333333-3333-3333-3333-333333331005"
VLE_CHART_UUID = "33333333-3333-3333-3333-333333331011"
SKILL_GAP_CHART_UUIDS = {
    "33333333-3333-3333-3333-333333333006",  # Bar phân bố khoảng trống kỹ năng
    "33333333-3333-3333-3333-333333333007",  # Bảng xếp hạng ưu tiên Skill Gap
}
DASHBOARD_1 = "01_Quan_Ly_Hoc_Vu.yaml"
DASHBOARD_3 = "03_Xu_Huong_Nganh_Nghe.yaml"


def _load_dir(sub):
    folder = os.path.join(ASSETS_DIR, sub)
    items = {}
    for root, _, files in os.walk(folder):
        for fname in sorted(files):
            if fname.endswith(".yaml"):
                with open(os.path.join(root, fname), encoding="utf-8") as fh:
                    items[fname] = yaml.safe_load(fh)
    return items


DATASETS = _load_dir("datasets")
CHARTS = _load_dir("charts")
DASHBOARDS = _load_dir("dashboards")
DATASETS_BY_UUID = {d["uuid"]: d for d in DATASETS.values()}
CHARTS_BY_UUID = {c["uuid"]: c for c in CHARTS.values()}


def _chart_column_refs(params):
    """Các tên cột mà một chart tham chiếu trực tiếp."""
    refs = []
    for key in ("x_axis", "all_columns_x", "all_columns_y", "series", "entity"):
        if isinstance(params.get(key), str):
            refs.append(params[key])
    for key in ("groupby", "all_columns", "columns"):
        refs += [c for c in params.get(key) or [] if isinstance(c, str)]
    for flt in params.get("adhoc_filters") or []:
        if flt.get("expressionType") == "SIMPLE":
            refs.append(flt["subject"])
    for item in params.get("order_by_cols") or []:
        refs.append(json.loads(item)[0])
    return refs


def _chart_metric_refs(params):
    """Các metric dạng chuỗi (saved metric) mà chart tham chiếu, và cột của metric SIMPLE."""
    metrics, columns = [], []
    raw = list(params.get("metrics") or [])
    if params.get("metric") is not None:
        raw.append(params["metric"])
    for m in raw:
        if isinstance(m, str):
            metrics.append(m)
        elif isinstance(m, dict) and m.get("expressionType") == "SIMPLE":
            columns.append(m["column"]["column_name"])
    return metrics, columns


def _sql_view_columns(sql_text, view_name):
    """Lấy danh sách alias cột ở mệnh đề SELECT ngoài cùng của một view (đủ dùng cho các view của nhóm)."""
    match = re.search(
        rf"CREATE OR REPLACE VIEW dw\.{view_name} AS(.*?);\s*(?:--|CREATE|$)",
        sql_text,
        re.S,
    )
    assert match, f"Không tìm thấy định nghĩa view {view_name}"
    body = re.sub(r"--[^\n]*", "", match.group(1))
    # Bỏ các CTE (WITH ... ) để lấy SELECT ngoài cùng
    depth, start = 0, None
    outer_select = None
    i = 0
    while i < len(body):
        ch = body[i]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif depth == 0 and body[i:i + 6].upper() == "SELECT" and not body[i - 1].isalnum():
            start = i + 6
            break
        i += 1
    assert start is not None
    depth = 0
    for j in range(start, len(body)):
        ch = body[j]
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        elif depth == 0 and re.match(r"\sFROM\s", body[j - 1:j + 5], re.I):
            outer_select = body[start:j]
            break
    assert outer_select is not None
    parts, depth, cur = [], 0, ""
    for ch in outer_select:
        if ch == "(":
            depth += 1
        elif ch == ")":
            depth -= 1
        if ch == "," and depth == 0:
            parts.append(cur)
            cur = ""
        else:
            cur += ch
    parts.append(cur)
    cols = []
    for p in parts:
        p = p.strip()
        alias = re.search(r"\bAS\s+(\w+)\s*$", p, re.I)
        cols.append(alias.group(1) if alias else p.split(".")[-1].strip())
    return cols


# ------------------------------------------------------------------ tính toàn vẹn chung


def test_all_uuids_are_unique():
    uuids = [d["uuid"] for d in DATASETS.values()]
    uuids += [c["uuid"] for c in CHARTS.values()]
    uuids += [d["uuid"] for d in DASHBOARDS.values()]
    assert len(uuids) == len(set(uuids))


@pytest.mark.parametrize("fname", sorted(CHARTS))
def test_chart_points_to_existing_dataset_and_columns(fname):
    chart = CHARTS[fname]
    dataset = DATASETS_BY_UUID.get(chart["dataset_uuid"])
    assert dataset is not None, f"{fname}: dataset_uuid không tồn tại"
    columns = {c["column_name"] for c in dataset["columns"]}
    saved_metrics = {m["metric_name"] for m in dataset.get("metrics") or []}

    params = chart["params"]
    assert params["viz_type"] == chart["viz_type"]
    for col in _chart_column_refs(params):
        assert col in columns, f"{fname}: cột '{col}' không có trong {dataset['table_name']}"
    metrics, metric_cols = _chart_metric_refs(params)
    for m in metrics:
        assert m in saved_metrics, f"{fname}: metric '{m}' không có trong {dataset['table_name']}"
    for col in metric_cols:
        assert col in columns, f"{fname}: cột metric '{col}' không có trong {dataset['table_name']}"


@pytest.mark.parametrize("fname", sorted(DASHBOARDS))
def test_dashboard_layout_is_consistent(fname):
    position = DASHBOARDS[fname]["position"]
    # mọi node con phải tồn tại và mỗi node chỉ có một cha
    seen_children = []
    for node_id, node in position.items():
        if node_id == "DASHBOARD_VERSION_KEY":
            continue
        assert node["id"] == node_id
        for child in node.get("children", []):
            assert child in position, f"{fname}: thiếu node {child}"
            seen_children.append(child)
    assert len(seen_children) == len(set(seen_children))
    # mọi node trừ ROOT đều được gắn vào layout
    orphans = {k for k in position if k not in ("DASHBOARD_VERSION_KEY", "ROOT_ID")} - set(seen_children)
    assert not orphans, f"{fname}: node không được gắn vào layout: {orphans}"

    chart_ids = []
    for node in position.values():
        if isinstance(node, dict) and node.get("type") == "CHART":
            meta = node["meta"]
            chart = CHARTS_BY_UUID.get(meta["uuid"])
            assert chart is not None, f"{fname}: chart {meta['uuid']} không tồn tại"
            assert meta["sliceName"] == chart["slice_name"]
            chart_ids.append(meta["chartId"])
        if isinstance(node, dict) and node.get("type") == "ROW":
            widths = sum(position[c]["meta"]["width"] for c in node["children"])
            assert widths <= 12, f"{fname}: hàng {node['id']} rộng {widths} > 12 cột"
    assert len(chart_ids) == len(set(chart_ids))


# ------------------------------------------------------------------ Mục 1: đưa kết quả ML lên Superset


@pytest.mark.parametrize("view_name,uuid", sorted(ML_DATASETS.items()))
def test_ml_views_have_superset_datasets(view_name, uuid):
    dataset = DATASETS_BY_UUID.get(uuid)
    assert dataset is not None
    assert dataset["table_name"] == view_name
    assert dataset["schema"] == "dw"


def test_dashboard_1_contains_all_ml_charts():
    position = DASHBOARDS[DASHBOARD_1]["position"]
    used = {n["meta"]["uuid"] for n in position.values() if isinstance(n, dict) and n.get("type") == "CHART"}
    assert ML_CHART_UUIDS <= used
    assert RISK_TABLE_CHART_UUID in used


def test_ml_charts_use_ml_datasets():
    ml_dataset_uuids = set(ML_DATASETS.values())
    for uuid in ML_CHART_UUIDS:
        assert CHARTS_BY_UUID[uuid]["dataset_uuid"] in ml_dataset_uuids


# ------------------------------------------------------------------ Mục 2: danh sách cảnh báo lấy từ ML


def test_risk_table_shows_ml_columns_and_filters_high_medium():
    params = CHARTS_BY_UUID[RISK_TABLE_CHART_UUID]["params"]
    for col in ("risk_level", "risk_probability", "model_name", "cutoff_day"):
        assert col in params["all_columns"]
    risk_filter = [f for f in params["adhoc_filters"] if f["subject"] == "risk_level"]
    assert risk_filter and risk_filter[0]["operator"] == "IN"
    assert set(risk_filter[0]["comparator"]) == {"High", "Medium"}
    assert json.loads(params["order_by_cols"][0]) == ["risk_probability", False]


def test_high_risk_view_takes_risk_level_from_ml_prediction():
    with open(os.path.join(SQL_DIR, "dw_views_academic.sql"), encoding="utf-8") as fh:
        sql = fh.read()
    view = re.search(r"CREATE OR REPLACE VIEW dw\.v_bi_high_risk_students AS(.*?);", sql, re.S).group(1)
    assert "dw.fact_risk_prediction" in view
    assert "COALESCE(ml.predicted_risk_level, 'Not Predicted') AS risk_level" in view
    assert "f.risk_level" not in re.sub(r"--[^\n]*", "", view)

    kpi = re.search(r"CREATE OR REPLACE VIEW dw\.v_bi_academic_kpi AS(.*?);", sql, re.S).group(1)
    assert "f.risk_level" not in re.sub(r"--[^\n]*", "", kpi)


def test_ml_sql_file_does_not_drop_prediction_table():
    """Chạy lại dw_ml_risk_predictions.sql không được DROP ... CASCADE bảng dự báo
    (nếu có sẽ xóa luôn view v_bi_high_risk_students phụ thuộc vào nó)."""
    with open(os.path.join(SQL_DIR, "dw_ml_risk_predictions.sql"), encoding="utf-8") as fh:
        sql = re.sub(r"--[^\n]*", "", fh.read())
    assert "DROP TABLE" not in sql.upper()
    with open(os.path.join(SQL_DIR, "dw_star_schema.sql"), encoding="utf-8") as fh:
        assert "CREATE TABLE dw.fact_risk_prediction" in fh.read()


@pytest.mark.parametrize(
    "sql_file,view_name,dataset_file",
    [
        # Dashboard 1: Quản lý học vụ + ML + VLE
        ("dw_views_academic.sql", "v_bi_academic_kpi", "v_bi_academic_kpi.yaml"),
        ("dw_views_academic.sql", "v_bi_academic_funnel", "v_bi_academic_funnel.yaml"),
        ("dw_views_academic.sql", "v_bi_high_risk_students", "v_bi_high_risk_students.yaml"),
        ("dw_views_academic.sql", "v_bi_learning_outcomes_by_course", "v_bi_learning_outcomes_by_course.yaml"),
        ("dw_views_academic.sql", "v_bi_vle_engagement", "v_bi_vle_engagement.yaml"),
        ("dw_ml_risk_predictions.sql", "v_bi_ml_risk_predictions", "v_bi_ml_risk_predictions.yaml"),
        ("dw_ml_risk_predictions.sql", "v_bi_ml_risk_summary", "v_bi_ml_risk_summary.yaml"),
        # Dashboard 2: Chất lượng đào tạo
        ("dw_views_quality.sql", "v_bi_quality_kpi", "v_bi_quality_kpi.yaml"),
        ("dw_views_quality.sql", "v_bi_provider_comparison", "v_bi_provider_comparison.yaml"),
        ("dw_views_quality.sql", "v_bi_difficulty_heatmap", "v_bi_difficulty_heatmap.yaml"),
        ("dw_views_quality.sql", "v_bi_feedback_issues", "v_bi_feedback_issues.yaml"),
        # Dashboard 3: Xu hướng ngành nghề + Skill Gap
        ("dw_views_careers.sql", "v_bi_industry_demand", "v_bi_industry_demand.yaml"),
        ("dw_views_careers.sql", "v_bi_job_trends_timeseries", "v_bi_job_trends_timeseries.yaml"),
        ("dw_views_careers.sql", "v_bi_top_skills_demand", "v_bi_top_skills_demand.yaml"),
        ("dw_views_careers.sql", "v_bi_vn_vs_global_trends", "v_bi_vn_vs_global_trends.yaml"),
        ("dw_skill_gap.sql", "v_bi_skill_gap", "v_bi_skill_gap.yaml"),
        ("dw_skill_gap.sql", "v_bi_skill_gap_summary", "v_bi_skill_gap_summary.yaml"),
    ],
)
def test_dataset_columns_exist_in_sql_view(sql_file, view_name, dataset_file):
    with open(os.path.join(SQL_DIR, sql_file), encoding="utf-8") as fh:
        view_cols = set(_sql_view_columns(fh.read(), view_name))
    dataset_cols = {c["column_name"] for c in DATASETS[dataset_file]["columns"]}
    missing = dataset_cols - view_cols
    assert not missing, f"{dataset_file}: cột không có trong view {view_name}: {missing}"


def test_dashboard_1_includes_vle_engagement_chart():
    position = DASHBOARDS[DASHBOARD_1]["position"]
    used = {n["meta"]["uuid"] for n in position.values() if isinstance(n, dict) and n.get("type") == "CHART"}
    assert VLE_CHART_UUID in used


def test_dashboard_3_includes_skill_gap_charts():
    position = DASHBOARDS[DASHBOARD_3]["position"]
    used = {n["meta"]["uuid"] for n in position.values() if isinstance(n, dict) and n.get("type") == "CHART"}
    assert SKILL_GAP_CHART_UUIDS <= used


def test_docker_init_creates_all_dw_views_in_order():
    for compose_path in (
        os.path.join(BI_DIR, "docker-compose.yml"),
        os.path.join(SQL_DIR, "docker-compose.yml"),
    ):
        with open(compose_path, encoding="utf-8") as fh:
            compose = yaml.safe_load(fh)
        mounts = compose["services"]["postgres"]["volumes"]
        init = {m.split(":")[1].rsplit("/", 1)[-1]: m.split(":")[0] for m in mounts if "initdb.d" in m}
        order = sorted(init)
        star = next(k for k in order if init[k].endswith("dw_star_schema.sql"))
        academic = next(k for k in order if init[k].endswith("dw_views_academic.sql"))
        ml = next(k for k in order if init[k].endswith("dw_ml_risk_predictions.sql"))
        skill_gap = next(k for k in order if init[k].endswith("dw_skill_gap.sql"))
        assert order.index(star) < order.index(academic) < order.index(ml) < order.index(skill_gap)


def test_bi_docker_compose_mounts_bundle_builder():
    with open(os.path.join(BI_DIR, "docker-compose.yml"), encoding="utf-8") as fh:
        compose = yaml.safe_load(fh)
    superset_mounts = compose["services"]["superset"]["volumes"]
    assert any("build_superset_bundle.py" in m for m in superset_mounts)


def test_init_superset_enables_embedded_dashboards_and_uses_lf():
    init_path = os.path.join(BI_DIR, "init_superset.sh")
    with open(init_path, "rb") as fh:
        raw = fh.read()
    assert b"\r\n" not in raw, "init_superset.sh phải dùng LF để chạy ổn định trong Linux container"
    text = raw.decode("utf-8")
    assert "EmbeddedDashboardDAO.upsert" in text
    for slug in ("quan-ly-hoc-vu", "chat-luong-dao-tao", "xu-huong-nganh-nghe"):
        assert slug in text


def test_build_superset_bundle_creates_valid_zips(tmp_path):
    spec = importlib.util.spec_from_file_location(
        "build_superset_bundle", os.path.join(BI_DIR, "build_superset_bundle.py")
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)

    dash_zip, ds_zip = mod.build_bundle(assets_dir=ASSETS_DIR, output_dir=str(tmp_path))
    assert os.path.exists(dash_zip)
    assert os.path.exists(ds_zip)

    with zipfile.ZipFile(dash_zip) as zf:
        names = set(zf.namelist())
        assert "training_analytics_dashboards/metadata.yaml" in names
        assert "training_analytics_dashboards/dashboards/01_Quan_Ly_Hoc_Vu.yaml" in names
        assert "training_analytics_dashboards/dashboards/02_Chat_Luong_Dao_Tao.yaml" in names
        assert "training_analytics_dashboards/dashboards/03_Xu_Huong_Nganh_Nghe.yaml" in names

    with zipfile.ZipFile(ds_zip) as zf:
        names = set(zf.namelist())
        assert "training_analytics_datasources/metadata.yaml" in names
        assert "training_analytics_datasources/databases/Training_Analytics_DW.yaml" in names
        assert len([n for n in names if "/datasets/" in n]) == len(DATASETS)
