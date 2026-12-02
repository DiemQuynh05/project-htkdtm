from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    }
)
class SkillGapDashboardTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            username="skill-gap-user",
            password="test-password",
        )
        self.client.force_login(user)

    def test_skill_gap_page_loads_dashboard_and_analysis_assets(self):
        response = self.client.get(reverse("skill_gap"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse("api_skill_gap"))
        self.assertContains(response, "skill_gap.js")
        self.assertContains(response, "Kỹ năng cần quan tâm")
        self.assertContains(response, "Phân tích kỹ năng & khuyến nghị")
        self.assertNotContains(response, "Lưu ý về phạm vi dữ liệu")
        self.assertNotContains(response, "Nội dung phân tích của trang này đang được xây dựng.")

    def test_skill_gap_api_returns_analysis_and_supports_case_filter(self):
        response = self.client.get(reverse("api_skill_gap"), {"limit": 500})

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertGreater(data["total"], 0)
        self.assertIn("case_counts", data["summary"])
        self.assertIn("skill", data["results"][0])

        case = data["results"][0]["case"]
        filtered = self.client.get(reverse("api_skill_gap"), {"case": case})
        self.assertEqual(filtered.status_code, 200)
        self.assertTrue(all(result["case"] == case for result in filtered.json()["results"]))
