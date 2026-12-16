import json
import logging
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.http import HttpResponse, JsonResponse
from django.views.decorators.http import require_POST

from .superset_mcp import TOOL_DEFINITIONS, SupersetToolError, call_tool

logger = logging.getLogger(__name__)

MCP_PROTOCOL_VERSION = "2025-03-26"
MAX_PROMPT_LENGTH = 2000
MAX_TOOL_ROUNDS = 8
MAX_HISTORY_MESSAGES = 10


class AIServiceError(Exception):
    pass


def _tool_result(name, arguments, dashboard_key=None):
    try:
        result = call_tool(name, arguments, dashboard_key=dashboard_key)
        return {
            "content": [{"type": "text", "text": json.dumps(result, ensure_ascii=False)}],
            "structuredContent": result,
            "isError": False,
        }
    except SupersetToolError as exc:
        return {
            "content": [{"type": "text", "text": str(exc)}],
            "isError": True,
        }


def _mcp_response(request_data):
    request_id = request_data.get("id")
    method = request_data.get("method")
    params = request_data.get("params") or {}
    if not isinstance(method, str) or not isinstance(params, dict):
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "error": {"code": -32600, "message": "Invalid Request"},
        }
    if method == "initialize":
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {
                "protocolVersion": MCP_PROTOCOL_VERSION,
                "capabilities": {"tools": {"listChanged": False}},
                "serverInfo": {"name": "training-analytics-superset", "version": "1.0.0"},
            },
        }
    if method == "ping":
        return {"jsonrpc": "2.0", "id": request_id, "result": {}}
    if method == "tools/list":
        return {
            "jsonrpc": "2.0",
            "id": request_id,
            "result": {"tools": TOOL_DEFINITIONS},
        }
    if method == "tools/call":
        name = params.get("name")
        known_tools = {tool["name"] for tool in TOOL_DEFINITIONS}
        if name not in known_tools:
            result = {
                "content": [{"type": "text", "text": f"Không tìm thấy công cụ MCP '{name}'."}],
                "isError": True,
            }
        else:
            result = _tool_result(name, params.get("arguments", {}))
        return {"jsonrpc": "2.0", "id": request_id, "result": result}
    if method == "notifications/initialized":
        return None
    return {
        "jsonrpc": "2.0",
        "id": request_id,
        "error": {"code": -32601, "message": "Method not found"},
    }


@login_required
@require_POST
def api_mcp(request):
    if len(request.body) > 65536:
        return JsonResponse({"error": "Yêu cầu MCP vượt quá giới hạn kích thước."}, status=413)
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse({"error": "Yêu cầu phải là JSON hợp lệ."}, status=400)
    if not isinstance(payload, dict) or payload.get("jsonrpc") != "2.0":
        return JsonResponse(
            {
                "jsonrpc": "2.0",
                "id": payload.get("id") if isinstance(payload, dict) else None,
                "error": {"code": -32600, "message": "Invalid Request"},
            },
            status=400,
        )
    response = _mcp_response(payload)
    if response is None:
        return HttpResponse(status=202)
    return JsonResponse(response, json_dumps_params={"ensure_ascii": False})


