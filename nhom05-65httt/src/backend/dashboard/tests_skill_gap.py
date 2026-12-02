import json

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from dashboard.models import TrainingProgramReview
from dashboard.training_recommendations import _score_components, build_training_recommendations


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


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    }
)
class TrainingRecommendationDashboardTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            username="recommendations-user",
            password="test-password",
        )
        self.client.force_login(user)

    def test_recommendations_page_loads_analysis_and_proposal_sections(self):
        response = self.client.get(reverse("recommendations"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, reverse("api_training_recommendations"))
        self.assertContains(response, "recommendations.js")
        self.assertContains(response, "Công thức 5 tiêu chí theo tài liệu")
        self.assertContains(response, "Danh sách đề xuất")
        self.assertNotContains(response, 'id="tr-sample-context"')
        self.assertNotContains(response, "Nội dung phân tích của trang này đang được xây dựng.")

    def test_analysis_api_returns_charts_scored_proposals_and_scope(self):
        response = self.client.get(reverse("api_training_recommendations"))

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["overview"]["job_count"], 1762)
        self.assertEqual(payload["overview"]["identified_skill_count"], 42)
        self.assertEqual(payload["overview"]["surveyed_program_count"], 1)
        self.assertEqual(payload["overview"]["surveyed_course_count"], 18)
        self.assertGreater(payload["overview"]["gap_skill_count"], 0)
        self.assertEqual(payload["overview"]["proposed_program_count"], len(payload["programs"]))
        self.assertLessEqual(len(payload["charts"]["global_top10"]), 10)
        self.assertLessEqual(len(payload["charts"]["vietnam_top10"]), 10)
        self.assertIn("course_share_pct", payload["charts"]["demand_vs_coverage"][0])
        self.assertTrue(payload["data_scope"]["curriculum_is_sample"])
        self.assertTrue(all(program["priority_components"]["feasibility"] is None for program in payload["programs"]))
        self.assertIn("không phải điểm ưu tiên chương trình đầy đủ", payload["methodology"]["score_note"])

    def test_reviewer_can_persist_a_program_decision(self):
        proposals = self.client.get(reverse("api_training_recommendations")).json()["programs"]
        program_key = proposals[0]["id"]
        response = self.client.post(
            reverse("api_training_program_review", args=[program_key]),
            data=json.dumps({"status": "in_review", "note": "Cần rà soát thêm năng lực giảng viên."}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        review = TrainingProgramReview.objects.get(program_key=program_key)
        self.assertEqual(review.status, TrainingProgramReview.Status.IN_REVIEW)
        self.assertEqual(review.review_note, "Cần rà soát thêm năng lực giảng viên.")
        refreshed = self.client.get(reverse("api_training_recommendations")).json()
        refreshed_program = next(program for program in refreshed["programs"] if program["id"] == program_key)
        self.assertEqual(refreshed_program["review"]["status"], "in_review")
        self.assertEqual(refreshed_program["review"]["note"], review.review_note)

    def test_invalid_review_status_is_rejected(self):
        response = self.client.post(
            reverse("api_training_program_review", args=["cloud-platform"]),
            data=json.dumps({"status": "auto_approved"}),
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 400)
        self.assertFalse(TrainingProgramReview.objects.exists())


class TrainingRecommendationScoringTests(TestCase):
    def test_weighted_score_uses_only_observed_components_and_excludes_feasibility(self):
        import pandas as pd

        result = _score_components(pd.DataFrame([{
            "global_score": 0.8,
            "share": 0.2,
            "max_depth": 1,
            "global_direction": "Increasing",
        }]), max_job_share=0.4)

        self.assertEqual(result["components"]["global_trend"], 80.0)
        self.assertEqual(result["components"]["local_demand"], 50.0)
        self.assertEqual(result["components"]["future_potential"], 100.0)
        self.assertIsNone(result["components"]["feasibility"])
        self.assertEqual(result["available_weight_pct"], 90.0)
        self.assertEqual(result["provisional_score"], 71.3)

    def test_proposal_generation_is_grounded_in_actionable_skill_gap_records(self):
        from pathlib import Path

        data_dir = Path(__file__).resolve().parents[3] / "data" / "processed" / "skill_gap"
        payload = build_training_recommendations(str(data_dir))
        program_names = {program["name"] for program in payload["programs"]}

        self.assertEqual(len(payload["programs"]), 3)
        self.assertTrue(all(program["focus_skills"] for program in payload["programs"]))
        self.assertIn("Trí tuệ nhân tạo, Khoa học dữ liệu & MLOps", program_names)
