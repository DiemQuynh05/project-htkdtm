import os
import json
import re

from django.test import TestCase
from django.test import override_settings
from django.test import RequestFactory
from unittest.mock import call, patch

from django.contrib.auth import get_user_model
from django.urls import reverse
from dashboard.views import dashboard


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    }
)
class HomeDashboardTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="dashboard-user",
            password="test-password",
        )

    @patch("dashboard.views.connection.cursor")
    def test_homepage_uses_warehouse_kpis_and_chart_data(self, cursor_factory):
        cursor = cursor_factory.return_value.__enter__.return_value
        cursor.fetchone.side_effect = [
            (3000, 3000, 1774, 59.13),
            (541,),
        ]
        cursor.fetchall.side_effect = [
            [
                ("HK 2026 - B", 1550, 918, 59.23),
                ("HK 2026 - J", 1450, 856, 59.03),
            ],
            [("AAA", 777, 479, 61.64), ("BBB", 760, 446, 58.68)],
        ]

        request = RequestFactory().get(reverse("dashboard"))
        request.user = self.user
        response = dashboard(request)

        self.assertEqual(response.status_code, 200)
        rendered = response.content.decode()
        self.assertIn('class="home-metric-value">3000</strong>', rendered)
        self.assertIn('class="home-metric-value">59,1%</strong>', rendered)
        self.assertIn('class="home-metric-value">541</strong>', rendered)
        self.assertIn('class="home-metric-value">2</strong>', rendered)
        self.assertIn("18,0% tổng số học viên", rendered)
        self.assertIn("HK 2026 - J", rendered)
        self.assertIn("-0,2 điểm % so với kỳ trước", rendered)
        self.assertIn("61,6%", rendered)
        self.assertIn('style="width: 61.64%"', rendered)
        for script_id, expected_data in (
            (
                "completion-chart-data",
                {
                    "labels": ["HK 2026 - B", "HK 2026 - J"],
                    "values": [59.23, 59.03],
                },
            ),
            (
                "course-completion-data",
                {
                    "labels": ["AAA", "BBB"],
                    "values": [479, 446],
                },
            ),
        ):
            json_script = re.search(
                rf'<script id="{script_id}" type="application/json">(.*?)</script>',
                rendered,
            )
            self.assertIsNotNone(json_script)
            self.assertEqual(json.loads(json_script.group(1)), expected_data)

        self.assertIn("3000 lượt đăng ký học tập", rendered)
        self.assertIn("1774 lượt hoàn thành", rendered)

        # Số học viên nguy cơ cao lấy theo dự báo ML, không theo risk_level gán từ final_result
        executed_sql = [c.args[0] for c in cursor.execute.call_args_list]
        high_risk_sql = executed_sql[1]
        self.assertIn("dw.v_bi_high_risk_students", high_risk_sql)
        self.assertIn("risk_level = 'High'", high_risk_sql)
        self.assertNotIn("f.risk_level", high_risk_sql)


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    }
)
class MLRiskDashboardTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            username="ml-dashboard-user",
            password="test-password",
        )
        self.client.force_login(user)

    def test_ml_dashboard_displays_only_the_prediction_list(self):
        response = self.client.get(reverse("ml_risk"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Dự báo theo học viên")
        self.assertContains(response, reverse("api_risk_predictions"))
        self.assertContains(response, "ml_risk.js")
        self.assertContains(response, "Xác suất không hoàn thành")
        self.assertNotContains(response, "MACHINE LEARNING")
        self.assertNotContains(response, "Phân bố mức độ rủi ro")
        self.assertNotContains(response, "Hiệu quả theo mốc dữ liệu")
        self.assertNotContains(response, "THÔNG TIN HUẤN LUYỆN")
        self.assertNotContains(response, "GIẢI THÍCH MÔ HÌNH")
        self.assertNotContains(response, "LỰA CHỌN MÔ HÌNH")
        self.assertNotContains(response, "Độ chính xác trên tập kiểm thử")

    def test_ml_dashboard_has_reasons_and_model_quality_panels(self):
        response = self.client.get(reverse("ml_risk"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse("api_risk_model_report"))
        self.assertContains(response, "CHẤT LƯỢNG MÔ HÌNH")
        self.assertContains(response, "Vì sao học viên bị cảnh báo?")
        self.assertContains(response, "không phải quan hệ nhân quả")
        self.assertContains(response, "ml_risk.css")
        self.assertContains(response, "ml-reason-filter")

    def test_model_report_includes_real_oulad_results(self):
        import tempfile

        with tempfile.TemporaryDirectory() as directory:
            report_path = os.path.join(directory, "report.json")
            real_path = os.path.join(directory, "real.json")
            with open(report_path, "w", encoding="utf-8") as f:
                json.dump({"test_metrics": {"f1": 0.98}}, f)
            with patch("dashboard.views.RISK_MODEL_REPORT", report_path), \
                    patch("dashboard.views.RISK_REAL_OULAD_REPORT", real_path):
                missing = self.client.get(reverse("api_risk_model_report")).json()
                with open(real_path, "w", encoding="utf-8") as f:
                    json.dump({"dataset": "OULAD", "results": [
                        {"cutoff_day": 90, "n_scope": 10, "final_test_metrics": {"f1": 0.71},
                         "model_comparison": [{"model": "x"}]}]}, f)
                data = self.client.get(reverse("api_risk_model_report")).json()

        self.assertIsNone(missing["real_oulad"])
        self.assertEqual(data["test_metrics"]["f1"], 0.98)
        self.assertEqual(data["real_oulad"]["dataset"], "OULAD")
        result = data["real_oulad"]["results"][0]
        self.assertEqual(result["final_test_metrics"]["f1"], 0.71)
        self.assertNotIn("model_comparison", result)

    def test_ml_dashboard_has_validation_tabs(self):
        response = self.client.get(reverse("ml_risk"))
        self.assertContains(response, "KIỂM CHỨNG MÔ HÌNH")
        self.assertContains(response, "Dữ liệu thật (OULAD gốc)")
        self.assertContains(response, 'data-panel="features"')

    def test_skill_gap_details_api_returns_trends_and_warnings(self):
        response = self.client.get(reverse("api_skill_gap_details"))
        self.assertEqual(response.status_code, 200)
        data = response.json()
        for key in ("monthly", "by_industry", "global_trends", "warnings", "survey_scope"):
            self.assertIn(key, data)
        if data["monthly"]:
            self.assertEqual(set(data["monthly"][0]), {"skill", "month", "frequency", "jobs_in_month", "share"})

    def test_skill_gap_page_loads_insights(self):
        response = self.client.get(reverse("skill_gap"))
        self.assertContains(response, reverse("api_skill_gap_details"))
        self.assertContains(response, "skill_gap_insights.js")
        self.assertContains(response, "Nhu cầu kỹ năng theo tháng")

    def _write_risk_files(self, directory, with_explanations=True):
        import pandas as pd

        pred = pd.DataFrame({
            "code_module": ["AAA", "AAA", "BBB"],
            "code_presentation": ["2026J"] * 3,
            "id_student": [1, 2, 3],
            "predicted_risk_level": ["High", "Low", "Medium"],
            "risk_probability": [0.9, 0.1, 0.4],
        })
        pred_path = os.path.join(directory, "pred.csv")
        pred.to_csv(pred_path, index=False)
        expl_path = os.path.join(directory, "expl.csv")
        if with_explanations:
            pd.DataFrame({
                "code_module": ["AAA", "BBB"],
                "code_presentation": ["2026J", "2026J"],
                "id_student": [1, 3],
                "risk_probability_check": [0.9, 0.4],
                "reason_1": ["low_scores", "few_submissions"],
                "reason_1_label": ["Điểm bài đánh giá thấp", "Nộp ít bài đánh giá"],
                "reason_1_detail": ["Điểm TB 40/100", "Nộp 1/4 bài"],
                "reason_1_contribution": [0.8, 0.3],
                "suggested_action": ["Phụ đạo", "Nhắc nộp bài"],
            }).to_csv(expl_path, index=False)
        return pred_path, expl_path

    def test_risk_predictions_api_merges_explanations(self):
        import tempfile

        with tempfile.TemporaryDirectory() as directory:
            pred_path, expl_path = self._write_risk_files(directory)
            with patch("dashboard.views.RISK_PREDICTIONS_CSV", pred_path), \
                    patch("dashboard.views.RISK_EXPLANATIONS_CSV", expl_path):
                data = self.client.get(reverse("api_risk_predictions")).json()

        self.assertEqual(data["total"], 3)
        by_id = {row["id_student"]: row for row in data["results"]}
        self.assertEqual(by_id[1]["reason_1_label"], "Điểm bài đánh giá thấp")
        self.assertEqual(by_id[3]["suggested_action"], "Nhắc nộp bài")
        self.assertIsNone(by_id[2]["reason_1_label"])
        self.assertNotIn("risk_probability_check", by_id[1])
        self.assertEqual([row["id_student"] for row in data["results"]], [1, 3, 2])

    def test_risk_predictions_api_works_without_explanations(self):
        import tempfile

        with tempfile.TemporaryDirectory() as directory:
            pred_path, _ = self._write_risk_files(directory, with_explanations=False)
            missing = os.path.join(directory, "missing.csv")
            with patch("dashboard.views.RISK_PREDICTIONS_CSV", pred_path), \
                    patch("dashboard.views.RISK_EXPLANATIONS_CSV", missing):
                data = self.client.get(reverse("api_risk_predictions") + "?level=High").json()

        self.assertEqual(data["total"], 1)
        self.assertNotIn("reason_1_label", data["results"][0])


@override_settings(
    SUPERSET_EMBEDDED_DASHBOARDS={"learning": "embedded-dashboard-id"},
    SUPERSET_USERNAME="superset-user",
    SUPERSET_PASSWORD="superset-password",
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    },
)
class SupersetGuestTokenTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username="learner",
            password="test-password",
            first_name="Test",
        )
        self.client.force_login(self.user)

    def test_embedded_dashboard_hides_the_empty_native_filter_sidebar(self):
        response = self.client.get(reverse("learning"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "filters: { visible: false }")

    @patch("dashboard.views._post_superset_json")
    def test_guest_token_is_scoped_to_the_requested_dashboard(self, post_superset):
        post_superset.side_effect = [
            {"access_token": "superset-access-token"},
            {"token": "short-lived-guest-token"},
        ]

        response = self.client.post(
            reverse("superset_guest_token", args=["learning"]),
            data="{}",
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"token": "short-lived-guest-token"})
        self.assertEqual(response["Cache-Control"], "no-store")
        self.assertEqual(
            post_superset.call_args_list,
            [
                call("/api/v1/security/login", {
                    "username": "superset-user",
                    "password": "superset-password",
                    "provider": "db",
                    "refresh": True,
                }),
                call("/api/v1/security/guest_token/", {
                    "user": {
                        "username": "learner",
                        "first_name": "Test",
                        "last_name": "",
                    },
                    "resources": [{"type": "dashboard", "id": "embedded-dashboard-id"}],
                    "rls": [],
                }, bearer_token="superset-access-token"),
            ],
        )

    def test_unknown_or_unconfigured_dashboard_is_rejected(self):
        response = self.client.post(
            reverse("superset_guest_token", args=["unknown"]),
            data="{}",
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 503)
        self.assertIn("chưa được cấu hình", response.json()["error"])


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    },
)
class MCPAssistantTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            username="mcp-user",
            password="test-password",
        )
        self.client.force_login(user)

    def test_chat_assistant_is_available_on_all_three_analysis_pages(self):
        for page_name, dashboard_key in (
            ("learning", "learning"),
            ("quality", "quality"),
            ("careers", "careers"),
        ):
            with self.subTest(page=page_name):
                response = self.client.get(reverse(page_name))
                self.assertEqual(response.status_code, 200)
                self.assertContains(response, 'class="assistant-panel"')
                self.assertContains(response, f'data-dashboard-key="{dashboard_key}"')
                self.assertContains(response, "assistant.js")
                self.assertContains(response, 'class="assistant-form" novalidate')
                self.assertContains(response, "assistant-suggestion")
                self.assertNotRegex(
                    response.content.decode(),
                    r'<textarea id="assistant-prompt"[^>]*\brequired\b',
                )

    def test_mcp_endpoint_lists_superset_tools(self):
        response = self.client.post(
            reverse("api_mcp"),
            data=json.dumps({
                "jsonrpc": "2.0",
                "id": 1,
                "method": "tools/list",
            }),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["jsonrpc"], "2.0")
        self.assertEqual(
            {tool["name"] for tool in response.json()["result"]["tools"]},
            {"list_datasets", "get_dataset", "create_chart", "create_dashboard"},
        )

    @override_settings(AI_API_KEY="")
    def test_chat_reports_missing_ai_configuration(self):
        response = self.client.post(
            reverse("api_assistant_chat"),
            data=json.dumps({
                "prompt": "Tìm dataset việc làm",
                "dashboard_key": "careers",
            }),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 503)
        self.assertIn("AI_API_KEY", response.json()["error"])

    @override_settings(AI_API_KEY="test-key")
    @patch("dashboard.superset_mcp.SupersetClient")
    @patch("dashboard.mcp_views._request_ai")
    def test_chat_uses_mcp_tools_before_answering(self, request_ai, superset_client):
        request_ai.side_effect = [
            {
                "role": "assistant",
                "tool_calls": [{
                    "id": "tool-call-1",
                    "function": {"name": "list_datasets", "arguments": "{}"},
                }],
            },
            {"role": "assistant", "content": "Đã tìm thấy dataset việc làm."},
        ]
        superset_client.return_value.list_datasets.return_value = [
            {"id": 7, "name": "job_trends", "schema": "dw", "database": "Training DW"}
        ]

        response = self.client.post(
            reverse("api_assistant_chat"),
            data=json.dumps({
                "prompt": "Tìm dataset việc làm",
                "dashboard_key": "careers",
            }),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["reply"], "Đã tìm thấy dataset việc làm.")
        self.assertEqual(response.json()["tool_calls"], [
            {"name": "list_datasets", "is_error": False}
        ])
        superset_client.return_value.list_datasets.assert_called_once_with(
            search="", limit=20
        )

    @override_settings(AI_API_KEY="test-key")
    def test_chat_allows_eight_tool_rounds_and_then_returns_the_answer(self):
        from dashboard.mcp_views import MAX_TOOL_ROUNDS

        tool_responses = [
            {
                "role": "assistant",
                "tool_calls": [{
                    "id": f"tool-call-{index}",
                    "function": {"name": "list_datasets", "arguments": "{}"},
                }],
            }
            for index in range(MAX_TOOL_ROUNDS)
        ]
        with patch("dashboard.mcp_views.call_tool", return_value=[]), \
                patch(
                    "dashboard.mcp_views._request_ai",
                    side_effect=tool_responses + [
                        {"role": "assistant", "content": "Không có dữ liệu theo tháng."}
                    ],
                ) as request_ai:
            response = self.client.post(
                reverse("api_assistant_chat"),
                data=json.dumps({
                    "prompt": "Tạo biểu đồ đăng ký theo tháng",
                    "dashboard_key": "learning",
                }),
                content_type="application/json",
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["reply"],
            "Không có dữ liệu theo tháng.",
        )
        self.assertEqual(request_ai.call_count, MAX_TOOL_ROUNDS + 1)
        self.assertEqual(
            request_ai.call_args_list[-1].kwargs,
            {"allow_tools": False},
        )

    @override_settings(AI_API_KEY="test-key")
    def test_chat_marks_created_charts_for_inline_dashboard_refresh(self):
        tool_request = {
            "role": "assistant",
            "tool_calls": [{
                "id": "chart-call",
                "function": {
                    "name": "create_chart",
                    "arguments": json.dumps({
                        "dataset_id": 8,
                        "chart_name": "Học viên theo học kỳ",
                        "viz_type": "echarts_timeseries_bar",
                        "groupby_column": "semester_label",
                        "metric_column": "student_count",
                        "dashboard_key": "learning",
                    }),
                },
            }],
        }
        with patch(
            "dashboard.mcp_views.call_tool",
            return_value={
                "id": 41,
                "name": "Học viên theo học kỳ",
                "dashboard_key": "learning",
                "inline": True,
            },
        ) as call_tool, patch(
            "dashboard.mcp_views._request_ai",
            side_effect=[
                tool_request,
                {"role": "assistant", "content": "Đã thêm biểu đồ."},
            ],
        ):
            response = self.client.post(
                reverse("api_assistant_chat"),
                data=json.dumps({
                    "prompt": "Tạo biểu đồ số lượng học viên theo học kỳ",
                    "dashboard_key": "learning",
                }),
                content_type="application/json",
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json()["tool_calls"][0]["inline_dashboard_key"],
            "learning",
        )
        self.assertEqual(
            call_tool.call_args.kwargs["dashboard_key"],
            "learning",
        )

    @override_settings(
        SUPERSET_USERNAME="superset-user",
        SUPERSET_PASSWORD="superset-password",
        SUPERSET_URL="http://superset.test",
    )
    @patch("dashboard.superset_mcp.SupersetClient._request")
    def test_create_chart_uses_columns_from_the_selected_dataset(self, request_superset):
        from dashboard.superset_mcp import SupersetClient

        request_superset.side_effect = [
            {"result": {
                "columns": [
                    {"column_name": "month", "type": "STRING"},
                    {"column_name": "revenue", "type": "DOUBLE"},
                ],
            }},
            {"result": {"id": 41, "slice_name": "Doanh thu theo tháng"}},
        ]

        result = SupersetClient().create_chart(
            dataset_id=7,
            chart_name="Doanh thu theo tháng",
            viz_type="echarts_timeseries_bar",
            groupby_column="month",
            metric_column="revenue",
            aggregate="SUM",
            filter_column="month",
            filter_value="October",
        )

        self.assertEqual(result["id"], 41)
        self.assertEqual(
            result["url"],
            "http://superset.test/explore/?slice_id=41",
        )
        post_call = request_superset.call_args_list[1]
        self.assertEqual(post_call.args[:2], ("POST", "/api/v1/chart/"))
        params = json.loads(post_call.args[2]["params"])
        self.assertEqual(params["x_axis"], "month")
        self.assertEqual(params["metrics"][0]["column"]["column_name"], "revenue")
        self.assertEqual(params["adhoc_filters"][0]["comparator"], "October")

    @override_settings(
        SUPERSET_USERNAME="superset-user",
        SUPERSET_PASSWORD="superset-password",
    )
    @patch("dashboard.superset_mcp.SupersetClient._request")
    def test_create_chart_rejects_columns_not_in_the_dataset(self, request_superset):
        from dashboard.superset_mcp import SupersetClient, SupersetToolError

        request_superset.return_value = {"result": {"columns": [
            {"column_name": "month", "type": "STRING"},
            {"column_name": "revenue", "type": "DOUBLE"},
        ]}}

        with self.assertRaisesMessage(SupersetToolError, "không tồn tại"):
            SupersetClient().create_chart(
                dataset_id=7,
                chart_name="Doanh thu",
                viz_type="echarts_timeseries_bar",
                groupby_column="month",
                metric_column="missing_metric",
                aggregate="SUM",
            )
        request_superset.assert_called_once()

    @override_settings(
        SUPERSET_USERNAME="superset-user",
        SUPERSET_PASSWORD="superset-password",
    )
    @patch("dashboard.superset_mcp.SupersetClient._request")
    def test_create_chart_rejects_unsupported_superset_visualization(
        self, request_superset
    ):
        from dashboard.superset_mcp import SupersetClient, SupersetToolError

        request_superset.return_value = {"result": {"columns": [
            {"column_name": "semester_label", "type": "VARCHAR"},
            {"column_name": "student_count", "type": "BIGINT"},
        ]}}

        with self.assertRaisesMessage(SupersetToolError, "không được hỗ trợ"):
            SupersetClient().create_chart(
                dataset_id=8,
                chart_name="Học viên theo học kỳ",
                viz_type="echarts_bar",
                groupby_column="semester_label",
                metric_column="student_count",
                aggregate="SUM",
            )

        request_superset.assert_called_once()

    @override_settings(
        SUPERSET_USERNAME="superset-user",
        SUPERSET_PASSWORD="superset-password",
        SUPERSET_EMBEDDED_DASHBOARDS={"learning": "embed-id"},
        SUPERSET_DASHBOARD_IDS={"learning": "1"},
    )
    @patch("dashboard.superset_mcp.SupersetClient._request")
    def test_create_chart_links_chart_to_dashboard_before_adding_layout(
        self, request_superset
    ):
        from dashboard.superset_mcp import SupersetClient

        request_superset.side_effect = [
            {"result": {"columns": [
                {"column_name": "semester_label", "type": "VARCHAR"},
                {"column_name": "student_count", "type": "BIGINT"},
            ]}},
            {"result": {"id": 41, "slice_name": "Học viên theo học kỳ"}},
            {"result": {
                "id": 1,
                "dashboard_title": "Dashboard học tập",
                "charts": [],
                "position_json": json.dumps({
                    "ROOT_ID": {"type": "ROOT", "id": "ROOT_ID", "children": ["GRID_ID"]},
                    "GRID_ID": {"type": "GRID", "id": "GRID_ID", "children": []},
                }),
                "json_metadata": "{}",
                "published": False,
                "slug": "hoc-tap",
            }},
            {"result": {"id": 1}},
        ]

        result = SupersetClient().create_chart(
            dataset_id=8,
            chart_name="Học viên theo học kỳ",
            viz_type="echarts_timeseries_bar",
            groupby_column="semester_label",
            metric_column="student_count",
            aggregate="SUM",
            dashboard_key="learning",
        )

        self.assertTrue(result["inline"])
        chart_payload = request_superset.call_args_list[1].args[2]
        self.assertEqual(chart_payload["dashboards"], [1])

    @override_settings(
        SUPERSET_USERNAME="superset-user",
        SUPERSET_PASSWORD="superset-password",
    )
    @patch("dashboard.superset_mcp.SupersetClient._request")
    def test_dataset_schema_exposes_its_time_granularity(self, request_superset):
        from dashboard.superset_mcp import SupersetClient

        request_superset.return_value = {"result": {
            "table_name": "v_bi_learning_outcomes_by_course",
            "description": "Thống kê theo học kỳ",
            "main_dttm_col": None,
            "columns": [
                {"column_name": "semester_label", "type": "VARCHAR"},
                {"column_name": "student_count", "type": "BIGINT"},
            ],
        }}

        dataset = SupersetClient().get_dataset(8)

        self.assertEqual(dataset["description"], "Thống kê theo học kỳ")
        self.assertIsNone(dataset["time_column"])
        self.assertEqual(dataset["columns"][0]["name"], "semester_label")

    @override_settings(
        SUPERSET_EMBEDDED_DASHBOARDS={"learning": "embed-id"},
        SUPERSET_DASHBOARD_IDS={"learning": "1"},
    )
    @patch("dashboard.superset_mcp.SupersetClient._request")
    def test_created_chart_is_added_to_the_page_dashboard(self, request_superset):
        from dashboard.superset_mcp import SupersetClient

        request_superset.side_effect = [
            {"result": {
                "id": 1,
                "dashboard_title": "Dashboard 1: Quản lý học vụ",
                "position_json": json.dumps({
                    "ROOT_ID": {"type": "ROOT", "id": "ROOT_ID", "children": ["GRID_ID"]},
                    "GRID_ID": {"type": "GRID", "id": "GRID_ID", "children": ["ROW-OLD"]},
                    "ROW-OLD": {"type": "ROW", "id": "ROW-OLD", "children": []},
                }),
                "json_metadata": "{}",
                "published": False,
                "slug": "quan-ly-hoc-vu",
            }},
            {"result": {"id": 1}},
        ]

        dashboard_id = SupersetClient().add_chart_to_dashboard(
            "learning", 41, "Học viên theo học kỳ"
        )

        self.assertEqual(dashboard_id, 1)
        update_call = request_superset.call_args_list[1]
        self.assertEqual(
            update_call.args[:2],
            ("PUT", "/api/v1/dashboard/1"),
        )
        self.assertTrue(update_call.kwargs["csrf"])
        updated_layout = json.loads(update_call.args[2]["position_json"])
        self.assertIn("ROW-ASSISTANT-41", updated_layout["GRID_ID"]["children"])
        self.assertEqual(
            updated_layout["CHART-ASSISTANT-41"]["meta"]["chartId"],
            41,
        )