def _request_ai(messages, allow_tools=True):
    api_key = settings.AI_API_KEY
    if not api_key:
        raise AIServiceError(
            "Trợ lý AI chưa được cấu hình. Hãy thiết lập AI_API_KEY, AI_MODEL và AI_API_BASE_URL."
        )
    endpoint = settings.AI_API_BASE_URL.rstrip("/") + "/chat/completions"
    payload = {
        "model": settings.AI_MODEL,
        "messages": messages,
    }
    if allow_tools:
        payload["tools"] = [
            {
                "type": "function",
                "function": {
                    "name": tool["name"],
                    "description": tool["description"],
                    "parameters": tool["inputSchema"],
                },
            }
            for tool in TOOL_DEFINITIONS
        ]
        payload["tool_choice"] = "auto"
    request = Request(
        endpoint,
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "Content-Type": "application/json",
            "Authorization": f"Bearer {api_key}",
        },
        method="POST",
    )
    try:
        with urlopen(request, timeout=45) as response:
            try:
                data = json.loads(response.read().decode("utf-8"))
            except (json.JSONDecodeError, UnicodeDecodeError) as exc:
                raise AIServiceError("Nhà cung cấp AI trả về dữ liệu không hợp lệ.") from exc
    except HTTPError as exc:
        try:
            error_data = json.loads(exc.read(4096).decode("utf-8"))
        except (json.JSONDecodeError, UnicodeDecodeError, OSError):
            error_data = {}
        provider_error = error_data.get("error") if isinstance(error_data, dict) else None
        detail = provider_error.get("message") if isinstance(provider_error, dict) else None
        if isinstance(detail, str):
            detail = " ".join(detail.split())[:300]
        else:
            detail = None

        if exc.code == 503:
            message = "Nhà cung cấp AI tạm thời không khả dụng (HTTP 503). Hãy thử lại sau."
        else:
            message = f"Nhà cung cấp AI từ chối yêu cầu (HTTP {exc.code})."
        if detail:
            message = f"{message} Chi tiết: {detail}"
        raise AIServiceError(message) from exc
    except (URLError, TimeoutError) as exc:
        raise AIServiceError("Không thể kết nối nhà cung cấp AI.") from exc

    if not isinstance(data, dict):
        raise AIServiceError("Nhà cung cấp AI trả về dữ liệu không hợp lệ.")
    choices = data.get("choices") or []
    if (
        not isinstance(choices, list)
        or not choices
        or not isinstance(choices[0], dict)
        or not isinstance(choices[0].get("message"), dict)
    ):
        raise AIServiceError("Nhà cung cấp AI không trả về nội dung phản hồi.")
    return choices[0]["message"]


def _validated_history(value):
    if not isinstance(value, list):
        raise ValueError("Lịch sử hội thoại không hợp lệ.")
    if len(value) > MAX_HISTORY_MESSAGES:
        value = value[-MAX_HISTORY_MESSAGES:]
    messages = []
    for item in value:
        if not isinstance(item, dict):
            raise ValueError("Lịch sử hội thoại không hợp lệ.")
        role = item.get("role")
        content = item.get("content")
        if role not in {"user", "assistant"} or not isinstance(content, str):
            raise ValueError("Lịch sử hội thoại không hợp lệ.")
        if len(content) > MAX_PROMPT_LENGTH:
            raise ValueError("Một tin nhắn trong lịch sử quá dài.")
        messages.append({"role": role, "content": content})
    return messages


