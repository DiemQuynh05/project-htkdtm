import json
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.conf import settings


class SupersetToolError(Exception):
    pass


TOOL_DEFINITIONS = [
    {
        "name": "list_datasets",
        "description": "Liệt kê các dataset Superset có thể dùng cho phân tích.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "search": {"type": "string", "description": "Từ khóa tên bảng hoặc dataset."},
                "limit": {"type": "integer", "minimum": 1, "maximum": 50},
            },
        },
    },
    {
        "name": "get_dataset",
        "description": "Lấy mô tả, cấp thời gian và danh sách cột thực tế của dataset.",
        "inputSchema": {
            "type": "object",
            "properties": {"dataset_id": {"type": "integer"}},
            "required": ["dataset_id"],
        },
    },
    {
        "name": "create_chart",
        "description": "Tạo biểu đồ Superset từ dataset và các cột có sẵn.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "dataset_id": {"type": "integer"},
                "chart_name": {"type": "string"},
                "viz_type": {
                    "type": "string",
                    "description": (
                        "Dùng echarts_timeseries_bar cho biểu đồ cột, "
                        "echarts_timeseries_line cho xu hướng thời gian, "
                        "pie cho biểu đồ tròn hoặc table cho bảng."
                    ),
                    "enum": [
                        "echarts_timeseries_bar",
                        "echarts_timeseries_line", "pie", "table",
                    ],
                },
                "groupby_column": {"type": "string"},
                "metric_column": {"type": "string"},
                "dashboard_key": {
                    "type": "string",
                    "enum": ["learning", "quality", "careers"],
                    "description": "Dashboard đang hiển thị trên trang hiện tại.",
                },
                "filter_column": {
                    "type": "string",
                    "description": "Cột dùng để lọc dữ liệu, nếu người dùng yêu cầu lọc.",
                },
                "filter_value": {
                    "type": "string",
                    "description": "Giá trị lọc bằng chính xác trên filter_column.",
                },
                "aggregate": {
                    "type": "string",
                    "enum": ["SUM", "COUNT", "AVG", "MIN", "MAX"],
                },
            },
            "required": [
                "dataset_id", "chart_name", "viz_type",
                "groupby_column", "metric_column", "dashboard_key",
            ],
        },
    },
    {
        "name": "create_dashboard",
        "description": "Tạo dashboard Superset mới để người dùng có thể thêm biểu đồ.",
        "inputSchema": {
            "type": "object",
            "properties": {"dashboard_title": {"type": "string"}},
            "required": ["dashboard_title"],
        },
    },
]


def _read_json(response):
    try:
        result = json.loads(response.read().decode("utf-8"))
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise SupersetToolError("Superset trả về phản hồi không hợp lệ.") from exc
    if not isinstance(result, dict):
        raise SupersetToolError("Superset trả về phản hồi không hợp lệ.")
    return result


def _resource(response):
    resource = response.get("result", response)
    if not isinstance(resource, dict):
        raise SupersetToolError("Superset trả về dữ liệu tài nguyên không hợp lệ.")
    return resource


