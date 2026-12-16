#!/bin/bash
set -e

echo "[*] Khoi tao metadata database cho Apache Superset..."
superset db upgrade

echo "[*] Tao tai khoan Admin Superset..."
superset fab create-admin \
    --username "${SUPERSET_ADMIN_USER:-admin}" \
    --firstname "Nguyen Quang" \
    --lastname "Duc" \
    --email "${SUPERSET_ADMIN_EMAIL:-2351160512@e.tlu.edu.vn}" \
    --password "${SUPERSET_ADMIN_PASSWORD:-admin}" || true

echo "[*] Khoi tao roles & permissions..."
superset init

if [ -f "/app/build_superset_bundle.py" ] && [ -d "/app/bi_assets" ]; then
    echo "[*] Tu dong dong goi Superset Dashboard-as-Code bundle tu YAML..."
    BI_ASSETS_DIR="/app/bi_assets" python /app/build_superset_bundle.py
fi

if [ -f "/app/bi_assets/training_analytics_datasources.zip" ]; then
    echo "[*] Import database va datasets BI..."
    superset import-datasources -p /app/bi_assets/training_analytics_datasources.zip -u "${SUPERSET_ADMIN_USER:-admin}"
fi

if [ -f "/app/bi_assets/training_analytics_dashboards.zip" ]; then
    echo "[*] Import 3 Dashboards BI tu training_analytics_dashboards.zip..."
    superset import-dashboards -p /app/bi_assets/training_analytics_dashboards.zip -u "${SUPERSET_ADMIN_USER:-admin}"
fi

echo "[*] Cap nhat quyen datasource..."
superset init

echo "[*] Cau hinh role EmbeddedViewer chi doc cho guest token..."
python - <<'PY'
import json
import os

from superset.app import create_app
from superset.extensions import db

required_permissions = [
    ("can_get_embedded", "Dashboard"),
    ("can_read", "Dashboard"),
    ("can_read", "DashboardFilterStateRestApi"),
    ("can_read", "DashboardPermalinkRestApi"),
    ("can_read", "EmbeddedDashboard"),
    ("can_read", "Chart"),
    ("can_read", "Dataset"),
    ("can_read", "Database"),
    ("can_get", "Datasource"),
    ("can_dashboard", "Superset"),
    ("can_explore_json", "Superset"),
    ("can_slice", "Superset"),
    ("can_fetch_datasource_metadata", "Superset"),
    ("can_query", "Api"),
    ("can_query_form_data", "Api"),
    ("can_time_range", "Api"),
]

app = create_app()
with app.app_context():
    from superset.connectors.sqla.models import SqlaTable
    from superset.daos.dashboard import EmbeddedDashboardDAO
    from superset.models.dashboard import Dashboard
    from superset.models.slice import Slice

    security_manager = app.appbuilder.sm
    role = security_manager.find_role("EmbeddedViewer")
    if role is None:
        role = security_manager.add_role("EmbeddedViewer")
    datasets = db.session.query(SqlaTable).filter(SqlaTable.schema == "dw").all()
    charts = db.session.query(Slice).all()
    for chart in charts:
        if not str(chart.uuid).startswith("33333333-3333-3333-3333-33333333"):
            continue
        if chart.datasource_id is None or chart.datasource_type is None:
            raise RuntimeError(f"Chart {chart.uuid} has no datasource configured")
        params = json.loads(chart.params or "{}")
        datasource_ref = f"{chart.datasource_id}__{chart.datasource_type}"
        params["datasource"] = datasource_ref
        chart.params = json.dumps(params)
        if chart.query_context:
            query_context = json.loads(chart.query_context)
            query_context["datasource"] = {
                "id": chart.datasource_id,
                "type": chart.datasource_type,
            }
            query_context.setdefault("form_data", {})["datasource"] = datasource_ref
            chart.query_context = json.dumps(query_context)
    required_permissions.extend(
        ("datasource_access", dataset.perm) for dataset in datasets
    )
    permissions = []
    for permission_name, view_name in required_permissions:
        permission = security_manager.find_permission_view_menu(
            permission_name, view_name
        )
        if permission is None:
            raise RuntimeError(
                f"Missing Superset permission {permission_name} on {view_name}"
            )
        permissions.append(permission)
    role.permissions = permissions
    db.session.commit()

    # Tu dong bat Embedded Dashboard (giu nguyen UUID neu da ton tai) va in gia tri cho backend/.env
    raw_domains = os.getenv(
        "SUPERSET_EMBED_ALLOWED_DOMAINS",
        "http://127.0.0.1:8000,http://localhost:8000",
    )
    allowed_domains = [d.strip() for d in raw_domains.split(",") if d.strip()]
    slug_env_map = [
        ("quan-ly-hoc-vu", "SUPERSET_EMBED_LEARNING_ID", "SUPERSET_DASHBOARD_LEARNING_PK"),
        ("chat-luong-dao-tao", "SUPERSET_EMBED_QUALITY_ID", "SUPERSET_DASHBOARD_QUALITY_PK"),
        ("xu-huong-nganh-nghe", "SUPERSET_EMBED_CAREERS_ID", "SUPERSET_DASHBOARD_CAREERS_PK"),
    ]
    print("[*] Cau hinh Embedded Dashboards (copy vao src/backend/.env neu chua co):")
    for slug, embed_env, pk_env in slug_env_map:
        dash = db.session.query(Dashboard).filter(Dashboard.slug == slug).first()
        if dash is None:
            continue
        dash.published = True
        embedded = EmbeddedDashboardDAO.upsert(dash, allowed_domains)
        db.session.commit()
        print(f"    {embed_env}={embedded.uuid}")
        print(f"    {pk_env}={dash.id}")
PY

echo "[*] Khoi dong Apache Superset server tai cong 8088..."
/usr/bin/run-server.sh
