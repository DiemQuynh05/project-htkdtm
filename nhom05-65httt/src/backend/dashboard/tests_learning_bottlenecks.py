import json
from io import BytesIO
from urllib.error import HTTPError
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings
from django.urls import reverse

from dashboard.mcp_views import AIServiceError, _request_ai
from dashboard.learning_bottlenecks import (
    BottleneckAnalysisError,
    _classify_reviews,
    analyze_learning_bottlenecks,
)


@override_settings(
    STORAGES={
        "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
        "staticfiles": {
            "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
        },
    }
)
class LearningBottleneckPageTests(TestCase):
    def setUp(self):
        user = get_user_model().objects.create_user(
            username="bottleneck-user",
            password="test-password",
        )
        self.client.force_login(user)

    def test_bottleneck_section_is_only_on_learning_analysis_page(self):
        learning = self.client.get(reverse("learning"))
        quality = self.client.get(reverse("quality"))

        self.assertEqual(learning.status_code, 200)
        self.assertContains(learning, "Điểm nghẽn chất lượng bài giảng")
        self.assertContains(learning, "Điểm nghẽn từ phản hồi")
        self.assertContains(learning, "Điểm nghẽn từ kết quả học tập")
        self.assertNotContains(quality, "learning-bottlenecks-panel")

    @override_settings(AI_API_KEY="")
    @patch("dashboard.views.analyze_learning_bottlenecks")
    def test_analysis_endpoint_requires_ai_configuration(self, analyze):
        response = self.client.post(
            reverse("api_learning_bottlenecks"),
            data="{}",
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 503)
        self.assertIn("AI_API_KEY", response.json()["error"])
        analyze.assert_not_called()

    @override_settings(AI_API_KEY="test-key")
    @patch("dashboard.views.analyze_learning_bottlenecks")
    def test_analysis_endpoint_returns_separate_feedback_and_score_results(self, analyze):
        expected = {
            "feedback": {"sample_size": 1, "topics": []},
            "learning_outcomes": {"minimum_submissions": 5, "results": []},
        }
        analyze.return_value = expected

        response = self.client.post(
            reverse("api_learning_bottlenecks"),
            data="{}",
            content_type="application/json",
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), expected)


class LearningBottleneckAnalysisTests(TestCase):
    @override_settings(
        AI_API_KEY="test-key",
        AI_API_BASE_URL="https://ai.example.test/v1",
        AI_MODEL="test-model",
    )
    @patch(
        "dashboard.mcp_views.urlopen",
        side_effect=HTTPError(
            "https://ai.example.test/v1/chat/completions",
            503,
            "Service Unavailable",
            {},
            BytesIO(b'{"error":{"message":"The model is overloaded. Please try again later."}}'),
        ),
    )
    def test_provider_http_503_includes_provider_reason(self, urlopen):
        with self.assertRaises(AIServiceError) as error:
            _request_ai([{"role": "user", "content": "test"}], allow_tools=False)

        self.assertIn("HTTP 503", str(error.exception))
        self.assertIn("The model is overloaded", str(error.exception))

    @patch("dashboard.learning_bottlenecks._request_ai")
    @patch("dashboard.learning_bottlenecks.connection.cursor")
    def test_llm_topics_are_aggregated_and_contact_details_are_redacted(
        self,
        cursor_factory,
        request_ai,
    ):
        cursor = cursor_factory.return_value.__enter__.return_value
        cursor.fetchall.side_effect = [
            [
                (
                    "Khóa học A",
                    2.5,
                    "Tốc độ giảng nhanh, liên hệ me@example.com hoặc https://example.com",
                ),
                ("Khóa học A", 3.0, "Khó theo kịp nội dung bài giảng."),
            ],
            [("AAA", "TMA", 20, 12, 60.0)],
        ]
        request_ai.return_value = {
            "content": json.dumps({
                "classifications": [
                    {"review_index": 0, "topic_codes": ["teaching_pace"]},
                    {"review_index": 1, "topic_codes": ["content_difficulty"]},
                ],
            })
        }

        result = analyze_learning_bottlenecks()

        self.assertEqual(result["feedback"]["sample_size"], 2)
        self.assertEqual(
            [topic["code"] for topic in result["feedback"]["topics"]],
            ["teaching_pace", "content_difficulty"],
        )
        self.assertEqual(result["feedback"]["topics"][0]["review_count"], 1)
        self.assertIn("[email]", result["feedback"]["topics"][0]["evidence"][0])
        self.assertIn("[link]", result["feedback"]["topics"][0]["evidence"][0])
        self.assertEqual(result["learning_outcomes"]["results"][0]["failure_rate_pct"], 60.0)
        self.assertEqual(result["learning_outcomes"]["results"][0]["fail_count"], 12)
        request_ai.assert_called_once()
        self.assertFalse(request_ai.call_args.kwargs["allow_tools"])

        executed_sql = [call.args[0] for call in cursor.execute.call_args_list]
        self.assertIn("r.rating < 4", executed_sql[0])
        self.assertIn("fap.score IS NOT NULL", executed_sql[1])

    @patch("dashboard.learning_bottlenecks._request_ai", return_value={"content": "not JSON"})
    def test_invalid_llm_output_is_reported_instead_of_silently_accepted(self, request_ai):
        with self.assertRaises(BottleneckAnalysisError):
            _classify_reviews([{
                "course_title": "Khóa học A",
                "rating": 2.5,
                "review_text": "Nội dung khó.",
            }])

    @patch("dashboard.learning_bottlenecks._request_ai")
    def test_json_in_markdown_fence_and_surrounding_text_is_accepted(self, request_ai):
        request_ai.return_value = {
            "content": (
                "Kết quả phân tích:\n```json\n"
                '{"classifications":[{"review_index":0,"topic_codes":["teaching_pace"]}]}'
                "\n```\n"
            )
        }

        result = _classify_reviews([{
            "course_title": "Khóa học A",
            "rating": 2.5,
            "review_text": "Tốc độ giảng nhanh.",
        }])

        self.assertEqual(result, {0: ["teaching_pace"]})

    @patch(
        "dashboard.learning_bottlenecks._request_ai",
        return_value={
            "content": json.dumps({
                "classifications": [{"review_index": 0, "topic_codes": [["invalid"]]}],
            })
        },
    )
    def test_invalid_topic_value_is_rejected(self, request_ai):
        with self.assertRaises(BottleneckAnalysisError):
            _classify_reviews([{
                "course_title": "Khóa học A",
                "rating": 2.5,
                "review_text": "Nội dung khó.",
            }])