class SupersetClient:
    def __init__(self):
        if not settings.SUPERSET_USERNAME or not settings.SUPERSET_PASSWORD:
            raise SupersetToolError("Chưa cấu hình tài khoản kết nối Superset.")
        self.base_url = settings.SUPERSET_API_URL.rstrip("/")
        self.access_token = None

    def _request(self, method, path, payload=None, csrf=False):
        self._authenticate()
        headers = {
            "Authorization": f"Bearer {self.access_token}",
            "Accept": "application/json",
        }
        data = None
        if payload is not None:
            headers["Content-Type"] = "application/json"
            data = json.dumps(payload).encode("utf-8")
        if csrf:
            headers["X-CSRFToken"] = self._csrf_token()
            headers["Referer"] = settings.SUPERSET_URL.rstrip("/") + "/"
        request = Request(
            self.base_url + path,
            data=data,
            headers=headers,
            method=method,
        )
        try:
            with urlopen(request, timeout=15) as response:
                return _read_json(response)
        except HTTPError as exc:
            raise SupersetToolError(
                f"Superset từ chối yêu cầu (HTTP {exc.code})."
            ) from exc
        except (URLError, TimeoutError) as exc:
            raise SupersetToolError("Không thể kết nối Superset.") from exc

    def _authenticate(self):
        if self.access_token:
            return
        payload = {
            "username": settings.SUPERSET_USERNAME,
            "password": settings.SUPERSET_PASSWORD,
            "provider": "db",
            "refresh": True,
        }
        request = Request(
            self.base_url + "/api/v1/security/login",
            data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json", "Accept": "application/json"},
            method="POST",
        )
        try:
            with urlopen(request, timeout=15) as response:
                result = _read_json(response)
        except HTTPError as exc:
            raise SupersetToolError(
                f"Đăng nhập Superset thất bại (HTTP {exc.code})."
            ) from exc
        except (URLError, TimeoutError) as exc:
            raise SupersetToolError("Không thể kết nối Superset.") from exc
        self.access_token = result.get("access_token")
        if not self.access_token:
            raise SupersetToolError("Superset không cấp access token.")

    def _csrf_token(self):
        result = self._request("GET", "/api/v1/security/csrf_token/")
        token = result.get("result") or result.get("csrf_token")
        if not token:
            raise SupersetToolError("Superset không cấp CSRF token.")
        return token

    def list_datasets(self, search="", limit=20):
        limit = max(1, min(int(limit), 50))
        query = urlencode({"q": f"(page:0,page_size:{limit})"})
        response = self._request("GET", f"/api/v1/dataset/?{query}")
        datasets = response.get("result", [])
        if not isinstance(datasets, list) or any(
            not isinstance(dataset, dict) for dataset in datasets
        ):
            raise SupersetToolError("Superset trả về danh sách dataset không hợp lệ.")
        if search:
            term = search.casefold()
            datasets = [
                dataset for dataset in datasets
                if term in str(dataset.get("table_name", "")).casefold()
                or term in str(dataset.get("schema", "")).casefold()
                or term in str(dataset.get("description", "")).casefold()
            ]
        return [
            {
                "id": dataset.get("id"),
                "name": dataset.get("table_name"),
                "schema": dataset.get("schema"),
                "description": dataset.get("description"),
                "time_column": dataset.get("main_dttm_col"),
                "database": (dataset.get("database") or {}).get("database_name"),
            }
            for dataset in datasets[:limit]
        ]

    def get_dataset(self, dataset_id):
        dataset = _resource(self._request("GET", f"/api/v1/dataset/{_dataset_id(dataset_id)}"))
        columns = dataset.get("columns", [])
        if not isinstance(columns, list) or any(
            not isinstance(column, dict) for column in columns
        ):
            raise SupersetToolError("Superset trả về cấu trúc cột không hợp lệ.")
        return {
            "id": dataset.get("id"),
            "name": dataset.get("table_name"),
            "schema": dataset.get("schema"),
            "description": dataset.get("description"),
            "time_column": dataset.get("main_dttm_col"),
            "columns": [
                {
                    "name": column.get("column_name"),
                    "type": column.get("type"),
                    "is_temporal": column.get("is_dttm", False),
                }
                for column in columns
            ],
        }

    def create_chart(
        self, dataset_id, chart_name, viz_type, groupby_column, metric_column, aggregate,
        filter_column="", filter_value="", dashboard_key=None,
    ):
        dataset_id = _dataset_id(dataset_id)
        dataset = _resource(self._request("GET", f"/api/v1/dataset/{dataset_id}"))
        raw_columns = dataset.get("columns", [])
        if not isinstance(raw_columns, list) or any(
            not isinstance(column, dict) for column in raw_columns
        ):
            raise SupersetToolError("Superset trả về cấu trúc cột không hợp lệ.")
        columns = {
            column["column_name"]: column
            for column in raw_columns
            if column.get("column_name")
        }
        if groupby_column not in columns or metric_column not in columns:
            raise SupersetToolError(
                "Tên cột không tồn tại trong dataset đã chọn."
            )
        if bool(filter_column) != bool(filter_value):
            raise SupersetToolError(
                "Cần cung cấp cả cột và giá trị nếu muốn lọc dữ liệu."
            )
        if filter_column and filter_column not in columns:
            raise SupersetToolError("Cột lọc không tồn tại trong dataset đã chọn.")
        if len(filter_value) > 200:
            raise SupersetToolError("Giá trị lọc không được vượt quá 200 ký tự.")
        if viz_type not in {
            "echarts_timeseries_bar",
            "echarts_timeseries_line", "pie", "table",
        }:
            raise SupersetToolError("Loại biểu đồ không được hỗ trợ.")
        if aggregate not in {"SUM", "COUNT", "AVG", "MIN", "MAX"}:
            raise SupersetToolError("Phép tổng hợp không được hỗ trợ.")
        chart_name = chart_name.strip()
        if not chart_name or len(chart_name) > 200:
            raise SupersetToolError("Tên biểu đồ phải có từ 1 đến 200 ký tự.")
        dashboard_id = (
            self._configured_dashboard_id(dashboard_key) if dashboard_key else None
        )

        dataset_ref = f"{dataset_id}__table"
        metric = {
            "expressionType": "SIMPLE",
            "column": columns[metric_column],
            "aggregate": aggregate,
            "label": f"{aggregate}({metric_column})",
            "hasCustomLabel": False,
            "optionName": f"metric_{metric_column}",
        }
        params = {
            "datasource": dataset_ref,
            "viz_type": viz_type,
            "metrics": [metric],
            "x_axis": groupby_column,
            "groupby": [groupby_column] if viz_type == "pie" else [],
            "row_limit": 10000,
            "adhoc_filters": (
                [{
                    "clause": "WHERE",
                    "expressionType": "SIMPLE",
                    "subject": filter_column,
                    "operator": "==",
                    "comparator": filter_value,
                }]
                if filter_column else []
            ),
            "order_desc": True,
        }
        if viz_type == "echarts_timeseries_line":
            params["time_grain_sqla"] = "P1M"
        chart_payload = {
            "slice_name": chart_name,
            "viz_type": viz_type,
            "datasource_id": dataset_id,
            "datasource_type": "table",
            "params": json.dumps(params),
        }
        if dashboard_id is not None:
            chart_payload["dashboards"] = [dashboard_id]
        response = self._request(
            "POST",
            "/api/v1/chart/",
            chart_payload,
            csrf=True,
        )
        chart = _resource(response)
        chart_id = chart.get("id")
        if not chart_id:
            raise SupersetToolError("Superset đã lưu chart nhưng không trả về mã chart.")
        result = {
            "id": chart_id,
            "name": chart.get("slice_name", chart_name),
        }
        if dashboard_key:
            dashboard_id = self.add_chart_to_dashboard(
                dashboard_key, chart_id, result["name"]
            )
            result.update({
                "dashboard_key": dashboard_key,
                "dashboard_id": dashboard_id,
                "inline": True,
            })
        else:
            result["url"] = (
                f"{settings.SUPERSET_URL.rstrip('/')}/explore/?slice_id={chart_id}"
            )
        return result

    def add_chart_to_dashboard(self, dashboard_key, chart_id, chart_name):
        dashboard_id = self._configured_dashboard_id(dashboard_key)
        dashboard = _resource(
            self._request("GET", f"/api/v1/dashboard/{dashboard_id}")
        )
        position_json = dashboard.get("position_json") or "{}"
        try:
            if isinstance(position_json, str):
                position_json = json.loads(position_json)
        except json.JSONDecodeError as exc:
            raise SupersetToolError(
                "Bố cục dashboard Superset hiện tại không hợp lệ."
            ) from exc
        if not isinstance(position_json, dict):
            raise SupersetToolError("Bố cục dashboard Superset hiện tại không hợp lệ.")
        grid = position_json.get("GRID_ID")
        if not isinstance(grid, dict) or not isinstance(grid.get("children"), list):
            raise SupersetToolError(
                "Không tìm thấy vùng nội dung trong bố cục dashboard Superset."
            )
        if any(
            isinstance(component, dict)
            and (component.get("meta") or {}).get("chartId") == chart_id
            for component in position_json.values()
        ):
            return dashboard_id

        row_id = f"ROW-ASSISTANT-{chart_id}"
        chart_node_id = f"CHART-ASSISTANT-{chart_id}"
        if row_id in position_json or chart_node_id in position_json:
            raise SupersetToolError("Bố cục dashboard đã chứa ID chart trùng lặp.")
        grid["children"].append(row_id)
        position_json[row_id] = {
            "type": "ROW",
            "id": row_id,
            "meta": {"background": "BACKGROUND_TRANSPARENT"},
            "children": [chart_node_id],
        }
        position_json[chart_node_id] = {
            "type": "CHART",
            "id": chart_node_id,
            "meta": {
                "chartId": chart_id,
                "sliceName": chart_name,
                "width": 12,
                "height": 45,
            },
        }
        self._request(
            "PUT",
            f"/api/v1/dashboard/{dashboard_id}",
            {
                "dashboard_title": dashboard.get("dashboard_title"),
                "position_json": json.dumps(position_json),
                "json_metadata": dashboard.get("json_metadata") or "{}",
                "published": bool(dashboard.get("published")),
                "slug": dashboard.get("slug"),
            },
            csrf=True,
        )
        return dashboard_id

    def _configured_dashboard_id(self, dashboard_key):
        if dashboard_key not in settings.SUPERSET_EMBEDDED_DASHBOARDS:
            raise SupersetToolError("Trang dashboard không hợp lệ.")
        if not settings.SUPERSET_EMBEDDED_DASHBOARDS.get(dashboard_key):
            raise SupersetToolError(
                "Dashboard của trang này chưa được cấu hình nhúng trong ứng dụng."
            )
        try:
            dashboard_id = int(settings.SUPERSET_DASHBOARD_IDS[dashboard_key])
        except (KeyError, TypeError, ValueError) as exc:
            raise SupersetToolError(
                "Thiếu ID số của dashboard Superset tương ứng với trang."
            ) from exc
        if dashboard_id < 1:
            raise SupersetToolError("ID dashboard Superset phải là số nguyên dương.")
        return dashboard_id

    def create_dashboard(self, dashboard_title):
        dashboard_title = dashboard_title.strip()
        if not dashboard_title or len(dashboard_title) > 200:
            raise SupersetToolError("Tên dashboard phải có từ 1 đến 200 ký tự.")
        response = self._request(
            "POST",
            "/api/v1/dashboard/",
            {
                "dashboard_title": dashboard_title,
                "published": False,
                "json_metadata": "{}",
                "position_json": "{}",
            },
            csrf=True,
        )
        dashboard = _resource(response)
        return {
            "id": dashboard.get("id"),
            "title": dashboard.get("dashboard_title", dashboard_title),
            "url": f"{settings.SUPERSET_URL.rstrip('/')}/superset/dashboard/{dashboard.get('id')}/",
        }


