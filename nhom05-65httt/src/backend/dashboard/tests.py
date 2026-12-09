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
