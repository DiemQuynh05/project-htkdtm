document.addEventListener("DOMContentLoaded", function () {
    const root = document.getElementById("skill-gap-dashboard");
    if (!root) return;

    const pageSize = 10;
    const elements = {
        loading: document.getElementById("sg-loading"),
        error: document.getElementById("sg-error"),
        content: document.getElementById("sg-content"),
        refresh: document.getElementById("sg-refresh"),
        search: document.getElementById("sg-search"),
        group: document.getElementById("sg-group-filter"),
        case: document.getElementById("sg-case-filter"),
        confidence: document.getElementById("sg-confidence-filter"),
        rows: document.getElementById("sg-table-rows"),
        previous: document.getElementById("sg-prev-page"),
        next: document.getElementById("sg-next-page")
    };
    const numberFormat = new Intl.NumberFormat("vi-VN");
    const caseNames = {
        "Khoảng trống đào tạo đáng chú ý": "Khoảng trống đáng chú ý",
        "Lĩnh vực có tiềm năng phát triển": "Tiềm năng phát triển",
        "Thiếu hụt về chiều sâu đào tạo": "Thiếu chiều sâu đào tạo",
        "Đào tạo đã đáp ứng tương đối": "Đã đáp ứng tương đối",
        "Chưa đủ cơ sở đề xuất": "Chưa đủ cơ sở"
    };
    const confidenceNames = { High: "Cao", Medium: "Trung bình", Low: "Thấp" };
    let records = [];
    let filteredRecords = [];
    let currentPage = 1;

    function setText(id, value) {
        document.getElementById(id).textContent = value;
    }

    function formatNumber(value, digits) {
        const number = Number(value);
        return Number.isFinite(number)
            ? number.toLocaleString("vi-VN", { maximumFractionDigits: digits === undefined ? 0 : digits })
            : "—";
    }

    function appendText(parent, tagName, className, value) {
        const element = document.createElement(tagName);
        if (className) element.className = className;
        element.textContent = value;
        parent.append(element);
        return element;
    }

    async function fetchAnalysis() {
        elements.loading.hidden = false;
        elements.error.hidden = true;
        elements.refresh.disabled = true;
        elements.content.hidden = true;
        try {
            const response = await fetch(`${root.dataset.apiUrl}?limit=500`, {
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
            if (!Array.isArray(data.results)) {
                throw new Error("API không trả về danh sách kỹ năng hợp lệ.");
            }
            records = data.results;
            renderOverview(data.summary || {});
            populateFilters(records);
            applyFilters();
            elements.content.hidden = false;
        } catch (error) {
            elements.error.textContent = `Không tải được phân tích Skill Gap: ${error.message}`;
            elements.error.hidden = false;
        } finally {
            elements.loading.hidden = true;
            elements.refresh.disabled = false;
        }
    }

    function renderOverview(summary) {
        const survey = summary.survey_scope || {};
        const caseCounts = summary.case_counts || {};
        const notableGap = Number(caseCounts["Khoảng trống đào tạo đáng chú ý"] || 0);
        const depthGap = Number(caseCounts["Thiếu hụt về chiều sâu đào tạo"] || 0);
        const highDemand = records.filter((row) => row.global_level === "High").length;
        const jobCount = Number(survey.n_jobs);

        setText("sg-total-skills", numberFormat.format(records.length));
        setText("sg-gap-count", numberFormat.format(notableGap + depthGap));
        setText("sg-high-demand", numberFormat.format(highDemand));
        setText("sg-job-count", Number.isFinite(jobCount) ? numberFormat.format(jobCount) : "—");
        const months = Array.isArray(survey.job_months) ? survey.job_months : [];
        setText("sg-job-period", months.length
            ? `Tin tuyển dụng · ${months[0]} – ${months[months.length - 1]}`
            : "Nguồn dữ liệu tuyển dụng Việt Nam");

        renderPriorityChart(records);
        renderCaseBreakdown(caseCounts);

    }

    function renderPriorityChart(rows) {
        const chart = document.getElementById("sg-priority-chart");
        chart.replaceChildren();
        const topRows = [...rows]
            .sort((left, right) => Number(right.priority_score || 0) - Number(left.priority_score || 0))
            .slice(0, 6);
        if (!topRows.length) {
            appendText(chart, "p", "sg-empty-cell", "Chưa có dữ liệu để xếp hạng.");
            return;
        }
        topRows.forEach((item) => {
            const row = document.createElement("div");
            row.className = "sg-priority-row";
            appendText(row, "span", "sg-priority-name", item.skill || "Chưa xác định");
            const track = document.createElement("span");
            track.className = "sg-priority-track";
            const fill = document.createElement("span");
            fill.className = "sg-priority-fill";
            fill.style.width = `${Math.max(0, Math.min(100, Number(item.priority_score || 0) * 100))}%`;
            track.append(fill);
            row.append(track);
            appendText(row, "span", "sg-priority-value", formatNumber(Number(item.priority_score || 0) * 100, 0));
            chart.append(row);
        });
    }

    function renderCaseBreakdown(counts) {
        const container = document.getElementById("sg-case-breakdown");
        container.replaceChildren();
        Object.entries(counts).forEach(([name, count]) => {
            const row = document.createElement("div");
            row.className = "sg-case-row";
            appendText(row, "span", "sg-case-dot", "");
            appendText(row, "span", "sg-case-name", caseNames[name] || name);
            appendText(row, "span", "sg-case-value", numberFormat.format(Number(count) || 0));
            container.append(row);
        });
        if (!Object.keys(counts).length) {
            appendText(container, "p", "sg-empty-cell", "Chưa có số liệu phân loại.");
        }
    }

    function populateFilters(rows) {
        fillSelect(elements.group, rows.map((row) => row.skill_group));
        fillSelect(elements.case, rows.map((row) => row.case), caseNames);
        fillSelect(elements.confidence, rows.map((row) => row.confidence), confidenceNames);
    }

    function fillSelect(select, values, names) {
        const currentValue = select.value;
        select.replaceChildren(select.options[0]);
        [...new Set(values.filter(Boolean))]
            .sort((left, right) => left.localeCompare(right, "vi"))
            .forEach((value) => {
                const option = document.createElement("option");
                option.value = value;
                option.textContent = names && names[value] ? names[value] : value;
                select.append(option);
            });
        select.value = currentValue;
    }

    function applyFilters() {
        const query = elements.search.value.trim().toLocaleLowerCase("vi");
        filteredRecords = records.filter((row) => {
            const matchesSearch = !query
                || String(row.skill || "").toLocaleLowerCase("vi").includes(query);
            return matchesSearch
                && (!elements.group.value || row.skill_group === elements.group.value)
                && (!elements.case.value || row.case === elements.case.value)
                && (!elements.confidence.value || row.confidence === elements.confidence.value);
        });
        currentPage = 1;
        renderTable();
    }

    function appendDemandCell(row, item) {
        const cell = row.insertCell();
        const demand = document.createElement("div");
        demand.className = "sg-skill-demand";
        const label = document.createElement("div");
        label.className = "sg-demand-text";
        appendText(label, "span", "", item.vn_level || "Chưa rõ");
        appendText(label, "span", "", `${formatNumber(Number(item.share || 0) * 100, 1)}%`);
        demand.append(label);
        const track = document.createElement("span");
        track.className = "sg-demand-track";
        const fill = document.createElement("span");
        fill.style.width = `${Math.max(0, Math.min(100, Number(item.share || 0) * 100 / 0.35))}%`;
        track.append(fill);
        demand.append(track);
        cell.append(demand);
    }

    function appendCoverageCell(row, item) {
        const cell = row.insertCell();
        if (item.n_courses === null || item.n_courses === undefined || item.n_courses === "") {
            cell.textContent = item.coverage_status || "Chưa xác định";
            cell.className = "sg-muted-cell";
            return;
        }
        const courses = Number(item.n_courses);
        const programs = Number(item.n_programs);
        appendText(
            cell,
            "span",
            "",
            `${numberFormat.format(courses)} học phần · ${numberFormat.format(programs)} chương trình`
        );
        const track = document.createElement("span");
        track.className = "sg-coverage-track";
        const fill = document.createElement("span");
        fill.style.width = `${Math.min(100, courses * 5)}%`;
        track.append(fill);
        cell.append(track);
    }

    function renderTable() {
        elements.rows.replaceChildren();
        const pageCount = Math.max(1, Math.ceil(filteredRecords.length / pageSize));
        const start = (currentPage - 1) * pageSize;
        const pageRecords = filteredRecords.slice(start, start + pageSize);
        if (!pageRecords.length) {
            const row = elements.rows.insertRow();
            const cell = row.insertCell();
            cell.colSpan = 7;
            cell.className = "sg-empty-cell";
            cell.textContent = "Không tìm thấy kỹ năng phù hợp với bộ lọc.";
        }
        pageRecords.forEach((item) => {
            const row = elements.rows.insertRow();
            const skillCell = row.insertCell();
            appendText(skillCell, "span", "sg-skill-name", item.skill || "—");
            appendText(row, "td", "", item.skill_group || "—");
            appendDemandCell(row, item);
            appendCoverageCell(row, item);

            const priorityCell = row.insertCell();
            const priority = Number(item.priority_score);
            const priorityBadge = document.createElement("span");
            priorityBadge.className = `sg-priority-badge${priority < 0.45 ? " low" : priority < 0.7 ? " medium" : ""}`;
            priorityBadge.textContent = Number.isFinite(priority) ? formatNumber(priority * 100, 0) : "—";
            priorityCell.append(priorityBadge);

            const confidence = String(item.confidence || "");
            const confidenceCell = row.insertCell();
            const confidenceBadge = document.createElement("span");
            confidenceBadge.className = `sg-confidence-badge ${confidence.toLowerCase() || "low"}`;
            confidenceBadge.textContent = confidenceNames[confidence] || confidence || "Chưa rõ";
            confidenceCell.append(confidenceBadge);

            const recommendationCell = row.insertCell();
            recommendationCell.className = "sg-rec-cell";
            recommendationCell.title = item.recommendation || "";
            recommendationCell.textContent = item.recommendation || "—";
        });

        setText(
            "sg-results-count",
            `${numberFormat.format(filteredRecords.length)} kỹ năng`
        );
        setText("sg-page-info", `Trang ${currentPage} / ${pageCount}`);
        elements.previous.disabled = currentPage <= 1;
        elements.next.disabled = currentPage >= pageCount;
    }

    [elements.group, elements.case, elements.confidence].forEach((select) => {
        select.addEventListener("change", applyFilters);
    });
    elements.search.addEventListener("input", applyFilters);
    document.getElementById("sg-reset-filters").addEventListener("click", function () {
        elements.search.value = "";
        elements.group.value = "";
        elements.case.value = "";
        elements.confidence.value = "";
        applyFilters();
    });
    elements.previous.addEventListener("click", function () {
        if (currentPage > 1) {
            currentPage -= 1;
            renderTable();
        }
    });
    elements.next.addEventListener("click", function () {
        if (currentPage * pageSize < filteredRecords.length) {
            currentPage += 1;
            renderTable();
        }
    });
    elements.refresh.addEventListener("click", fetchAnalysis);

    fetchAnalysis();
});
