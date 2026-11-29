document.addEventListener("DOMContentLoaded", function () {
    const root = document.getElementById("ml-risk-dashboard");
    if (!root) return;

    const levelFilter = document.getElementById("ml-level-filter");
    const moduleFilter = document.getElementById("ml-module-filter");
    const studentSearch = document.getElementById("ml-student-search");
    const tableBody = document.getElementById("ml-prediction-rows");
    const previousButton = document.getElementById("ml-previous-page");
    const nextButton = document.getElementById("ml-next-page");
    const pageSize = 25;
    let predictions = [];
    let filteredPredictions = [];
    let currentPage = 1;

    const levelNames = {
        High: "Cao",
        Medium: "Trung bình",
        Low: "Thấp",
        "Insufficient Data": "Chưa đủ dữ liệu"
    };
    const numberFormat = new Intl.NumberFormat("vi-VN");

    function setText(id, value) {
        document.getElementById(id).textContent = value;
    }

    function formatNumber(value) {
        if (value === null || value === undefined || value === "") return "—";
        const number = Number(value);
        return Number.isFinite(number) ? numberFormat.format(number) : "—";
    }

    function formatPercent(value) {
        if (value === null || value === undefined || value === "") return "—";
        const number = Number(value);
        return Number.isFinite(number)
            ? `${(number * 100).toLocaleString("vi-VN", { maximumFractionDigits: 1 })}%`
            : "—";
    }

    function showError(id, message) {
        const element = document.getElementById(id);
        element.textContent = message;
        element.hidden = false;
    }

    async function fetchJson(url) {
        const response = await fetch(url, {
            credentials: "same-origin",
            headers: { Accept: "application/json" }
        });
        let data;
        try {
            data = await response.json();
        } catch (error) {
            throw new Error(`Phản hồi không hợp lệ (HTTP ${response.status}).`);
        }
        if (!response.ok) {
            throw new Error(data.error || `Yêu cầu thất bại (HTTP ${response.status}).`);
        }
        return data;
    }

    function appendTextCell(row, value) {
        const cell = document.createElement("td");
        cell.textContent = value;
        row.append(cell);
        return cell;
    }

    function fillModuleFilter(rows) {
        const modules = [...new Set(rows.map((row) => row.code_module).filter(Boolean))]
            .sort((left, right) => left.localeCompare(right));
        modules.forEach((module) => {
            const option = document.createElement("option");
            option.value = module;
            option.textContent = module;
            moduleFilter.append(option);
        });
    }

    function renderPredictions(rows) {
        tableBody.replaceChildren();
        if (!rows.length) {
            const row = tableBody.insertRow();
            const cell = row.insertCell();
            cell.colSpan = 9;
            cell.className = "ml-muted";
            cell.textContent = "Không tìm thấy dự báo phù hợp với bộ lọc.";
        } else {
            const first = (currentPage - 1) * pageSize;
            rows.slice(first, first + pageSize).forEach((prediction) => {
                const row = tableBody.insertRow();
                appendTextCell(row, formatNumber(prediction.id_student));
                appendTextCell(row, prediction.code_module || "—");
                appendTextCell(row, prediction.code_presentation || "—");

                const riskCell = row.insertCell();
                const badge = document.createElement("span");
                const level = prediction.predicted_risk_level || "";
                badge.className = `ml-risk-badge ${level === "High" ? "high" : level === "Medium" ? "medium" : level === "Low" ? "low" : "unknown"}`;
                badge.textContent = levelNames[level] || level || "Không xác định";
                riskCell.append(badge);

                appendTextCell(row, formatPercent(prediction.risk_probability));
                appendTextCell(row, formatNumber(prediction.vle_active_days));
                appendTextCell(
                    row,
                    `${formatNumber(prediction.asm_submitted)} / ${formatNumber(prediction.asm_due)}`
                );
                appendTextCell(row, formatNumber(prediction.asm_avg_score));
                appendTextCell(row, formatNumber(prediction.vle_total_clicks));
            });
        }

        const pageCount = Math.max(1, Math.ceil(rows.length / pageSize));
        setText(
            "ml-results-count",
            `Hiển thị ${formatNumber(rows.length ? Math.min(pageSize, rows.length - (currentPage - 1) * pageSize) : 0)} / ${formatNumber(rows.length)} kết quả`
        );
        setText("ml-page-status", `Trang ${currentPage} / ${pageCount}`);
        previousButton.disabled = currentPage <= 1;
        nextButton.disabled = currentPage >= pageCount;
    }

    function applyFilters() {
        const level = levelFilter.value;
        const module = moduleFilter.value;
        const query = studentSearch.value.trim().toLowerCase();
        filteredPredictions = predictions.filter((prediction) => {
            const matchesLevel = !level || prediction.predicted_risk_level === level;
            const matchesModule = !module || prediction.code_module === module;
            const matchesStudent = !query
                || String(prediction.id_student || "").toLowerCase().includes(query);
            return matchesLevel && matchesModule && matchesStudent;
        });
        currentPage = 1;
        renderPredictions(filteredPredictions);
    }

    levelFilter.addEventListener("change", applyFilters);
    moduleFilter.addEventListener("change", applyFilters);
    studentSearch.addEventListener("input", applyFilters);
    previousButton.addEventListener("click", function () {
        if (currentPage > 1) {
            currentPage -= 1;
            renderPredictions(filteredPredictions);
        }
    });
    nextButton.addEventListener("click", function () {
        if (currentPage * pageSize < filteredPredictions.length) {
            currentPage += 1;
            renderPredictions(filteredPredictions);
        }
    });

    fetchJson(`${root.dataset.predictionsUrl}?limit=5000`)
        .then((data) => {
            predictions = data.results;
            if (!Array.isArray(predictions)) {
                throw new Error("API không trả về danh sách dự báo hợp lệ.");
            }
            fillModuleFilter(predictions);
            applyFilters();
        })
        .catch((error) => showError("ml-prediction-error", `Không tải được danh sách dự báo: ${error.message}`))
        .finally(() => {
            document.getElementById("ml-loading-status").hidden = true;
        });
});
