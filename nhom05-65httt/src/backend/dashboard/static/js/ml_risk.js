document.addEventListener("DOMContentLoaded", function () {
    const root = document.getElementById("ml-risk-dashboard");
    if (!root) return;

    const levelFilter = document.getElementById("ml-level-filter");
    const moduleFilter = document.getElementById("ml-module-filter");
    const reasonFilter = document.getElementById("ml-reason-filter");
    const studentSearch = document.getElementById("ml-student-search");
    const tableBody = document.getElementById("ml-prediction-rows");
    const previousButton = document.getElementById("ml-previous-page");
    const nextButton = document.getElementById("ml-next-page");
    const pageSize = 25;
    const columnCount = 11;
    let predictions = [];
    let filteredPredictions = [];
    let currentPage = 1;

    const levelNames = {
        High: "Cao",
        Medium: "Trung bình",
        Low: "Thấp",
        "Insufficient Data": "Chưa đủ dữ liệu"
    };
    const levelClass = { High: "high", Medium: "medium", Low: "low" };
    // Tên ngắn + biểu tượng cho từng nhóm lý do (mã nhóm sinh bởi src/ml/explain_risk.py)
    const reasonInfo = {
        low_scores: { short: "Điểm thấp", icon: "fa-arrow-trend-down" },
        few_submissions: { short: "Nộp ít bài", icon: "fa-file-circle-xmark" },
        late_submissions: { short: "Nộp bài trễ", icon: "fa-clock" },
        low_engagement: { short: "Ít tương tác", icon: "fa-computer-mouse" },
        inactive_recently: { short: "Ngừng truy cập", icon: "fa-user-clock" },
        study_history: { short: "Lịch sử học tập", icon: "fa-clock-rotate-left" },
        demographics: { short: "Nhân khẩu học", icon: "fa-users" },
        course: { short: "Đặc thù học phần", icon: "fa-book" }
    };
    const NO_REASON = "__none__";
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

    function formatMetric(value, digits) {
        const number = Number(value);
        return value === null || value === undefined || !Number.isFinite(number)
            ? "—"
            : number.toLocaleString("vi-VN", { minimumFractionDigits: digits, maximumFractionDigits: digits });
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

    function element(tag, className, text) {
        const node = document.createElement(tag);
        if (className) node.className = className;
        if (text !== undefined) node.textContent = text;
        return node;
    }

    function icon(name) {
        return element("i", `fa-solid ${name}`);
    }

    function appendTextCell(row, value) {
        const cell = document.createElement("td");
        cell.textContent = value;
        row.append(cell);
        return cell;
    }

    function reasonsOf(prediction) {
        return [1, 2, 3]
            .filter((n) => prediction[`reason_${n}`])
            .map((n) => ({
                code: prediction[`reason_${n}`],
                label: prediction[`reason_${n}_label`],
                detail: prediction[`reason_${n}_detail`],
                contribution: Number(prediction[`reason_${n}_contribution`]) || 0
            }));
    }

    function isFlagged(prediction) {
        return prediction.predicted_risk_level === "High" || prediction.predicted_risk_level === "Medium";
    }

    // ------------------------------------------------------------------ thẻ tổng quan

    function renderLevelCards(rows) {
        const total = rows.length || 1;
        Object.keys(levelNames).forEach((level) => {
            const count = rows.filter((row) => row.predicted_risk_level === level).length;
            setText(`ml-count-${level}`, formatNumber(count));
            setText(`ml-share-${level}`, `${formatPercent(count / total)} số lượt học`);
        });
    }

    function syncActiveControls() {
        document.querySelectorAll(".ml-level-card").forEach((card) => {
            card.classList.toggle("active", card.dataset.level === levelFilter.value);
        });
        document.querySelectorAll(".ml-reason-item").forEach((item) => {
            item.classList.toggle("active", item.dataset.reason === reasonFilter.value);
        });
    }

    document.querySelectorAll(".ml-level-card").forEach((card) => {
        card.addEventListener("click", function () {
            levelFilter.value = levelFilter.value === card.dataset.level ? "" : card.dataset.level;
            applyFilters();
        });
    });

    // ------------------------------------------------------------------ nguyên nhân cảnh báo

    function renderReasonSummary(rows) {
        const flagged = rows.filter(isFlagged);
        const groups = {};
        flagged.forEach((row) => {
            const code = row.reason_1 || NO_REASON;
            if (!groups[code]) {
                groups[code] = {
                    code,
                    label: row.reason_1_label || "Không có lý do nổi bật",
                    action: row.suggested_action,
                    count: 0
                };
            }
            groups[code].count += 1;
        });
        const items = Object.values(groups).sort((left, right) => right.count - left.count);

        const container = document.getElementById("ml-reason-summary");
        container.replaceChildren();
        if (!items.length) {
            container.append(element("p", "ml-muted", "Chưa có dữ liệu lý do. Chạy src/ml/explain_risk.py."));
            return;
        }
        items.forEach((item) => {
            const share = item.count / (flagged.length || 1);
            const button = element("button", "ml-reason-item");
            button.type = "button";
            button.dataset.reason = item.code;

            const iconBox = element("span", "ml-reason-icon");
            iconBox.append(icon((reasonInfo[item.code] || {}).icon || "fa-circle-question"));

            const body = element("span");
            const head = element("span", "ml-reason-head");
            const count = element("span", "", `${formatNumber(item.count)} `);
            count.append(element("small", "", `học viên · ${formatPercent(share)}`));
            head.append(element("strong", "", item.label), count);
            const bar = element("div", "ml-reason-bar");
            const fill = element("div");
            fill.style.width = `${Math.max(share * 100, 1.5)}%`;
            bar.append(fill);
            body.append(head, bar);
            if (item.action) {
                const action = element("div", "ml-reason-action");
                action.append(icon("fa-hand-holding-heart"), document.createTextNode(item.action));
                body.append(action);
            }
            button.append(iconBox, body);
            button.addEventListener("click", function () {
                reasonFilter.value = reasonFilter.value === item.code ? "" : item.code;
                applyFilters();
            });
            container.append(button);

            const option = document.createElement("option");
            option.value = item.code;
            option.textContent = item.label;
            reasonFilter.append(option);
        });
    }

    // ------------------------------------------------------------------ độ tin cậy mô hình

    function renderReport(report) {
        const meta = report.metadata || {};
        const metrics = report.test_metrics || {};
        const cm = metrics.confusion_matrix || {};
        const caught = (cm.tp || 0) + (cm.fn || 0);
        const flagged = (cm.tp || 0) + (cm.fp || 0);

        setText(
            "ml-model-meta",
            `${report.selected_model || meta.model_name || "Mô hình"}, dự báo tại ngày ${meta.cutoff_day ?? "—"} của khóa học. `
            + `Đánh giá trên ${formatNumber(metrics.n)} học viên mô hình chưa từng thấy.`
        );

        const tiles = document.getElementById("ml-trust-tiles");
        tiles.replaceChildren();
        [
            {
                name: "Bắt được ca thật", term: "Recall", value: metrics.recall,
                text: `Phát hiện ${formatNumber(cm.tp)}/${formatNumber(caught)} học viên thực sự không hoàn thành.`
            },
            {
                name: "Cảnh báo đúng", term: "Precision", value: metrics.precision,
                text: `${formatNumber(cm.tp)}/${formatNumber(flagged)} học viên bị cảnh báo đúng là có nguy cơ.`
            },
            {
                name: "Điểm tổng hợp", term: "F1-score", value: metrics.f1,
                text: report.f1_target
                    ? `Chỉ tiêu dự án ≥ ${formatMetric(report.f1_target, 2)}: ${report.f1_target_met ? "đạt" : "chưa đạt"}.`
                    : "Cân bằng giữa bắt đúng và cảnh báo nhầm."
            },
            {
                name: "Khả năng phân biệt", term: "ROC-AUC", value: metrics.roc_auc,
                text: "Xác suất mô hình xếp một học viên có nguy cơ cao hơn một học viên an toàn."
            }
        ].forEach((tile) => {
            const box = element("div", "ml-trust-tile");
            const top = element("div", "ml-trust-top");
            const label = element("span", "", tile.name);
            label.append(element("small", "", tile.term));
            top.append(label, element("strong", "", formatPercent(tile.value)));
            const meter = element("div", `ml-trust-meter${Number(tile.value) >= 0.75 ? " good" : ""}`);
            const fill = element("div");
            fill.style.width = `${Math.min(100, (Number(tile.value) || 0) * 100)}%`;
            meter.append(fill);
            box.append(top, meter, element("p", "", tile.text));
            tiles.append(box);
        });

        const warning = document.getElementById("ml-data-warning");
        warning.replaceChildren(
            icon("fa-triangle-exclamation"),
            element("span", "", "Các chỉ số trên tính trên dữ liệu mô phỏng nên cao hơn thực tế. "
                + "Trên bộ OULAD gốc (25.130 học viên), cùng phương pháp đạt F1 ≈ 72% và ROC-AUC ≈ 85% tại ngày 90.")
        );
        warning.hidden = false;

        const confusion = document.getElementById("ml-confusion");
        confusion.replaceChildren();
        [
            ["ok", cm.tp, "Cảnh báo đúng", "có nguy cơ và được cảnh báo"],
            ["bad", cm.fn, "Bỏ sót", "có nguy cơ nhưng không được cảnh báo"],
            ["bad", cm.fp, "Cảnh báo nhầm", "hoàn thành nhưng bị cảnh báo"],
            ["ok", cm.tn, "Đúng là an toàn", "hoàn thành và không bị cảnh báo"]
        ].forEach(([kind, value, title, hint]) => {
            const cell = element("div", `ml-confusion-cell ${kind}`);
            cell.append(element("strong", "", formatNumber(value)), element("span", "", `${title}: ${hint}`));
            confusion.append(cell);
        });

        const curve = document.getElementById("ml-early-warning");
        curve.replaceChildren();
        (report.early_warning_curve || []).forEach((point) => {
            const row = element("div", `ml-bar-row${point.cutoff_day === meta.cutoff_day ? " selected" : ""}`);
            row.title = `Mô hình tốt nhất: ${point.best_model}`;
            const track = element("div", "ml-bar-track");
            const fill = element("div", "ml-bar-fill");
            fill.style.width = `${Math.max(0, Number(point.f1) || 0) * 100}%`;
            track.append(fill);
            row.append(element("span", "", `Ngày ${point.cutoff_day}`), track, element("span", "", formatMetric(point.f1, 2)));
            curve.append(row);
        });

        const calibrationNames = { none: "Không hiệu chỉnh", sigmoid: "Sigmoid (Platt)", isotonic: "Isotonic" };
        const calibrationBody = document.getElementById("ml-calibration-rows");
        calibrationBody.replaceChildren();
        const selected = (report.calibration || {}).selected;
        ((report.calibration || {}).comparison || []).forEach((item) => {
            const row = calibrationBody.insertRow();
            const name = appendTextCell(row, `${calibrationNames[item.method] || item.method}${item.method === selected ? " (đang dùng)" : ""}`);
            if (item.method === selected) name.style.fontWeight = "700";
            appendTextCell(row, formatMetric(item.test_brier, 4));
            appendTextCell(row, formatMetric(item.test_log_loss, 4));
            appendTextCell(row, formatMetric(item.test_f1, 3));
        });

        setText(
            "ml-data-note",
            `Phiên bản ${meta.model_version || "—"}, ngưỡng quyết định ${formatMetric(meta.decision_threshold, 2)}. `
            + "Chỉ số tính trên tập test tách riêng (20%). Xác suất trong danh sách là out-of-fold: mỗi học viên được dự báo "
            + "bởi mô hình chưa từng thấy học viên đó. Chi tiết: docs/AI_ML_DU_BAO_NGUY_CO.md (mục 5, 6 và 9)."
        );
    }

    // ------------------------------------------------------------------ kiểm chứng mô hình

    const featureNames = {
        asm_avg_score: "Điểm trung bình bài đánh giá",
        asm_min_score: "Điểm thấp nhất",
        asm_weighted_score: "Điểm có trọng số",
        asm_submitted: "Số bài đã nộp",
        asm_submit_rate: "Tỷ lệ nộp bài",
        asm_late_count: "Số bài nộp trễ",
        asm_avg_delay_days: "Số ngày trễ trung bình",
        vle_total_clicks: "Tổng lượt truy cập",
        vle_active_days: "Số ngày hoạt động",
        vle_n_records: "Số bản ghi truy cập",
        vle_clicks_per_day: "Lượt truy cập mỗi ngày hoạt động",
        vle_last_active_day: "Ngày truy cập gần nhất",
        num_of_prev_attempts: "Số lần học lại",
        studied_credits: "Số tín chỉ đang học",
        gender: "Giới tính",
        region: "Khu vực",
        highest_education: "Trình độ học vấn",
        imd_band: "Mức thu nhập khu vực (IMD)",
        age_band: "Nhóm tuổi",
        disability: "Khuyết tật",
        code_module: "Học phần"
    };
    const outcomeNames = {
        Fail: ["Không đạt (Fail)", "positive"],
        Withdrawn: ["Bỏ học (Withdrawn)", "positive"],
        Pass: ["Đạt (Pass)", "negative"],
        Distinction: ["Xuất sắc (Distinction)", "negative"]
    };

    function featureLabel(code) {
        if (featureNames[code]) return featureNames[code];
        if (code.startsWith("vle_clicks_")) return `Lượt truy cập loại "${code.slice(11)}"`;
        return code;
    }

    function inlineBar(value, max) {
        const wrap = element("div", "ml-inline-bar");
        const track = element("div", "ml-bar-track");
        const fill = element("div", "ml-bar-fill");
        fill.style.width = `${Math.max(0, Math.min(100, ((Number(value) || 0) / (max || 1)) * 100))}%`;
        track.append(fill);
        wrap.append(track, element("span", "", formatMetric(value, 3)));
        return wrap;
    }

    function renderRealOulad(report) {
        const real = report.real_oulad;
        const target = Number(report.f1_target) || 0.75;
        const chart = document.getElementById("ml-real-chart");
        const body = document.getElementById("ml-real-rows");
        chart.replaceChildren();
        body.replaceChildren();
        if (!real || !Array.isArray(real.results) || !real.results.length) {
            const row = body.insertRow();
            const cell = row.insertCell();
            cell.colSpan = 8;
            cell.className = "ml-muted";
            cell.textContent = "Chưa chạy thí nghiệm. Chạy src/ml/experiments/real_oulad_experiment.py.";
            return;
        }
        // Trục F1 từ 0,6 đến 0,8 (giới hạn trên tự nới ra nếu có giá trị lớn hơn)
        const base = 0.6;
        const ceiling = Math.max(0.8, ...real.results.map((item) => Number((item.final_test_metrics || {}).f1) || 0));
        const toHeight = (value) => Math.max(14, Math.min(100, (value - base) / (ceiling - base) * 90));
        real.results.forEach((item) => {
            const metrics = item.final_test_metrics || {};
            const f1 = Number(metrics.f1) || 0;
            const met = f1 >= target;
            const column = element("div", `ml-column${met ? " met" : ""}${item.cutoff_day === 90 ? " selected" : ""}`);
            const bar = element("div", "ml-column-bar");
            bar.style.height = `${toHeight(f1)}%`;
            bar.append(element("span", "ml-column-value", formatMetric(f1, 3)));
            column.append(bar,
                element("span", "ml-column-label", `Ngày ${item.cutoff_day}`));
            column.title = `${item.best_model} + ${item.calibration}`;
            chart.append(column);

            const row = body.insertRow();
            if (item.cutoff_day === 90) row.className = "highlight";
            appendTextCell(row, String(item.cutoff_day));
            appendTextCell(row, formatNumber(item.n_scope));
            appendTextCell(row, formatMetric(metrics.f1, 3));
            appendTextCell(row, formatMetric(metrics.precision, 3));
            appendTextCell(row, formatMetric(metrics.recall, 3));
            appendTextCell(row, formatMetric(metrics.roc_auc, 3));
            appendTextCell(row, formatMetric(item.rule_baseline_test_f1, 3));
            const pillCell = row.insertCell();
            pillCell.append(element("span", `ml-pill ${met ? "ok" : "no"}`, met ? "Đạt" : "Chưa đạt"));
        });
        const line = element("div", "ml-target-line");
        line.style.bottom = `${toHeight(target)}%`;
        line.append(element("span", "", `F1 ${formatMetric(target, 2)}`));
        chart.append(line);

        const day90 = real.results.find((item) => item.cutoff_day === 90);
        const simulated = (report.test_metrics || {}).f1;
        setText(
            "ml-real-note",
            day90
                ? `${real.dataset || "OULAD gốc"}. Tại ngày 90: F1 ${formatMetric(day90.final_test_metrics.f1, 3)} trên dữ liệu thật, `
                  + `so với ${formatMetric(simulated, 3)} trên dữ liệu mô phỏng; mô hình vẫn gần gấp đôi luật đơn giản `
                  + `(${formatMetric(day90.rule_baseline_test_f1, 3)}). Học viên đã rút trước ngày dự báo được loại khỏi đánh giá. `
                  + "Trục F1 của biểu đồ bắt đầu từ 0,6."
                : real.dataset || ""
        );
    }

    function renderModelComparison(report) {
        const body = document.getElementById("ml-model-rows");
        body.replaceChildren();
        const rows = report.model_comparison || [];
        const max = Math.max(...rows.map((row) => Number(row.test_f1) || 0), 0.01);
        rows.forEach((item) => {
            const row = body.insertRow();
            const name = String(item.model || "");
            if (name.includes("mô hình cuối")) row.className = "highlight";
            if (name.startsWith("RuleBaseline")) row.className = "baseline";
            appendTextCell(row, name.startsWith("RuleBaseline") ? "Luật đơn giản (không dùng ML)" : name);
            appendTextCell(row, formatMetric(item.cv_f1, 3));
            row.insertCell().append(inlineBar(item.test_f1, max));
            appendTextCell(row, formatMetric(item.test_precision, 3));
            appendTextCell(row, formatMetric(item.test_recall, 3));
            appendTextCell(row, formatMetric(item.test_roc_auc, 3));
        });
    }

    function renderFeatures(report) {
        const container = document.getElementById("ml-feature-bars");
        container.replaceChildren();
        const features = (report.top_features || []).slice(0, 10);
        const max = Math.max(...features.map((item) => Number(item.importance_mean) || 0), 1e-6);
        features.forEach((item) => {
            const row = element("div", "ml-bar-row");
            const label = element("span", "", featureLabel(item.feature));
            label.append(element("small", "", item.feature));
            const track = element("div", "ml-bar-track");
            const fill = element("div", "ml-bar-fill");
            fill.style.width = `${Math.max(1, (Number(item.importance_mean) || 0) / max * 100)}%`;
            track.append(fill);
            row.append(label, track, element("span", "", formatMetric(item.importance_mean, 4)));
            container.append(row);
        });
    }

    function renderOutcomes(report) {
        const container = document.getElementById("ml-outcome-bars");
        container.replaceChildren();
        const simulated = report.test_recall_by_final_result || {};
        const realDay90 = ((report.real_oulad || {}).results || []).find((item) => item.cutoff_day === 90) || {};
        const real = realDay90.test_detection_rate_by_final_result || {};
        Object.entries(outcomeNames).forEach(([key, [label, kind]]) => {
            const box = element("div", `ml-outcome ${kind}`);
            box.append(element("h5", "", label),
                element("small", "", kind === "positive" ? "Cần được cảnh báo" : "Không nên bị cảnh báo"));
            [["Mô phỏng", simulated[key]], ["OULAD gốc", real[key]]].forEach(([name, value]) => {
                if (value === undefined || value === null) return;
                const row = element("div", "ml-bar-row");
                const track = element("div", "ml-bar-track");
                const fill = element("div", "ml-bar-fill");
                fill.style.width = `${Math.max(0, Number(value) * 100)}%`;
                track.append(fill);
                row.append(element("span", "", name), track, element("span", "", formatPercent(value)));
                box.append(row);
            });
            container.append(box);
        });
    }

    function renderValidation(report) {
        renderRealOulad(report);
        renderModelComparison(report);
        renderFeatures(report);
        renderOutcomes(report);
    }

    document.querySelectorAll(".ml-tab").forEach((tab) => {
        tab.addEventListener("click", function () {
            document.querySelectorAll(".ml-tab").forEach((other) => {
                const active = other === tab;
                other.classList.toggle("active", active);
                other.setAttribute("aria-selected", active ? "true" : "false");
            });
            document.querySelectorAll(".ml-tab-panel").forEach((panel) => {
                panel.hidden = panel.dataset.panel !== tab.dataset.tab;
            });
        });
    });

    // ------------------------------------------------------------------ bảng học viên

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

    function buildDetailRow(prediction) {
        const row = element("tr", "ml-detail-row");
        const cell = row.insertCell();
        cell.colSpan = columnCount;
        const box = element("div", "ml-detail");

        const level = prediction.predicted_risk_level;
        const unscored = level === "Insufficient Data" || Number(prediction.has_behaviour_data) === 0;
        const left = element("div");
        left.append(element("h5", "", unscored
            ? "Vì sao chưa có dự báo?"
            : isFlagged(prediction) ? "Vì sao mô hình cảnh báo?" : "Yếu tố làm tăng nguy cơ (chưa đến mức cảnh báo)"));
        const reasons = unscored ? [] : reasonsOf(prediction);
        if (unscored) {
            left.append(element("p", "ml-detail-text",
                `Đến ngày ${prediction.cutoff_day ?? 90} của khóa học, học viên chưa có lượt truy cập hệ thống học tập `
                + "và chưa nộp bài đánh giá nào, nên mô hình không đủ dữ liệu để dự báo."));
        } else if (!reasons.length) {
            left.append(element("p", "ml-detail-text", "Không có yếu tố nào làm tăng nguy cơ đáng kể so với học viên hoàn thành điển hình."));
        }
        reasons.forEach((reason) => {
            const line = element("div", "ml-detail-reason");
            const text = element("div");
            text.append(element("strong", "", reason.label), element("span", "", reason.detail || ""));
            const impact = element("div", "ml-impact");
            const track = element("div", "ml-bar-track");
            const fill = element("div", "ml-bar-fill");
            fill.style.width = `${Math.min(100, reason.contribution * 100)}%`;
            track.append(fill);
            impact.append(track, element("span", "", `làm tăng nguy cơ ${formatPercent(reason.contribution)}`));
            line.append(icon((reasonInfo[reason.code] || {}).icon || "fa-circle-question"), text, impact);
            left.append(line);
        });

        const right = element("div", "ml-action-box");
        right.append(element("h5", "", "Gợi ý can thiệp"));
        const action = element("div");
        if (unscored) {
            action.append(icon("fa-phone"), document.createTextNode(
                "Kiểm tra học viên còn theo học không: xác nhận tài khoản và tình trạng đăng ký, liên hệ nếu chưa bắt đầu học."));
        } else if (prediction.suggested_action) {
            action.append(icon("fa-hand-holding-heart"), document.createTextNode(prediction.suggested_action));
        } else {
            action.textContent = isFlagged(prediction)
                ? "Chưa có gợi ý."
                : "Nguy cơ thấp: chưa cần can thiệp, tiếp tục theo dõi định kỳ.";
        }
        right.append(action);

        box.append(left, right);
        cell.append(box);
        return row;
    }

    function toggleDetail(row, prediction) {
        const next = row.nextElementSibling;
        const isOpen = row.classList.contains("open");
        tableBody.querySelectorAll(".ml-detail-row").forEach((detail) => detail.remove());
        tableBody.querySelectorAll(".ml-row.open").forEach((openRow) => {
            openRow.classList.remove("open");
            openRow.setAttribute("aria-expanded", "false");
        });
        if (isOpen && next) return;
        row.classList.add("open");
        row.setAttribute("aria-expanded", "true");
        row.after(buildDetailRow(prediction));
    }

    function renderPredictions(rows) {
        tableBody.replaceChildren();
        if (!rows.length) {
            const row = tableBody.insertRow();
            const cell = row.insertCell();
            cell.colSpan = columnCount;
            cell.className = "ml-muted";
            cell.textContent = "Không tìm thấy dự báo phù hợp với bộ lọc.";
        } else {
            const first = (currentPage - 1) * pageSize;
            rows.slice(first, first + pageSize).forEach((prediction) => {
                const row = tableBody.insertRow();
                row.className = "ml-row";
                row.tabIndex = 0;
                row.setAttribute("aria-expanded", "false");
                appendTextCell(row, formatNumber(prediction.id_student));
                appendTextCell(row, prediction.code_module || "—");
                appendTextCell(row, prediction.code_presentation || "—");

                const level = prediction.predicted_risk_level || "";
                const riskCell = row.insertCell();
                const badge = element("span", `ml-risk-badge ${levelClass[level] || "unknown"}`,
                    levelNames[level] || level || "Không xác định");
                riskCell.append(badge);

                const probCell = row.insertCell();
                const probability = Number(prediction.risk_probability);
                if (Number.isFinite(probability) && prediction.risk_probability !== null) {
                    const wrap = element("div", "ml-prob");
                    const track = element("div", `ml-prob-track ${levelClass[level] || ""}`);
                    const fill = element("div");
                    fill.style.width = `${probability * 100}%`;
                    track.append(fill);
                    wrap.append(track, element("span", "", formatPercent(probability)));
                    probCell.append(wrap);
                } else {
                    probCell.textContent = "—";
                }

                appendTextCell(row, formatNumber(prediction.vle_active_days));
                appendTextCell(
                    row,
                    `${formatNumber(prediction.asm_submitted)} / ${formatNumber(prediction.asm_due)}`
                );
                appendTextCell(row, formatNumber(prediction.asm_avg_score));
                appendTextCell(row, formatNumber(prediction.vle_total_clicks));

                const reasonCell = row.insertCell();
                const reasons = reasonsOf(prediction);
                if (reasons.length) {
                    const info = reasonInfo[reasons[0].code] || {};
                    const chip = element("span", "ml-reason-chip");
                    chip.title = reasons[0].label || "";
                    chip.append(icon(info.icon || "fa-circle-question"),
                        document.createTextNode(info.short || reasons[0].label));
                    reasonCell.append(chip);
                    if (reasons.length > 1) {
                        const more = element("span", "ml-reason-chip more", `+${reasons.length - 1}`);
                        more.title = reasons.slice(1).map((reason) => reason.label).join(", ");
                        reasonCell.append(more);
                    }
                } else {
                    reasonCell.textContent = "—";
                }

                const expandCell = row.insertCell();
                expandCell.className = "ml-expand";
                expandCell.append(icon("fa-chevron-down"));

                row.addEventListener("click", () => toggleDetail(row, prediction));
                row.addEventListener("keydown", (event) => {
                    if (event.key === "Enter" || event.key === " ") {
                        event.preventDefault();
                        toggleDetail(row, prediction);
                    }
                });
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
        const reason = reasonFilter.value;
        const query = studentSearch.value.trim().toLowerCase();
        filteredPredictions = predictions.filter((prediction) => {
            const matchesLevel = !level || prediction.predicted_risk_level === level;
            const matchesModule = !module || prediction.code_module === module;
            const matchesReason = !reason || (reason === NO_REASON
                ? isFlagged(prediction) && !prediction.reason_1
                : prediction.reason_1 === reason);
            const matchesStudent = !query
                || String(prediction.id_student || "").toLowerCase().includes(query);
            return matchesLevel && matchesModule && matchesReason && matchesStudent;
        });
        currentPage = 1;
        syncActiveControls();
        renderPredictions(filteredPredictions);
    }

    levelFilter.addEventListener("change", applyFilters);
    moduleFilter.addEventListener("change", applyFilters);
    reasonFilter.addEventListener("change", applyFilters);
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
            renderLevelCards(predictions);
            renderReasonSummary(predictions);
            applyFilters();
        })
        .catch((error) => showError("ml-prediction-error", `Không tải được danh sách dự báo: ${error.message}`))
        .finally(() => {
            document.getElementById("ml-loading-status").hidden = true;
        });

    if (root.dataset.reportUrl) {
        fetchJson(root.dataset.reportUrl)
            .then((report) => {
                renderReport(report);
                renderValidation(report);
            })
            .catch((error) => {
                setText("ml-model-meta", "Chưa có báo cáo đánh giá.");
                showError("ml-report-error", `Không tải được báo cáo mô hình: ${error.message}`);
            });
    }
});
