import json
import logging
import os
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.db import DatabaseError, connection
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from .models import TrainingProgramReview
from .learning_bottlenecks import (
    BottleneckAnalysisError,
    analyze_learning_bottlenecks,
)
from .mcp_views import AIServiceError
from .training_recommendations import build_training_recommendations
logger = logging.getLogger(__name__)


class SupersetAPIError(Exception):
    pass


def _post_superset_json(path, payload, bearer_token=None):
    headers = {"Content-Type": "application/json"}
    if bearer_token:
        headers["Authorization"] = f"Bearer {bearer_token}"
    request = Request(
        f"{settings.SUPERSET_API_URL}{path}",
        data=json.dumps(payload).encode("utf-8"),
        headers=headers,
        method="POST",
    )
    try:
        with urlopen(request, timeout=10) as response:
            return json.loads(response.read().decode("utf-8"))
    except HTTPError as exc:
        raise SupersetAPIError(f"Superset returned HTTP {exc.code}.") from exc
    except (URLError, TimeoutError) as exc:
        raise SupersetAPIError("Superset is unavailable.") from exc
    except (json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise SupersetAPIError("Superset returned an invalid response.") from exc


def _render_superset_dashboard(request, dashboard_key, page_title, active_menu):
    embed_id = settings.SUPERSET_EMBEDDED_DASHBOARDS.get(dashboard_key, "")
    assistant_suggestions = {
        "learning": [
            "Tạo biểu đồ số lượng học viên theo học kỳ",
            "So sánh điểm trung bình theo học kỳ",
            "Phân bố kết quả học tập theo học phần",
        ],
        "quality": [
            "So sánh điểm đánh giá trung bình giữa các nhà cung cấp",
            "Vẽ tỷ lệ đánh giá tích cực và tiêu cực",
            "Hiển thị các vấn đề được phản ánh nhiều nhất",
        ],
        "careers": [
            "Tạo biểu đồ xu hướng tin tuyển dụng theo tháng",
            "Tạo biểu đồ top 10 ngành có nhu cầu tuyển dụng",
            "So sánh nhu cầu kỹ năng Việt Nam và toàn cầu",
        ],
    }
    return render(request, "dashboard/superset_dashboard.html", {
        "active_menu": active_menu,
        "page_title": page_title,
        "dashboard_key": dashboard_key,
        "superset_url": settings.SUPERSET_URL,
        "superset_embed_id": embed_id,
        "dashboard_configured": bool(embed_id),
        "ai_assistant_configured": bool(settings.AI_API_KEY),
        "assistant_suggestions": assistant_suggestions[dashboard_key],
    })

# Kết quả mô hình ML dự báo nguy cơ (Nguyễn Anh Quân) - sinh bởi src/ml/predict_risk.py
_GROUP_DIR = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
RISK_PREDICTIONS_CSV = os.path.join(_GROUP_DIR, "data", "processed", "ml", "student_risk_predictions.csv")
RISK_MODEL_REPORT = os.path.join(_GROUP_DIR, "src", "ml", "reports", "model_evaluation.json")
# Lý do cảnh báo & gợi ý can thiệp cho từng học viên - sinh bởi src/ml/explain_risk.py
RISK_EXPLANATIONS_CSV = os.path.join(_GROUP_DIR, "data", "processed", "ml", "student_risk_explanations.csv")
RISK_KEY_COLUMNS = ["code_module", "code_presentation", "id_student"]
# Kiểm chứng trên OULAD gốc - sinh bởi src/ml/experiments/real_oulad_experiment.py
RISK_REAL_OULAD_REPORT = os.path.join(_GROUP_DIR, "src", "ml", "reports", "real_oulad", "real_oulad_evaluation.json")
# Kết quả phân tích khoảng trống đào tạo - sinh bởi src/skill_gap/run_skill_gap.py
SKILL_GAP_DIR = os.path.join(_GROUP_DIR, "data", "processed", "skill_gap")


def home_redirect(request):
    if request.user.is_authenticated:
        return redirect("dashboard")
    return redirect("login")


@login_required
def dashboard(request):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT total_enrollments, total_unique_students, completed_count,
                   completion_rate_pct
            FROM dw.v_bi_academic_kpi
        """)
        kpi_row = cursor.fetchone()
        if kpi_row is None:
            raise RuntimeError("The academic KPI view returned no rows.")
        total_enrollments, total_students, completed_count, completion_rate = kpi_row

        # Mức nguy cơ theo mô hình ML (không dùng fact_ket_qua_hoc_tap.risk_level,
        # vốn được gán từ final_result cuối khóa).
        cursor.execute("""
            SELECT COUNT(DISTINCT id_student)
            FROM dw.v_bi_high_risk_students
            WHERE risk_level = 'High'
        """)
        high_risk_students = cursor.fetchone()[0]

        cursor.execute("""
            SELECT d.semester_label,
                   COUNT(*),
                   COUNT(*) FILTER (WHERE f.is_completed = 1),
                   ROUND(AVG(f.is_completed)::numeric * 100, 2)
            FROM dw.fact_ket_qua_hoc_tap f
            JOIN dw.dim_semester d ON d.semester_sk = f.semester_sk
            GROUP BY d.academic_year, d.semester_term, d.semester_label
            ORDER BY d.academic_year,
                     CASE
                         WHEN d.semester_term LIKE 'Spring%' THEN 1
                         WHEN d.semester_term LIKE 'Fall%' THEN 2
                         ELSE 3
                     END
        """)
        completion_by_semester = cursor.fetchall()

        cursor.execute("""
            SELECT dc.code_module,
                   COUNT(*),
                   COUNT(*) FILTER (WHERE f.is_completed = 1),
                   ROUND(AVG(f.is_completed)::numeric * 100, 2)
            FROM dw.fact_ket_qua_hoc_tap f
            JOIN dw.dim_course dc ON dc.course_sk = f.course_sk
            WHERE dc.code_module IS NOT NULL
            GROUP BY dc.code_module
            ORDER BY dc.code_module
        """)
        completions_by_module = cursor.fetchall()

    completion_change = None
    latest_semester = None
    if completion_by_semester:
        latest = completion_by_semester[-1]
        latest_semester = {
            "label": latest[0],
            "enrollments": latest[1],
            "completed": latest[2],
            "completion_rate": float(latest[3]),
        }
    if len(completion_by_semester) > 1:
        completion_change = float(completion_by_semester[-1][3]) - float(
            completion_by_semester[-2][3]
        )

    return render(request, "dashboard/dashboard.html", {
        "active_menu": "dashboard",
        "total_enrollments": total_enrollments,
        "total_students": total_students,
        "completed_count": completed_count,
        "completion_rate": completion_rate,
        "high_risk_students": high_risk_students,
        "program_count": len(completions_by_module),
        "high_risk_rate": (
            high_risk_students / total_students * 100 if total_students else 0
        ),
        "completion_change": completion_change,
        "latest_semester": latest_semester,
        "best_module": (
            max(completions_by_module, key=lambda row: row[3])
            if completions_by_module else None
        ),
        "module_performance": [
            {
                "code": row[0],
                "enrollments": row[1],
                "completed": row[2],
                "completion_rate": float(row[3]),
            }
            for row in completions_by_module
        ],
        "completion_chart_data": {
            "labels": [row[0] for row in completion_by_semester],
            "values": [float(row[3]) for row in completion_by_semester],
        },
        "course_completion_data": {
            "labels": [row[0] for row in completions_by_module],
            "values": [row[2] for row in completions_by_module],
        },
    })


@login_required
def learning(request):
    return _render_superset_dashboard(
        request, "learning", "Quản lý và phân tích học tập", "learning"
    )


@login_required
def quality(request):
    return _render_superset_dashboard(
        request, "quality", "Phân tích chất lượng đào tạo", "quality"
    )


@login_required
def careers(request):
    return _render_superset_dashboard(
        request, "careers", "Phân tích xu hướng ngành nghề", "careers"
    )


@login_required
@require_POST
def api_superset_guest_token(request, dashboard_key):
    embed_id = settings.SUPERSET_EMBEDDED_DASHBOARDS.get(dashboard_key)
    if not embed_id:
        return JsonResponse(
            {"error": "Dashboard Superset chưa được cấu hình."},
            status=503,
        )
    if not settings.SUPERSET_USERNAME or not settings.SUPERSET_PASSWORD:
        return JsonResponse(
            {"error": "Thiếu tài khoản kết nối Superset trong cấu hình backend."},
            status=503,
        )

    try:
        login_data = _post_superset_json("/api/v1/security/login", {
            "username": settings.SUPERSET_USERNAME,
            "password": settings.SUPERSET_PASSWORD,
            "provider": "db",
            "refresh": True,
        })
        access_token = login_data.get("access_token")
        if not access_token:
            raise SupersetAPIError("Superset login did not return an access token.")

        guest_data = _post_superset_json("/api/v1/security/guest_token/", {
            "user": {
                "username": request.user.get_username(),
                "first_name": request.user.first_name or request.user.get_username(),
                "last_name": request.user.last_name or "",
            },
            "resources": [{"type": "dashboard", "id": embed_id}],
            "rls": [],
        }, bearer_token=access_token)
        guest_token = guest_data.get("token")
        if not guest_token:
            raise SupersetAPIError("Superset did not return a guest token.")
    except SupersetAPIError as exc:
        logger.warning("Unable to issue Superset guest token: %s", exc)
        return JsonResponse(
            {"error": "Không thể kết nối dashboard Superset.", "detail": str(exc)},
            status=502,
        )

    response = JsonResponse({"token": guest_token})
    response["Cache-Control"] = "no-store"
    return response


@login_required
@require_POST
def api_learning_bottlenecks(request):
    if not settings.AI_API_KEY:
        return JsonResponse(
            {"error": "Cần cấu hình AI_API_KEY, AI_MODEL và AI_API_BASE_URL để phân tích phản hồi."},
            status=503,
        )

    try:
        result = analyze_learning_bottlenecks()
    except AIServiceError as exc:
        logger.warning("Learning bottleneck AI analysis failed: %s", exc)
        return JsonResponse(
            {"error": "Không thể hoàn tất phân tích bằng AI.", "detail": str(exc)},
            status=502,
        )
    except BottleneckAnalysisError as exc:
        logger.warning("Learning bottleneck AI response was invalid: %s", exc)
        return JsonResponse(
            {"error": "Mô hình AI trả về kết quả phân tích không hợp lệ.", "detail": str(exc)},
            status=502,
        )
    except DatabaseError:
        logger.exception("Unable to load learning bottleneck source data.")
        return JsonResponse(
            {"error": "Không thể truy vấn dữ liệu phản hồi và bài đánh giá trong kho dữ liệu."},
            status=503,
        )

    return JsonResponse(result, json_dumps_params={"ensure_ascii": False})


@login_required
def skill_gap(request):
    return render(request, "dashboard/skill_gap.html", {
        "active_menu": "skill_gap",
        "page_title": "Phân tích Skill Gap",
    })


@login_required
def ml_risk_analysis(request):
    return render(request, "dashboard/ml_risk_analysis.html", {
        "active_menu": "ml_risk",
    })


@login_required
def recommendations(request):
    return render(request, "dashboard/recommendations.html", {
        "active_menu": "recommendations",
        "page_title": "Đề xuất chương trình đào tạo",
    })


@login_required
@require_GET
def api_training_recommendations(request):
    try:
        payload = build_training_recommendations(SKILL_GAP_DIR)
    except FileNotFoundError as exc:
        return JsonResponse({"error": str(exc)}, status=404)
    except (ValueError, json.JSONDecodeError) as exc:
        logger.error("Training recommendation inputs are invalid: %s", exc)
        return JsonResponse(
            {"error": "Dữ liệu Skill Gap không hợp lệ.", "detail": str(exc)},
            status=422,
        )

    reviews = {
        review.program_key: review
        for review in TrainingProgramReview.objects.filter(
            program_key__in=[program["id"] for program in payload["programs"]]
        ).select_related("updated_by")
    }
    for program in payload["programs"]:
        review = reviews.get(program["id"])
        program["review"] = {
            "status": review.status if review else TrainingProgramReview.Status.PENDING,
            "status_label": review.get_status_display() if review else "Chưa thẩm định",
            "note": review.review_note if review else "",
            "updated_at": review.updated_at.isoformat() if review else None,
            "updated_by": (
                review.updated_by.get_full_name() or review.updated_by.get_username()
                if review and review.updated_by else None
            ),
        }
    return JsonResponse(payload, json_dumps_params={"ensure_ascii": False})


@login_required
@require_POST
def api_training_program_review(request, program_key):
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse({"error": "Nội dung gửi lên phải là JSON hợp lệ."}, status=400)
    if not isinstance(payload, dict):
        return JsonResponse({"error": "Dữ liệu thẩm định phải là một đối tượng JSON."}, status=400)

    status = payload.get("status")
    valid_statuses = dict(TrainingProgramReview.Status.choices)
    if status not in valid_statuses:
        return JsonResponse(
            {"error": "Trạng thái thẩm định không hợp lệ.", "valid_statuses": valid_statuses},
            status=400,
        )
    note = payload.get("note", "")
    if not isinstance(note, str) or len(note) > 5000:
        return JsonResponse(
            {"error": "Ghi chú phải là văn bản không quá 5000 ký tự."},
            status=400,
        )

    try:
        program_ids = {
            program["id"]
            for program in build_training_recommendations(SKILL_GAP_DIR)["programs"]
        }
    except FileNotFoundError as exc:
        return JsonResponse({"error": str(exc)}, status=404)
    except (ValueError, json.JSONDecodeError) as exc:
        logger.error("Training recommendation inputs are invalid: %s", exc)
        return JsonResponse(
            {"error": "Dữ liệu Skill Gap không hợp lệ.", "detail": str(exc)},
            status=422,
        )
    if program_key not in program_ids:
        return JsonResponse({"error": "Không tìm thấy đề xuất chương trình này."}, status=404)

    review, _ = TrainingProgramReview.objects.update_or_create(
        program_key=program_key,
        defaults={
            "status": status,
            "review_note": note.strip(),
            "updated_by": request.user,
            "updated_at": timezone.now(),
        },
    )
    return JsonResponse({
        "program_key": review.program_key,
        "status": review.status,
        "status_label": review.get_status_display(),
        "note": review.review_note,
        "updated_at": review.updated_at.isoformat(),
        "updated_by": request.user.get_full_name() or request.user.get_username(),
    }, json_dumps_params={"ensure_ascii": False})


@login_required
def api_risk_predictions(request):
    """API JSON: danh sách dự báo nguy cơ không hoàn thành khóa học.

    Tham số GET (tùy chọn): level=High|Medium|Low|Insufficient Data, module=AAA, limit=100
    """
    import pandas as pd

    if not os.path.exists(RISK_PREDICTIONS_CSV):
        return JsonResponse({"error": "Chưa có kết quả dự báo. Chạy src/ml/predict_risk.py."}, status=404)

    df = pd.read_csv(RISK_PREDICTIONS_CSV)
    if os.path.exists(RISK_EXPLANATIONS_CSV):
        # Ghép lý do cảnh báo + gợi ý can thiệp (nếu đã chạy src/ml/explain_risk.py)
        expl = pd.read_csv(RISK_EXPLANATIONS_CSV)
        expl_cols = [c for c in expl.columns
                     if c.startswith("reason_") or c == "suggested_action"]
        df = df.merge(expl[RISK_KEY_COLUMNS + expl_cols], on=RISK_KEY_COLUMNS, how="left")
    level = request.GET.get("level")
    module = request.GET.get("module")
    if level:
        df = df[df["predicted_risk_level"] == level]
    if module:
        df = df[df["code_module"] == module]
    try:
        limit = max(1, min(int(request.GET.get("limit", 100)), 5000))
    except ValueError:
        limit = 100
    df = df.sort_values("risk_probability", ascending=False, na_position="last")

    summary = df["predicted_risk_level"].value_counts().to_dict()
    records = json.loads(df.head(limit).to_json(orient="records", force_ascii=False))
    return JsonResponse({"total": int(len(df)), "summary": summary, "results": records},
                        json_dumps_params={"ensure_ascii": False})


@login_required
def api_risk_model_report(request):
    """API JSON: báo cáo đánh giá mô hình (metrics, so sánh mô hình, early-warning curve)."""
    if not os.path.exists(RISK_MODEL_REPORT):
        return JsonResponse({"error": "Chưa có báo cáo. Chạy src/ml/train_risk_model.py."}, status=404)
    with open(RISK_MODEL_REPORT, encoding="utf-8") as f:
        report = json.load(f)
    report["real_oulad"] = None
    if os.path.exists(RISK_REAL_OULAD_REPORT):
        with open(RISK_REAL_OULAD_REPORT, encoding="utf-8") as f:
            real = json.load(f)
        keep = ["cutoff_day", "n_scope", "positive_rate", "best_model", "calibration",
                "final_test_metrics", "rule_baseline_test_f1", "test_detection_rate_by_final_result"]
        report["real_oulad"] = {
            "dataset": real.get("dataset"),
            "exclusion_rule": real.get("exclusion_rule"),
            "results": [{k: item.get(k) for k in keep} for item in real.get("results", [])],
        }
    return JsonResponse(report, json_dumps_params={"ensure_ascii": False})


@login_required
def api_skill_gap_details(request):
    """API JSON: dữ liệu bổ sung của Skill Gap cho giao diện.

    Gồm chuỗi thời gian nhu cầu kỹ năng theo tháng, nhu cầu theo ngành, các xu hướng toàn cầu
    (WEF) và các cảnh báo về phạm vi dữ liệu.
    """
    import pandas as pd

    def read(name, columns=None):
        path = os.path.join(SKILL_GAP_DIR, name)
        if not os.path.exists(path):
            return []
        df = pd.read_csv(path, encoding="utf-8-sig")
        if columns:
            df = df[[c for c in columns if c in df.columns]]
        return json.loads(df.to_json(orient="records", force_ascii=False))

    summary_path = os.path.join(SKILL_GAP_DIR, "skill_gap_summary.json")
    summary = {}
    if os.path.exists(summary_path):
        with open(summary_path, encoding="utf-8") as f:
            summary = json.load(f)
    return JsonResponse({
        "monthly": read("vn_skill_monthly.csv"),
        "by_industry": read("vn_skill_by_industry.csv"),
        "global_trends": read("global_trend_items.csv", [
            "item_name", "category", "growth_rate_pct", "global_demand_level", "direction",
            "primary_sector", "vietnam_relevance", "mapped_skills", "is_emerging_field",
        ]),
        "warnings": summary.get("warnings", []),
        "survey_scope": summary.get("survey_scope", {}),
        "generated_at": summary.get("generated_at"),
    }, json_dumps_params={"ensure_ascii": False})


@login_required
def api_skill_gap(request):
    """API JSON: kết quả phân tích khoảng trống đào tạo.

    Tham số GET (tùy chọn): case=<tên trường hợp>, group=<nhóm kỹ năng>, confidence=High|Medium|Low,
                            limit=50
    """
    import pandas as pd

    csv_path = os.path.join(SKILL_GAP_DIR, "skill_gap_analysis.csv")
    summary_path = os.path.join(SKILL_GAP_DIR, "skill_gap_summary.json")
    if not os.path.exists(csv_path):
        return JsonResponse({"error": "Chưa có kết quả. Chạy src/skill_gap/run_skill_gap.py."}, status=404)

    df = pd.read_csv(csv_path, encoding="utf-8-sig")
    for param, col in [("case", "case"), ("group", "skill_group"), ("confidence", "confidence")]:
        value = request.GET.get(param)
        if value:
            df = df[df[col] == value]
    try:
        limit = max(1, min(int(request.GET.get("limit", 50)), 500))
    except ValueError:
        limit = 50

    summary = {}
    if os.path.exists(summary_path):
        with open(summary_path, encoding="utf-8") as f:
            summary = json.load(f)
    records = json.loads(df.head(limit).to_json(orient="records", force_ascii=False))
    return JsonResponse({"total": int(len(df)), "summary": summary, "results": records},
                        json_dumps_params={"ensure_ascii": False})