def call_tool(name, arguments, dashboard_key=None):
    if not isinstance(arguments, dict):
        raise SupersetToolError("Tham số công cụ phải là một đối tượng JSON.")
    if name not in {tool["name"] for tool in TOOL_DEFINITIONS}:
        raise SupersetToolError(f"Không tìm thấy công cụ MCP '{name}'.")
    if name == "list_datasets":
        search = arguments.get("search", "")
        if not isinstance(search, str):
            raise SupersetToolError("Từ khóa tìm kiếm phải là văn bản.")
        try:
            limit = int(arguments.get("limit", 20))
        except (TypeError, ValueError) as exc:
            raise SupersetToolError("limit phải là số nguyên từ 1 đến 50.") from exc
        return SupersetClient().list_datasets(search=search, limit=limit)
    if name == "get_dataset":
        return SupersetClient().get_dataset(arguments.get("dataset_id"))
    if name == "create_chart":
        text_arguments = (
            "chart_name", "viz_type", "groupby_column", "metric_column"
        )
        if any(not isinstance(arguments.get(key), str) for key in text_arguments):
            raise SupersetToolError("Các trường mô tả biểu đồ phải là văn bản.")
        aggregate = arguments.get("aggregate", "SUM")
        if not isinstance(aggregate, str):
            raise SupersetToolError("Phép tổng hợp phải là văn bản.")
        filter_column = arguments.get("filter_column", "")
        filter_value = arguments.get("filter_value", "")
        if not isinstance(filter_column, str) or not isinstance(filter_value, str):
            raise SupersetToolError("Thông tin lọc phải là văn bản.")
        page_key = dashboard_key or arguments.get("dashboard_key")
        if page_key not in {"learning", "quality", "careers"}:
            raise SupersetToolError(
                "Cần chỉ định trang dashboard để hiển thị biểu đồ."
            )
        return SupersetClient().create_chart(
            dataset_id=_dataset_id(arguments.get("dataset_id")),
            chart_name=arguments["chart_name"],
            viz_type=arguments["viz_type"],
            groupby_column=arguments["groupby_column"],
            metric_column=arguments["metric_column"],
            aggregate=aggregate,
            filter_column=filter_column,
            filter_value=filter_value,
            dashboard_key=page_key,
        )
    if name == "create_dashboard":
        title = arguments.get("dashboard_title", "")
        if not isinstance(title, str):
            raise SupersetToolError("Tên dashboard phải là văn bản.")
        return SupersetClient().create_dashboard(title)
    raise SupersetToolError("Công cụ MCP chưa được triển khai.")


def _dataset_id(value):
    if isinstance(value, bool):
        raise SupersetToolError("dataset_id phải là số nguyên dương.")
    try:
        dataset_id = int(value)
    except (TypeError, ValueError) as exc:
        raise SupersetToolError("dataset_id phải là số nguyên dương.") from exc
    if dataset_id < 1:
        raise SupersetToolError("dataset_id phải là số nguyên dương.")
    return dataset_id