@login_required
@require_POST
def api_assistant_chat(request):
    try:
        payload = json.loads(request.body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return JsonResponse({"error": "Nội dung gửi lên phải là JSON hợp lệ."}, status=400)
    if not isinstance(payload, dict):
        return JsonResponse({"error": "Dữ liệu gửi lên phải là một đối tượng JSON."}, status=400)
    prompt = payload.get("prompt")
    if not isinstance(prompt, str) or not prompt.strip() or len(prompt) > MAX_PROMPT_LENGTH:
        return JsonResponse(
            {"error": f"Câu hỏi phải có từ 1 đến {MAX_PROMPT_LENGTH} ký tự."},
            status=400,
        )
    try:
        history = _validated_history(payload.get("history", []))
    except ValueError as exc:
        return JsonResponse({"error": str(exc)}, status=400)

    dashboard_key = payload.get("dashboard_key")
    if dashboard_key not in {"learning", "quality", "careers"}:
        return JsonResponse({"error": "Trang phân tích không hợp lệ."}, status=400)
    page_labels = {
        "learning": "quản lý và phân tích học tập",
        "quality": "chất lượng đào tạo",
        "careers": "xu hướng ngành nghề",
    }
    messages = [
        {
            "role": "system",
            "content": (
                "Bạn là trợ lý phân tích dữ liệu đào tạo bằng tiếng Việt. "
                "Người dùng đang ở trang " + page_labels[dashboard_key] + ". "
                "Dùng công cụ MCP để kiểm tra dữ liệu trước khi khẳng định. "
                "Khi được yêu cầu tạo biểu đồ, hãy tìm dataset, kiểm tra cột rồi mới tạo. "
                "Chỉ dùng các dataset/cột thực tế được trả về; hỏi lại nếu chưa đủ thông tin. "
                "Chỉ dùng dataset phù hợp với trang hiện tại; không dùng dataset ngành nghề "
                "để trả lời câu hỏi học tập. Không lặp tìm kiếm dataset bằng nhiều từ khóa "
                "hoặc kiểm tra nhiều dataset không liên quan. "
                "Nếu dataset học tập phù hợp chỉ có semester_label và không có cột ngày/tháng, "
                "không tạo biểu đồ theo tháng; giải thích dữ liệu hiện có theo học kỳ và hỏi "
                "người dùng có muốn biểu đồ theo học kỳ không. "
                "Nếu yêu cầu có bộ lọc thời gian, chỉ dùng filter_column/filter_value khi "
                "có thể xác định cột và giá trị từ yêu cầu cùng dataset. "
                "Không tuyên bố đã tạo gì nếu công cụ báo lỗi. "
                "Không tạo dashboard/chart trừ khi người dùng yêu cầu rõ ràng."
            ),
        },
        *history,
        {"role": "user", "content": prompt.strip()},
    ]
    tool_calls = []
    try:
        for _ in range(MAX_TOOL_ROUNDS):
            message = _request_ai(messages)
            calls = message.get("tool_calls") or []
            if not isinstance(calls, list) or any(not isinstance(call, dict) for call in calls):
                raise AIServiceError("Trợ lý AI trả về danh sách công cụ không hợp lệ.")
            if not calls:
                answer = message.get("content")
                if not isinstance(answer, str) or not answer.strip():
                    raise AIServiceError("Trợ lý AI trả về câu trả lời trống.")
                return JsonResponse({
                    "reply": answer,
                    "tool_calls": tool_calls,
                }, json_dumps_params={"ensure_ascii": False})
            messages.append(message)
            for call in calls:
                function = call.get("function") or {}
                if not isinstance(function, dict):
                    raise AIServiceError("Trợ lý AI trả về lệnh công cụ không hợp lệ.")
                name = function.get("name")
                call_id = call.get("id")
                if not isinstance(name, str) or not isinstance(call_id, str):
                    raise AIServiceError("Trợ lý AI trả về lệnh công cụ không hợp lệ.")
                try:
                    arguments = json.loads(function.get("arguments", "{}"))
                except (TypeError, json.JSONDecodeError):
                    arguments = None
                result = _tool_result(name, arguments, dashboard_key=dashboard_key)
                tool_call_result = {
                    "name": name,
                    "is_error": result["isError"],
                }
                resource = result.get("structuredContent")
                if isinstance(resource, dict) and isinstance(resource.get("url"), str):
                    tool_call_result["url"] = resource["url"]
                    tool_call_result["label"] = resource.get(
                        "title", resource.get("name", "Mở kết quả trong Superset")
                    )
                if (
                    isinstance(resource, dict)
                    and resource.get("inline")
                    and resource.get("dashboard_key") in {"learning", "quality", "careers"}
                ):
                    tool_call_result["inline_dashboard_key"] = resource["dashboard_key"]
                tool_calls.append(tool_call_result)
                messages.append({
                    "role": "tool",
                    "tool_call_id": call_id,
                    "content": result["content"][0]["text"],
                })
        messages[0]["content"] += (
            " Bạn đã dùng hết lượt tra cứu. Hãy trả lời ngay dựa trên dữ liệu đã xem; "
            "nếu không có dữ liệu đúng độ chi tiết người dùng hỏi, nêu rõ giới hạn và "
            "hỏi họ có muốn dùng mức dữ liệu hiện có không. Không khẳng định đã tạo biểu đồ."
        )
        message = _request_ai(messages, allow_tools=False)
        answer = message.get("content")
        if not isinstance(answer, str) or not answer.strip():
            raise AIServiceError("Trợ lý AI không trả về câu trả lời cuối cùng.")
        return JsonResponse({
            "reply": answer,
            "tool_calls": tool_calls,
        }, json_dumps_params={"ensure_ascii": False})
    except AIServiceError as exc:
        logger.warning("AI assistant request failed: %s", exc)
        return JsonResponse({"error": str(exc)}, status=502 if settings.AI_API_KEY else 503)
