document.addEventListener("DOMContentLoaded", function () {
    const root = document.getElementById("training-recommendations");
    if (!root) return;

    const elements = {
        loading: document.getElementById("tr-loading"),
        error: document.getElementById("tr-error"),
        content: document.getElementById("tr-content"),
        search: document.getElementById("tr-search"),
        field: document.getElementById("tr-field-filter"),
        priority: document.getElementById("tr-priority-filter"),
        sort: document.getElementById("tr-sort"),
        list: document.getElementById("tr-program-list"),
        empty: document.getElementById("tr-empty")
    };
    const numberFormat = new Intl.NumberFormat("vi-VN");
    let analysis = null;
    let programs = [];

    function setText(id, value) {
        const element = document.getElementById(id);
        if (element) element.textContent = value;
    }

    function appendText(parent, tag, className, value) {
        const element = document.createElement(tag);
        if (className) element.className = className;
        element.textContent = value == null ? "" : String(value);
        parent.append(element);
        return element;
    }

    function formatNumber(value, digits) {
        const number = Number(value);
        return Number.isFinite(number)
            ? number.toLocaleString("vi-VN", {
                maximumFractionDigits: digits === undefined ? 0 : digits
            })
            : "—";
    }

    function formatPercent(value) {
        const number = Number(value);
        return Number.isFinite(number)
            ? `${number.toLocaleString("vi-VN", { maximumFractionDigits: 1 })}%`
            : "—";
    }

    function apiErrorMessage(data, status) {
        if (data && data.detail) return `${data.error || "Yêu cầu thất bại."} ${data.detail}`;
        return data && data.error ? data.error : `Yêu cầu thất bại (HTTP ${status}).`;
    }

    async function readJson(response) {
        try {
            return await response.json();
        } catch (error) {
            throw new Error(`Phản hồi không hợp lệ (HTTP ${response.status}).`);
        }
    }

    function showLoading(show) {
        elements.loading.hidden = !show;
        if (show) {
            elements.error.hidden = true;
            elements.content.hidden = true;
        }
    }

    function renderMetrics(data) {
        const overview = data.overview;
        const scope = data.data_scope;
        setText("tr-job-count", numberFormat.format(overview.job_count));
        setText("tr-skill-count", numberFormat.format(overview.identified_skill_count));
        setText(
            "tr-skill-count-note",
            `${numberFormat.format(overview.global_skill_count)} xu hướng toàn cầu · ${numberFormat.format(overview.vietnam_skill_count)} kỹ năng tuyển dụng`
        );
        setText("tr-program-survey-count", numberFormat.format(overview.surveyed_program_count));
        setText("tr-course-count", numberFormat.format(overview.surveyed_course_count));
        setText("tr-gap-count", numberFormat.format(overview.gap_skill_count));
        setText("tr-proposal-count", numberFormat.format(overview.proposed_program_count));
        setText("tr-proposal-total", `${numberFormat.format(overview.proposed_program_count)} hướng đào tạo dự thảo`);

        const months = Array.isArray(scope.job_months) ? scope.job_months : [];
        setText("tr-overview-period", months.length
            ? `VietJobs · ${months[0]} – ${months[months.length - 1]}`
            : "Khoảng thời gian tuyển dụng chưa được cung cấp");
        const generatedAt = data.generated_at
            ? new Date(data.generated_at).toLocaleString("vi-VN")
            : "";
        setText("tr-updated-at", generatedAt
            ? `Phân tích gần nhất: ${generatedAt}`
            : "Thời điểm phân tích chưa được cung cấp");

    }

    function makeBarRow(container, label, value, maxValue, suffix, color, detail) {
        const row = document.createElement("div");
        row.className = "tr-horizontal-row";
        const labelElement = appendText(row, "span", "tr-horizontal-label", label);
        labelElement.title = label;
        const track = document.createElement("span");
        track.className = "tr-bar-track";
        const fill = document.createElement("span");
        fill.className = `tr-bar-fill ${color || ""}`.trim();
        const numeric = Number(value) || 0;
        fill.style.width = `${Math.max(0, Math.min(100, maxValue ? numeric / maxValue * 100 : 0))}%`;
        track.append(fill);
        row.append(track);
        const valueLabel = appendText(row, "span", "tr-horizontal-value", `${formatNumber(numeric, 1)}${suffix || ""}`);
        if (detail) {
            row.title = detail;
            valueLabel.title = detail;
        }
        container.append(row);
    }

    function renderGlobalChart(rows) {
        const chart = document.getElementById("tr-global-chart");
        chart.replaceChildren();
        const max = Math.max(100, ...rows.map((row) => Number(row.global_score || 0) * 100));
        rows.forEach((row) => {
            const score = Number(row.global_score || 0) * 100;
            makeBarRow(
                chart,
                row.skill,
                score,
                max,
                "",
                "",
                `Điểm xu hướng: ${formatNumber(score, 1)}/100 · Xu hướng: ${row.global_direction || "Chưa rõ"} · Tăng trưởng tối đa: ${formatNumber(row.max_growth_rate_pct, 1)}%`
            );
        });
        if (!rows.length) appendText(chart, "p", "tr-chart-empty", "Không có dữ liệu xu hướng toàn cầu.");
    }

    function renderVietnamChart(rows) {
        const chart = document.getElementById("tr-vietnam-chart");
        chart.replaceChildren();
        const max = Math.max(1, ...rows.map((row) => Number(row.frequency || 0)));
        rows.forEach((row) => {
            makeBarRow(
                chart,
                row.skill,
                row.frequency,
                max,
                "",
                "green",
                `${formatNumber(row.frequency)} tin · ${formatPercent(Number(row.share || 0) * 100)} tổng tin tuyển dụng · Xu hướng chuỗi tháng: ${row.vn_trend || "Chưa đủ dữ liệu"}`
            );
        });
        if (!rows.length) appendText(chart, "p", "tr-chart-empty", "Không có dữ liệu kỹ năng tuyển dụng.");
    }

    function renderCoverageChart(rows, distribution) {
        const chart = document.getElementById("tr-coverage-chart");
        chart.replaceChildren();
        const max = Math.max(1, ...rows.map((row) => Number(row.n_courses || 0)));
        rows.forEach((row) => {
            const wrapper = document.createElement("div");
            wrapper.className = "tr-coverage-row";
            const name = appendText(wrapper, "span", "tr-horizontal-label", row.skill);
            name.title = row.skill;
            const track = document.createElement("span");
            track.className = "tr-bar-track";
            const fill = document.createElement("span");
            fill.className = "tr-bar-fill violet";
            fill.style.width = `${Math.min(100, Number(row.n_courses || 0) / max * 100)}%`;
            track.append(fill);
            wrapper.append(track);
            appendText(wrapper, "span", "tr-horizontal-value", numberFormat.format(Number(row.n_courses || 0)));
            appendText(wrapper, "span", "tr-coverage-depth", row.coverage_status || "Chưa rõ");
            chart.append(wrapper);
        });
        if (!rows.length) appendText(chart, "p", "tr-chart-empty", "Không có dữ liệu đối chiếu đề cương.");

        const distributionContainer = document.getElementById("tr-depth-distribution");
        distributionContainer.replaceChildren();
        distribution.forEach((item) => {
            const pill = document.createElement("div");
            pill.className = "tr-depth-pill";
            appendText(pill, "strong", "", numberFormat.format(item.count));
            appendText(pill, "span", "", item.label);
            distributionContainer.append(pill);
        });
    }

    function renderDemandCoverage(rows) {
        const chart = document.getElementById("tr-demand-coverage-chart");
        chart.replaceChildren();
        rows.forEach((item) => {
            const row = document.createElement("div");
            row.className = "tr-comparison-row";
            const label = appendText(row, "span", "tr-horizontal-label", item.skill);
            label.title = item.skill;
            const bars = document.createElement("span");
            bars.className = "tr-comparison-bars";
            const demandTrack = document.createElement("span");
            demandTrack.className = "tr-bar-track";
            const demandFill = document.createElement("span");
            demandFill.className = "tr-bar-fill green";
            demandFill.style.width = `${Math.max(0, Math.min(100, Number(item.job_share_pct || 0)))}%`;
            demandTrack.append(demandFill);
            const courseTrack = document.createElement("span");
            courseTrack.className = "tr-bar-track";
            const courseFill = document.createElement("span");
            courseFill.className = "tr-bar-fill violet";
            courseFill.style.width = `${Math.max(0, Math.min(100, Number(item.course_share_pct || 0)))}%`;
            courseTrack.append(courseFill);
            bars.append(demandTrack, courseTrack);
            row.append(bars);
            const values = document.createElement("span");
            values.className = "tr-comparison-value";
            appendText(values, "span", "", `${formatPercent(item.job_share_pct)} tin`);
            appendText(values, "span", "", `${formatPercent(item.course_share_pct)} HP`);
            row.append(values);
            row.title = `Nhu cầu: ${formatPercent(item.job_share_pct)} tổng tin · Bao phủ: ${formatPercent(item.course_share_pct)} tổng học phần · ${numberFormat.format(item.n_courses || 0)} học phần`;
            chart.append(row);
        });
        if (!rows.length) appendText(chart, "p", "tr-chart-empty", "Không có dữ liệu để so sánh.");
    }

    function makeDepthBadge(status) {
        const badge = document.createElement("span");
        const classes = {
            "Chưa tìm thấy": "none",
            "Cơ bản": "basic",
            "Vận dụng": "applied",
            "Chuyên sâu": "advanced"
        };
        badge.className = `tr-depth-badge ${classes[status] || ""}`.trim();
        badge.textContent = status === "Chưa tìm thấy"
            ? "Chưa tìm thấy trong phạm vi khảo sát"
            : status || "Chưa rõ";
        return badge;
    }

    function makeConfidenceBadge(confidence) {
        const badge = document.createElement("span");
        badge.className = `tr-confidence-badge ${(confidence || "").toLowerCase()}`;
        badge.textContent = confidence || "Chưa đủ dữ liệu";
        return badge;
    }

    function renderGapTable(rows) {
        const table = document.getElementById("tr-gap-table");
        table.replaceChildren();
        setText("tr-gap-list-count", `${numberFormat.format(rows.length)} kỹ năng`);
        rows.forEach((item) => {
            const row = table.insertRow();
            const skill = row.insertCell();
            skill.className = "tr-skill-cell";
            skill.textContent = item.skill;
            row.insertCell().textContent = item.skill_group || "—";
            const frequency = row.insertCell();
            const frequencyWrap = document.createElement("div");
            frequencyWrap.className = "tr-skill-frequency";
            appendText(frequencyWrap, "span", "", `${numberFormat.format(item.frequency)} tin`);
            const progress = document.createElement("span");
            progress.className = "tr-table-progress";
            const fill = document.createElement("span");
            fill.style.width = `${Math.min(100, Number(item.share || 0) * 100 / 0.35)}%`;
            progress.append(fill);
            frequencyWrap.append(progress);
            frequency.append(frequencyWrap);
            row.insertCell().textContent = formatPercent(Number(item.share || 0) * 100);
            const depth = row.insertCell();
            depth.append(makeDepthBadge(item.coverage_status));
            const caseCell = row.insertCell();
            caseCell.textContent = item.case || "—";
            caseCell.title = item.scope_note || "";
            const confidence = row.insertCell();
            confidence.append(makeConfidenceBadge(item.confidence));
        });
        if (!rows.length) {
            const row = table.insertRow();
            const cell = row.insertCell();
            cell.colSpan = 7;
            cell.className = "tr-empty-cell";
            cell.textContent = "Không có kỹ năng thỏa điều kiện nhu cầu cao và độ bao phủ dưới mức chuyên sâu.";
        }
    }

    function renderMethodology(methodology) {
        const formula = document.getElementById("tr-formula");
        formula.replaceChildren();
        const labels = {
            global_trend: "Xu hướng toàn cầu",
            local_demand: "Nhu cầu trong nước",
            training_gap: "Khoảng trống đào tạo",
            future_potential: "Tiềm năng tương lai",
            feasibility: "Tính khả thi"
        };
        Object.entries(methodology.weights).forEach(([key, weight]) => {
            const item = document.createElement("span");
            if (key === "feasibility") item.className = "tr-feasibility";
            appendText(item, "b", "", `${formatNumber(weight * 100)}%`);
            item.append(document.createTextNode(` ${labels[key] || key}`));
            if (key === "feasibility") {
                const icon = document.createElement("i");
                icon.className = "fa-solid fa-circle-question";
                icon.title = "Chưa có dữ liệu để chấm điểm";
                item.append(document.createTextNode(" "), icon);
            }
            formula.append(item);
        });
        setText("tr-score-note", methodology.score_note);
        setText("tr-content-origin", methodology.content_origin);

        const details = document.getElementById("tr-method-details");
        details.replaceChildren();
        Object.entries(methodology.components).forEach(([key, description]) => {
            const item = document.createElement("div");
            item.className = "tr-method-detail";
            appendText(item, "strong", "", labels[key] || key);
            appendText(item, "span", "", description);
            details.append(item);
        });
    }

    function appendSectionTitle(parent, number, title) {
        const heading = document.createElement("h5");
        heading.className = "tr-detail-title";
        appendText(heading, "span", "", number);
        heading.append(document.createTextNode(title));
        parent.append(heading);
    }

    function appendInfoCell(parent, label, value) {
        const cell = document.createElement("div");
        cell.className = "tr-info-cell";
        appendText(cell, "span", "", label);
        appendText(cell, "p", "", value || "Chưa có dữ liệu");
        parent.append(cell);
    }

    function createDetailSection(parent, number, title) {
        const section = document.createElement("section");
        section.className = "tr-detail-section";
        appendSectionTitle(section, number, title);
        parent.append(section);
        return section;
    }

    function renderGeneralSection(detail, program) {
        const section = createDetailSection(detail, "A", "Thông tin chung");
        const grid = document.createElement("div");
        grid.className = "tr-general-grid";
        appendInfoCell(grid, "Tên chương trình", `${program.name} · ${program.english_name}`);
        appendInfoCell(grid, "Lĩnh vực", program.field);
        appendInfoCell(grid, "Đối tượng phù hợp", program.audience);
        appendInfoCell(grid, "Điều kiện đầu vào", program.entry_requirements);
        appendInfoCell(grid, "Thời lượng dự kiến", program.duration);
        appendInfoCell(grid, "Hình thức đào tạo", program.format);
        section.append(grid);
    }

    function renderEvidenceSection(detail, program) {
        const section = createDetailSection(detail, "B", "Cơ sở đề xuất và số liệu");
        const evidenceGrid = document.createElement("div");
        evidenceGrid.className = "tr-evidence-grid";
        const globalCard = document.createElement("div");
        globalCard.className = "tr-evidence-card";
        appendText(globalCard, "strong", "", "Xu hướng toàn cầu · WEF");
        const globalTop = program.basis.global_trend_skills.slice(0, 3);
        appendText(
            globalCard,
            "p",
            "",
            globalTop.length
                ? globalTop.map((item) => `${item.skill} (${formatNumber(Number(item.global_score || 0) * 100, 0)}/100, ${item.global_direction})`).join(" · ")
                : "Không có tín hiệu xu hướng toàn cầu trong các kỹ năng trọng tâm."
        );

        const demandCard = document.createElement("div");
        demandCard.className = "tr-evidence-card";
        appendText(demandCard, "strong", "", "Nhu cầu tuyển dụng · VietJobs");
        appendText(
            demandCard,
            "p",
            "",
            program.basis.local_demand_skills.slice(0, 3)
                .map((item) => `${item.skill}: ${numberFormat.format(item.frequency)} tin (${formatPercent(Number(item.share || 0) * 100)})`)
                .join(" · ") || "Không có dữ liệu tuyển dụng đủ để nêu căn cứ."
        );

        const coverageCard = document.createElement("div");
        coverageCard.className = "tr-evidence-card";
        appendText(coverageCard, "strong", "", "Đối chiếu đề cương");
        appendText(
            coverageCard,
            "p",
            "",
            program.basis.coverage_skills.slice(0, 3)
                .map((item) => `${item.skill}: ${item.n_courses} học phần, ${item.coverage_status}`)
                .join(" · ") || "Không có dữ liệu bao phủ."
        );
        evidenceGrid.append(globalCard, demandCard, coverageCard);
        section.append(evidenceGrid);

        const sourceList = document.createElement("ul");
        sourceList.className = "tr-evidence-list";
        const rationale = [
            `${program.notable_gap_count} kỹ năng thuộc nhóm khoảng trống đáng chú ý.`,
            `${program.depth_gap_count} kỹ năng cần tăng chiều sâu; ${program.uncovered_count} kỹ năng chưa tìm thấy trong phạm vi dữ liệu khảo sát.`,
            `${program.skill_count} kỹ năng trọng tâm được dùng để tính điểm tham khảo.`,
            `Mức tin cậy tổng hợp: ${program.confidence}.`
        ];
        rationale.forEach((text) => {
            const item = document.createElement("li");
            const icon = document.createElement("i");
            icon.className = "fa-solid fa-check";
            icon.setAttribute("aria-hidden", "true");
            item.append(icon, document.createTextNode(text));
            sourceList.append(item);
        });
        section.append(sourceList);
    }

    function renderObjectivesAndOutcomes(detail, program) {
        const objectiveSection = createDetailSection(detail, "C", "Mục tiêu đào tạo");
        const objectiveList = document.createElement("ul");
        objectiveList.className = "tr-evidence-list";
        program.objectives.forEach((objective) => {
            const item = document.createElement("li");
            const icon = document.createElement("i");
            icon.className = "fa-solid fa-arrow-right";
            icon.setAttribute("aria-hidden", "true");
            item.append(icon, document.createTextNode(objective));
            objectiveList.append(item);
        });
        objectiveSection.append(objectiveList);

        const outcomesSection = createDetailSection(detail, "D", "Chuẩn đầu ra dự kiến");
        const outcomes = program.learning_outcomes;
        const outcomeGrid = document.createElement("div");
        outcomeGrid.className = "tr-general-grid";
        appendInfoCell(outcomeGrid, "Kiến thức", outcomes.knowledge);
        appendInfoCell(outcomeGrid, "Kỹ năng chuyên môn", outcomes.professional_skills);
        appendInfoCell(outcomeGrid, "Kỹ năng thực hành", outcomes.practical_skills);
        appendInfoCell(outcomeGrid, "Ứng dụng vào công việc", outcomes.workplace_application);
        outcomesSection.append(outcomeGrid);
    }

    function renderModuleSection(detail, program) {
        const section = createDetailSection(detail, "E", "Cấu trúc chương trình theo giai đoạn");
        const scroll = document.createElement("div");
        scroll.className = "tr-table-scroll";
        const table = document.createElement("table");
        table.className = "tr-module-table";
        const thead = document.createElement("thead");
        const head = thead.insertRow();
        ["STT", "Học phần / mô-đun", "Nội dung chính", "Kỹ năng đạt được"].forEach((label) => {
            appendText(head, "th", "", label);
        });
        const tbody = document.createElement("tbody");
        program.modules.forEach((module) => {
            const row = tbody.insertRow();
            appendText(row, "td", "tr-module-order", String(module.order).padStart(2, "0"));
            appendText(row, "td", "tr-module-name", module.title);
            appendText(row, "td", "", module.content);
            const skillsCell = row.insertCell();
            module.skills.forEach((skill) => appendText(skillsCell, "span", "tr-skill-evidence", skill));
        });
        table.append(thead, tbody);
        scroll.append(table);
        section.append(scroll);
        appendText(
            section,
            "p",
            "tr-score-disclaimer",
            "Thứ tự mô-đun là cấu trúc dự thảo từ nền tảng đến ứng dụng; số tín chỉ và khối lượng học tập cần hội đồng chương trình thẩm định."
        );
    }

    function renderImplementationSection(detail, program) {
        const section = createDetailSection(detail, "F", "Điều kiện triển khai và thẩm định");
        const grid = document.createElement("div");
        grid.className = "tr-general-grid";
        appendInfoCell(grid, "Đội ngũ giảng viên", program.implementation.faculty);
        appendInfoCell(grid, "Cơ sở vật chất", program.implementation.facilities);
        appendInfoCell(grid, "Công nghệ / phần mềm", program.implementation.technology);
        appendInfoCell(grid, "Kết nối doanh nghiệp", program.implementation.industry);
        appendInfoCell(grid, "Yếu tố cần thẩm định", program.implementation.validation);
        section.append(grid);
    }

    function renderScoreSection(detail, program) {
        const section = createDetailSection(detail, "G", "Phân rã điểm ưu tiên tham khảo");
        const grid = document.createElement("div");
        grid.className = "tr-score-breakdown";
        const labels = {
            global_trend: "Toàn cầu · 25%",
            local_demand: "Việt Nam · 25%",
            training_gap: "Khoảng trống · 25%",
            future_potential: "Tiềm năng · 15%",
            feasibility: "Khả thi · 10%"
        };
        Object.entries(program.priority_components).forEach(([key, value]) => {
            const factor = document.createElement("div");
            factor.className = `tr-score-factor${value === null ? " unavailable" : ""}`;
            appendText(factor, "span", "", labels[key] || key);
            appendText(factor, "strong", "", value === null ? "Chưa có dữ liệu" : `${formatNumber(value, 1)} / 100`);
            grid.append(factor);
        });
        section.append(grid);
        appendText(
            section,
            "p",
            "tr-score-disclaimer",
            `Điểm tạm thời ${formatNumber(program.provisional_score, 1)} / 100, tính trên ${formatNumber(program.available_weight_pct, 0)}% trọng số có dữ liệu và chuẩn hóa theo tổng trọng số khả dụng. Đây không phải kết quả đủ 5 tiêu chí. Hạng ${program.priority_rank} (${program.priority_level}) là tương đối trong các đề án đang hiển thị.`
        );
    }

    function csrfToken() {
        const token = document.querySelector('input[name="csrfmiddlewaretoken"]');
        return token ? token.value : "";
    }

    function updateReviewMeta(container, review) {
        const meta = container.querySelector(".tr-review-meta");
        const status = meta.querySelector(".tr-review-status");
        status.className = `tr-review-status ${review.status || ""}`;
        status.textContent = review.status_label || "Chưa thẩm định";
        const updated = review.updated_at
            ? new Date(review.updated_at).toLocaleString("vi-VN")
            : "";
        const reviewer = review.updated_by ? ` · ${review.updated_by}` : "";
        meta.querySelector(".tr-review-updated").textContent = updated
            ? `Cập nhật ${updated}${reviewer}`
            : "Chưa có cập nhật";
    }

    function renderReviewSection(detail, program) {
        const section = createDetailSection(detail, "H", "Thẩm định của quản lý");
        const box = document.createElement("div");
        box.className = "tr-review-box";
        const statusLabel = document.createElement("label");
        statusLabel.append(document.createTextNode("Trạng thái"));
        const statusSelect = document.createElement("select");
        statusSelect.setAttribute("aria-label", `Trạng thái thẩm định ${program.name}`);
        [
            ["pending", "Chưa thẩm định"],
            ["in_review", "Đang thẩm định"],
            ["approved", "Đã thẩm định"],
            ["needs_revision", "Cần chỉnh sửa"]
        ].forEach(([value, label]) => {
            const option = document.createElement("option");
            option.value = value;
            option.textContent = label;
            statusSelect.append(option);
        });
        statusSelect.value = program.review.status || "pending";
        statusLabel.append(statusSelect);

        const noteLabel = document.createElement("label");
        noteLabel.append(document.createTextNode("Ghi chú thẩm định"));
        const note = document.createElement("textarea");
        note.maxLength = 5000;
        note.placeholder = "Ghi rõ điều kiện, nội dung cần bổ sung hoặc căn cứ phê duyệt…";
        note.value = program.review.note || "";
        noteLabel.append(note);

        const saveButton = document.createElement("button");
        saveButton.type = "button";
        saveButton.className = "tr-review-save";
        const saveIcon = document.createElement("i");
        saveIcon.className = "fa-solid fa-floppy-disk";
        saveButton.append(saveIcon, document.createTextNode(" Lưu thẩm định"));

        const meta = document.createElement("div");
        meta.className = "tr-review-meta";
        meta.append(document.createTextNode("Trạng thái hiện tại: "));
        const badge = document.createElement("span");
        badge.className = "tr-review-status";
        meta.append(badge);
        const updated = document.createElement("span");
        updated.className = "tr-review-updated";
        updated.style.marginLeft = "6px";
        meta.append(updated);

        const error = document.createElement("div");
        error.className = "tr-review-error";
        error.hidden = true;
        const success = document.createElement("div");
        success.className = "tr-save-message";
        success.hidden = true;
        box.append(statusLabel, noteLabel, saveButton, meta, error, success);
        updateReviewMeta(box, program.review);

        saveButton.addEventListener("click", async function () {
            saveButton.disabled = true;
            error.hidden = true;
            success.hidden = true;
            saveButton.lastChild.textContent = " Đang lưu…";
            try {
                const url = root.dataset.reviewUrlTemplate.replace(
                    "program-key",
                    encodeURIComponent(program.id)
                );
                const response = await fetch(url, {
                    method: "POST",
                    credentials: "same-origin",
                    headers: {
                        Accept: "application/json",
                        "Content-Type": "application/json",
                        "X-CSRFToken": csrfToken()
                    },
                    body: JSON.stringify({ status: statusSelect.value, note: note.value })
                });
                const result = await readJson(response);
                if (!response.ok) throw new Error(apiErrorMessage(result, response.status));
                program.review = {
                    status: result.status,
                    status_label: result.status_label,
                    note: result.note,
                    updated_at: result.updated_at,
                    updated_by: result.updated_by
                };
                note.value = result.note;
                updateReviewMeta(box, program.review);
                success.textContent = "Đã lưu trạng thái thẩm định.";
                success.hidden = false;
            } catch (saveError) {
                error.textContent = `Không lưu được thẩm định: ${saveError.message}`;
                error.hidden = false;
            } finally {
                saveButton.disabled = false;
                saveButton.lastChild.textContent = " Lưu thẩm định";
            }
        });
        section.append(box);
    }

    function makeProgramCard(program) {
        const card = document.createElement("article");
        card.className = "tr-program-card";
        const heading = document.createElement("div");
        heading.className = "tr-card-top";
        const copy = document.createElement("div");
        const rankLabel = program.priority_rank
            ? `ƯU TIÊN TƯƠNG ĐỐI #${program.priority_rank}`
            : "CHƯA ĐỦ DỮ LIỆU XẾP HẠNG";
        const index = appendText(copy, "span", "tr-card-index", rankLabel);
        const icon = document.createElement("i");
        icon.className = "fa-solid fa-sparkles";
        icon.setAttribute("aria-hidden", "true");
        index.prepend(icon, document.createTextNode(" "));
        appendText(copy, "h4", "", program.name);
        appendText(copy, "p", "tr-card-subtitle", `${program.english_name} · ${program.field}`);

        const score = document.createElement("div");
        score.className = "tr-card-score";
        appendText(score, "strong", "", program.provisional_score === null
            ? "—"
            : formatNumber(program.provisional_score, 1));
        appendText(score, "span", "", "điểm tham khảo / 100");
        appendText(score, "span", "tr-score-meta", `Mức ${program.priority_level} · ${formatNumber(program.available_weight_pct, 0)}% trọng số khả dụng`);
        heading.append(copy, score);
        card.append(heading);

        const metrics = document.createElement("div");
        metrics.className = "tr-card-metrics";
        [
            [`${program.notable_gap_count}`, "khoảng trống đáng chú ý"],
            [`${program.depth_gap_count}`, "cần đào tạo chuyên sâu"],
            [`${program.skill_count}`, "kỹ năng trọng tâm"],
            [`${program.uncovered_count}`, "chưa tìm thấy trong phạm vi khảo sát"]
        ].forEach(([value, label]) => {
            const metric = document.createElement("span");
            metric.className = "tr-card-metric";
            appendText(metric, "strong", "", value);
            metric.append(document.createTextNode(` ${label}`));
            metrics.append(metric);
        });
        card.append(metrics);

        const skillList = document.createElement("div");
        skillList.className = "tr-program-skills";
        program.focus_skills.slice(0, 10).forEach((skill) => {
            const chip = appendText(skillList, "span", "tr-skill-chip", skill.skill);
            if (skill.case === "Khoảng trống đào tạo đáng chú ý") chip.classList.add("notable");
            else if (skill.case === "Thiếu hụt về chiều sâu đào tạo") chip.classList.add("depth");
            chip.title = `${skill.case} · ${skill.coverage_status}`;
        });
        if (program.focus_skills.length > 10) {
            appendText(skillList, "span", "tr-skill-chip more", `+${program.focus_skills.length - 10} kỹ năng`);
        }
        card.append(skillList);

        const detailId = `tr-program-detail-${program.id}`;
        const toggle = document.createElement("button");
        toggle.type = "button";
        toggle.className = "tr-card-toggle";
        toggle.setAttribute("aria-expanded", "false");
        toggle.setAttribute("aria-controls", detailId);
        appendText(toggle, "span", "", "Mở đề án chi tiết");
        const chevron = document.createElement("i");
        chevron.className = "fa-solid fa-chevron-down";
        toggle.append(chevron);
        const detail = document.createElement("div");
        detail.className = "tr-card-detail";
        detail.id = detailId;
        detail.hidden = true;

        renderGeneralSection(detail, program);
        renderEvidenceSection(detail, program);
        renderObjectivesAndOutcomes(detail, program);
        renderModuleSection(detail, program);
        renderImplementationSection(detail, program);
        renderScoreSection(detail, program);
        renderReviewSection(detail, program);

        toggle.addEventListener("click", function () {
            const expanded = toggle.getAttribute("aria-expanded") === "true";
            toggle.setAttribute("aria-expanded", String(!expanded));
            detail.hidden = expanded;
            toggle.querySelector("span").textContent = expanded ? "Mở đề án chi tiết" : "Thu gọn đề án";
        });
        card.append(toggle, detail);
        return card;
    }

    function populateFieldFilter() {
        const selected = elements.field.value;
        elements.field.replaceChildren(elements.field.options[0]);
        [...new Set(programs.map((program) => program.field))]
            .sort((left, right) => left.localeCompare(right, "vi"))
            .forEach((field) => {
                const option = document.createElement("option");
                option.value = field;
                option.textContent = field;
                elements.field.append(option);
            });
        elements.field.value = selected;
    }

    function renderPrograms() {
        const query = elements.search.value.trim().toLocaleLowerCase("vi");
        const field = elements.field.value;
        const priority = elements.priority.value;
        const sort = elements.sort.value;
        const visible = programs.filter((program) => {
            const searchable = [
                program.name,
                program.english_name,
                program.field,
                ...program.focus_skills.map((skill) => skill.skill)
            ].join(" ").toLocaleLowerCase("vi");
            return (!query || searchable.includes(query))
                && (!field || program.field === field)
                && (!priority || program.priority_level === priority);
        });
        visible.sort((left, right) => {
            if (sort === "name") return left.name.localeCompare(right.name, "vi");
            if (sort === "gaps") {
                const leftGaps = left.notable_gap_count + left.depth_gap_count;
                const rightGaps = right.notable_gap_count + right.depth_gap_count;
                return rightGaps - leftGaps
                    || (right.provisional_score || 0) - (left.provisional_score || 0);
            }
            return (right.provisional_score || 0) - (left.provisional_score || 0);
        });
        elements.list.replaceChildren(...visible.map(makeProgramCard));
        elements.empty.hidden = visible.length > 0;
        setText("tr-proposal-total", `${numberFormat.format(visible.length)} / ${numberFormat.format(programs.length)} đề án`);
    }

    function renderSources(data) {
        const container = document.getElementById("tr-source-summary");
        container.replaceChildren();
        data.sources.forEach((source) => {
            const row = document.createElement("div");
            row.className = "tr-source-row";
            const title = document.createElement("strong");
            title.textContent = source.name;
            const details = document.createElement("div");
            const counts = source.programs !== undefined
                ? `${formatNumber(source.programs)} chương trình · ${formatNumber(source.records)} học phần`
                : `${formatNumber(source.records)} bản ghi${source.skills !== undefined ? ` · ${formatNumber(source.skills)} kỹ năng` : ""}`;
            appendText(details, "span", "", counts);
            appendText(details, "small", "", `${source.period || ""}${source.path ? ` · ${source.path}` : ""}`);
            row.append(title, details);
            container.append(row);
        });

        const confidence = document.getElementById("tr-confidence-counts");
        confidence.replaceChildren();
        Object.entries(data.confidence_counts).forEach(([level, count]) => {
            appendText(confidence, "span", "tr-confidence-chip", `${level}: ${numberFormat.format(count)} kỹ năng`);
        });
        const limitations = document.getElementById("tr-limitations");
        limitations.replaceChildren();
        data.limitations.forEach((limitation) => appendText(limitations, "li", "", limitation));
        if (Array.isArray(data.warnings)) {
            data.warnings.forEach((warning) => appendText(limitations, "li", "", warning));
        }
    }

    function renderAnalysis(data) {
        renderMetrics(data);
        renderGlobalChart(data.charts.global_top10);
        renderVietnamChart(data.charts.vietnam_top10);
        renderCoverageChart(data.charts.coverage_top10, data.charts.coverage_level_counts);
        renderDemandCoverage(data.charts.demand_vs_coverage);
        renderGapTable(data.charts.high_demand_low_coverage);
        renderMethodology(data.methodology);
        renderSources(data.data_scope);
        programs = data.programs;
        populateFieldFilter();
        renderPrograms();
    }

    async function loadAnalysis() {
        showLoading(true);
        try {
            const response = await fetch(root.dataset.apiUrl, {
                credentials: "same-origin",
                headers: { Accept: "application/json" }
            });
            const data = await readJson(response);
            if (!response.ok) throw new Error(apiErrorMessage(data, response.status));
            if (!data.overview || !data.charts || !Array.isArray(data.programs)) {
                throw new Error("Dữ liệu phân tích trả về chưa đủ các thành phần cần thiết.");
            }
            analysis = data;
            renderAnalysis(data);
            elements.content.hidden = false;
        } catch (error) {
            elements.error.textContent = `Không tải được phân tích và đề án: ${error.message}`;
            elements.error.hidden = false;
        } finally {
            elements.loading.hidden = true;
        }
    }

    [elements.search, elements.field, elements.priority, elements.sort].forEach((element) => {
        element.addEventListener(element.tagName === "INPUT" ? "input" : "change", renderPrograms);
    });
    document.getElementById("tr-reset-filters").addEventListener("click", function () {
        elements.search.value = "";
        elements.field.value = "";
        elements.priority.value = "";
        elements.sort.value = "priority";
        renderPrograms();
    });
    document.getElementById("tr-refresh").addEventListener("click", loadAnalysis);

    loadAnalysis();
});
