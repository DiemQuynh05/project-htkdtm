"""
Đóng gói Superset Dashboard-as-Code Bundle (.zip)
Phụ trách: Nguyễn Quang Đức (Data Warehouse & BI)

Tạo tệp training_analytics_dashboards.zip chuẩn Superset Export v1.0.0
để import trực tiếp qua CLI (`superset import-dashboards`) hoặc UI Superset.
"""

import os
import zipfile
from typing import Optional

BI_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_ASSETS_DIR = os.path.join(BI_DIR, "superset_dashboards")


def build_bundle(assets_dir: Optional[str] = None, output_dir: Optional[str] = None):
    assets_dir = assets_dir or os.getenv("BI_ASSETS_DIR", DEFAULT_ASSETS_DIR)
    output_dir = output_dir or assets_dir
    output_zip = os.path.join(output_dir, "training_analytics_dashboards.zip")
    datasource_zip = os.path.join(output_dir, "training_analytics_datasources.zip")

    if not os.path.exists(assets_dir):
        raise FileNotFoundError(f"Không tìm thấy thư mục assets: {assets_dir}")

    os.makedirs(output_dir, exist_ok=True)

    file_count = 0
    with zipfile.ZipFile(output_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        for root, _, files in os.walk(assets_dir):
            for fname in sorted(files):
                if not fname.endswith(".yaml"):
                    continue
                full_path = os.path.join(root, fname)
                rel_path = os.path.relpath(full_path, assets_dir)
                arc_name = os.path.join("training_analytics_dashboards", rel_path).replace("\\", "/")
                zf.write(full_path, arc_name)
                file_count += 1

    print(f"[OK] Đã đóng gói {file_count} tệp YAML vào: {output_zip}")
    datasource_count = 0
    with zipfile.ZipFile(datasource_zip, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr(
            "training_analytics_datasources/metadata.yaml",
            "version: 1.0.0\ntype: SqlaTable\n",
        )
        for root, _, files in os.walk(assets_dir):
            for fname in sorted(files):
                if not fname.endswith(".yaml"):
                    continue
                full_path = os.path.join(root, fname)
                rel_path = os.path.relpath(full_path, assets_dir).replace("\\", "/")
                if not rel_path.startswith(("databases/", "datasets/")):
                    continue
                zf.write(
                    full_path,
                    os.path.join("training_analytics_datasources", rel_path).replace("\\", "/"),
                )
                datasource_count += 1

    print(f"[OK] Đã đóng gói {datasource_count} tệp datasource YAML vào: {datasource_zip}")
    return output_zip, datasource_zip


if __name__ == "__main__":
    build_bundle()
