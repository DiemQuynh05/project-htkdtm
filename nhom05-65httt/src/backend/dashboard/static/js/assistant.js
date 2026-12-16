document.addEventListener("DOMContentLoaded", function () {
    const panel = document.querySelector(".assistant-panel");
    if (!panel) return;

    const form = document.getElementById("assistant-form");
    const prompt = document.getElementById("assistant-prompt");
    const submit = document.getElementById("assistant-submit");
    const messages = document.getElementById("assistant-messages");
    const csrfToken = form.querySelector("[name=csrfmiddlewaretoken]").value;
    const history = [];

    document.querySelectorAll(".assistant-suggestion").forEach(function (button) {
        button.addEventListener("click", function () {
            prompt.value = button.dataset.assistantPrompt || "";
            prompt.focus();
            prompt.setSelectionRange(prompt.value.length, prompt.value.length);
        });
    });

    function appendMessage(text, role, isError) {
        const element = document.createElement("p");
        element.className = `assistant-message assistant-message-${role}`;
        if (isError) element.classList.add("assistant-message-error");
        element.textContent = text;
        messages.appendChild(element);
        messages.scrollTop = messages.scrollHeight;
        return element;
    }

    form.addEventListener("submit", async function (event) {
        event.preventDefault();
        const question = prompt.value.trim();
        if (submit.disabled) return;
        if (!question) {
            appendMessage("Vui lòng nhập câu hỏi hoặc yêu cầu phân tích.", "assistant", true);
            prompt.focus();
            return;
        }

        appendMessage(question, "user", false);
        history.push({ role: "user", content: question });
        submit.disabled = true;
        const pending = appendMessage("Đang phân tích…", "assistant", false);

        try {
            const response = await fetch(panel.dataset.chatUrl, {
                method: "POST",
                credentials: "same-origin",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": csrfToken,
                },
                body: JSON.stringify({
                    prompt: question,
                    dashboard_key: panel.dataset.dashboardKey,
                    history: history.slice(0, -1).slice(-10),
                }),
            });
            const data = await response.json();
            if (!response.ok) throw new Error(data.error || "Không thể xử lý yêu cầu.");
            prompt.value = "";
            pending.textContent = data.reply;
            history.push({ role: "assistant", content: data.reply });
            if (data.tool_calls && data.tool_calls.length) {
                const tools = data.tool_calls.map(call => call.name).join(", ");
                const summary = document.createElement("span");
                summary.textContent = `\n\nCông cụ MCP: ${tools}`;
                pending.appendChild(summary);
                for (const call of data.tool_calls) {
                    if (!call.url || !URL.canParse(call.url)) continue;
                    const target = new URL(call.url);
                    if (target.origin !== new URL(panel.dataset.supersetUrl).origin) continue;
                    const link = document.createElement("a");
                    link.href = target.href;
                    link.target = "_blank";
                    link.rel = "noopener noreferrer";
                    link.textContent = call.label || "Mở kết quả trong Superset";
                    pending.appendChild(document.createElement("br"));
                    pending.appendChild(link);
                }
                const refreshCurrentDashboard = data.tool_calls.some(
                    call => call.inline_dashboard_key === panel.dataset.dashboardKey
                );
                if (refreshCurrentDashboard) {
                    const inlineStatus = document.createElement("span");
                    inlineStatus.textContent = "\n\nĐã thêm biểu đồ vào dashboard bên dưới.";
                    pending.appendChild(inlineStatus);
                    if (typeof window.refreshSupersetDashboard === "function") {
                        const refreshed = await window.refreshSupersetDashboard();
                        if (!refreshed) {
                            inlineStatus.textContent =
                                "\n\nBiểu đồ đã lưu nhưng dashboard chưa tải lại. Hãy tải lại trang để xem.";
                        }
                    } else {
                        inlineStatus.textContent =
                            "\n\nBiểu đồ đã thêm vào dashboard. Hãy tải lại trang để xem.";
                    }
                }
            }
        } catch (error) {
            pending.classList.add("assistant-message-error");
            pending.textContent = error.message || "Đã xảy ra lỗi khi kết nối trợ lý.";
            prompt.value = question;
            history.pop();
        } finally {
            messages.scrollTop = messages.scrollHeight;
            submit.disabled = false;
            prompt.focus();
        }
    });
});
