// Bổ sung cho trang Phân tích Skill Gap: xu hướng theo tháng, nhu cầu theo ngành,
// xu hướng toàn cầu (WEF) và chi tiết từng kỹ năng khi bấm vào dòng của bảng.
// Dữ liệu sinh bởi src/skill_gap/run_skill_gap.py (Nguyễn Anh Quân).
document.addEventListener("DOMContentLoaded", function () {
    const root = document.getElementById("skill-gap-dashboard");
    if (!root || !root.dataset.detailsUrl) return;

    const palette = ["#000080", "#0069ba", "#1fba00", "#e0a134", "#7556d8", "#d65252", "#16965c", "#8a94a5"];
    const trendNames = {
        Increasing: "Đang tăng",
        Stable: "Ổn định",
        Decreasing: "Đang giảm",
        Insufficient: "Chưa đủ dữ liệu để kết luận"
    };
    const levelNames = {
        "Very High": "Rất cao", High: "Cao", Moderate: "Trung bình", Medium: "Trung bình",
        Low: "Thấp", Declining: "Suy giảm", Unknown: "Chưa rõ", Emerging: "Mới nổi"
    };
    const categoryNames = {
        "Emerging Jobs": "Nghề mới nổi",
        "Core Skills": "Kỹ năng cốt lõi",
        "Technology Adoption": "Công nghệ được áp dụng",
        "Declining Jobs": "Nghề đang suy giảm"
    };
    const svgNs = "http://www.w3.org/2000/svg";
    let skills = {};
    let monthly = [];
    let byIndustry = [];
    let selectedSkills = [];

    function el(tag, className, text) {
        const node = document.createElement(tag);
        if (className) node.className = className;
        if (text !== undefined && text !== null) node.textContent = text;
        return node;
    }

    function icon(name) {
        return el("i", `fa-solid ${name}`);
    }

    function svg(tag, attrs) {
        const node = document.createElementNS(svgNs, tag);
        Object.entries(attrs || {}).forEach(([key, value]) => node.setAttribute(key, value));
        return node;
    }

    function pct(value, digits) {
        const number = Number(value);
        return Number.isFinite(number)
            ? `${(number * 100).toLocaleString("vi-VN", { maximumFractionDigits: digits === undefined ? 1 : digits })}%`
            : "—";
    }

    async function getJson(url) {
        const response = await fetch(url, { credentials: "same-origin", headers: { Accept: "application/json" } });
        const data = await response.json();
        if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
        return data;
    }

    // ------------------------------------------------------------------ biểu đồ đường

    function seriesOf(skill) {
        return monthly.filter((row) => row.skill === skill).sort((a, b) => a.month.localeCompare(b.month));
    }

    function drawLineChart(container, series, options) {
        const width = options.width || 640;
        const height = options.height || 240;
        const pad = options.pad || { top: 12, right: 28, bottom: 28, left: 42 };
        const months = [...new Set(series.flatMap((item) => item.points.map((p) => p.month)))].sort();
        const maxValue = Math.max(0.01, ...series.flatMap((item) => item.points.map((p) => Number(p.share) || 0)));
        const yMax = Math.ceil(maxValue * 20) / 20; // làm tròn lên bội số 5%
        const x = (i) => pad.left + (months.length > 1 ? i * (width - pad.left - pad.right) / (months.length - 1) : 0);
        const y = (v) => pad.top + (1 - v / yMax) * (height - pad.top - pad.bottom);

        const chart = svg("svg", { viewBox: `0 0 ${width} ${height}`, role: "img", class: "sgi-svg" });
        if (options.label) chart.setAttribute("aria-label", options.label);
        if (options.axes !== false) {
            for (let i = 0; i <= 4; i += 1) {
                const value = (yMax / 4) * i;
                chart.append(svg("line", { x1: pad.left, x2: width - pad.right, y1: y(value), y2: y(value), class: "sgi-grid-line" }));
                const label = svg("text", { x: pad.left - 6, y: y(value) + 3, class: "sgi-axis", "text-anchor": "end" });
                label.textContent = pct(value, 0);
                chart.append(label);
            }
            months.forEach((month, i) => {
                const label = svg("text", { x: x(i), y: height - 8, class: "sgi-axis", "text-anchor": "middle" });
                label.textContent = month;
                chart.append(label);
            });
        }
        series.forEach((item) => {
            const points = item.points.map((p) => [x(months.indexOf(p.month)), y(Number(p.share) || 0)]);
            if (!points.length) return;
            chart.append(svg("polyline", {
                points: points.map((p) => p.join(",")).join(" "),
                fill: "none", stroke: item.color, "stroke-width": options.strokeWidth || 2.5,
                "stroke-linejoin": "round", "stroke-linecap": "round"
            }));
            if (options.dots !== false) {
                item.points.forEach((p, i) => {
                    const dot = svg("circle", { cx: points[i][0], cy: points[i][1], r: 3.5, fill: item.color });
                    const title = svg("title");
                    title.textContent = `${item.name} · ${p.month}: ${pct(p.share)} (${p.frequency} tin)`;
                    dot.append(title);
                    chart.append(dot);
                });
            }
        });
        container.replaceChildren(chart);
    }

    function renderTrendChart() {
        const container = document.getElementById("sgi-trend-chart");
        if (!selectedSkills.length) {
            container.replaceChildren(el("p", "sg-empty-cell", "Chọn ít nhất một kỹ năng."));
            return;
        }
        drawLineChart(container, selectedSkills.map((skill) => ({
            name: skill.name, color: skill.color, points: seriesOf(skill.name)
        })), { label: "Nhu cầu kỹ năng theo tháng" });
    }

    function renderTrendChips() {
        const totals = {};
        monthly.forEach((row) => { totals[row.skill] = (totals[row.skill] || 0) + (Number(row.frequency) || 0); });
        const top = Object.entries(totals).sort((a, b) => b[1] - a[1]).slice(0, 12).map(([name]) => name);
        const colorOf = {};
        top.forEach((name, i) => { colorOf[name] = palette[i % palette.length]; });
        selectedSkills = top.slice(0, 5).map((name) => ({ name, color: colorOf[name] }));

        const chips = document.getElementById("sgi-trend-chips");
        chips.replaceChildren();
        top.forEach((name) => {
            const chip = el("button", "sgi-chip");
            chip.type = "button";
            chip.style.setProperty("--chip-color", colorOf[name]);
            const dot = el("span", "sgi-chip-dot");
            chip.append(dot, document.createTextNode(name));
            const sync = () => chip.classList.toggle("active", selectedSkills.some((s) => s.name === name));
            chip.addEventListener("click", function () {
                if (selectedSkills.some((s) => s.name === name)) {
                    selectedSkills = selectedSkills.filter((s) => s.name !== name);
                } else {
                    selectedSkills.push({ name, color: colorOf[name] });
                }
                sync();
                renderTrendChart();
            });
            sync();
            chips.append(chip);
        });
        renderTrendChart();
    }

    // ------------------------------------------------------------------ theo ngành

    function renderIndustry() {
        const select = document.getElementById("sgi-industry");
        const totals = {};
        byIndustry.forEach((row) => { totals[row.industry] = (totals[row.industry] || 0) + (Number(row.frequency) || 0); });
        const industries = Object.keys(totals).sort((a, b) => totals[b] - totals[a]);
        select.replaceChildren(...industries.map((name) => {
            const option = el("option", "", name);
            option.value = name;
            return option;
        }));
        const draw = () => {
            const container = document.getElementById("sgi-industry-bars");
            container.replaceChildren();
            const rows = byIndustry.filter((row) => row.industry === select.value)
                .sort((a, b) => b.share_in_industry - a.share_in_industry).slice(0, 8);
            const max = Math.max(0.01, ...rows.map((row) => Number(row.share_in_industry) || 0));
            rows.forEach((item) => {
                const row = el("div", "sg-priority-row");
                row.append(el("span", "sg-priority-name", item.skill));
                const track = el("span", "sg-priority-track");
                const fill = el("span", "sg-priority-fill sgi-industry-fill");
                fill.style.width = `${(Number(item.share_in_industry) || 0) / max * 100}%`;
                track.append(fill);
                row.append(track, el("span", "sg-priority-value", pct(item.share_in_industry, 0)));
                row.title = `${item.frequency} tin tuyển dụng`;
                container.append(row);
            });
        };
        select.addEventListener("change", draw);
        if (industries.length) draw();
    }

    // ------------------------------------------------------------------ xu hướng toàn cầu

    function renderGlobal(items) {
        const container = document.getElementById("sgi-global-list");
        container.replaceChildren();
        [...items].sort((a, b) => (Number(b.growth_rate_pct) || 0) - (Number(a.growth_rate_pct) || 0)).forEach((item) => {
            const growth = Number(item.growth_rate_pct) || 0;
            const up = item.direction !== "Decreasing";
            const card = el("article", `sgi-global-card ${up ? "up" : "down"}`);
            const head = el("div", "sgi-global-head");
            const title = el("div");
            title.append(el("strong", "", item.item_name), el("small", "", categoryNames[item.category] || item.category));
            const badge = el("span", "sgi-growth");
            badge.append(icon(up ? "fa-arrow-trend-up" : "fa-arrow-trend-down"),
                document.createTextNode(` ${growth > 0 ? "+" : ""}${growth.toLocaleString("vi-VN")}%`));
            head.append(title, badge);
            card.append(head);
            const meta = el("div", "sgi-global-meta",
                `Nhu cầu toàn cầu: ${levelNames[item.global_demand_level] || item.global_demand_level || "—"}`
                + ` · Liên quan Việt Nam: ${levelNames[item.vietnam_relevance] || item.vietnam_relevance || "—"}`);
            card.append(meta);
            const mapped = String(item.mapped_skills || "").split(",").map((s) => s.trim()).filter(Boolean);
            if (mapped.length) {
                const tags = el("div", "sgi-tags");
                mapped.slice(0, 6).forEach((skill) => tags.append(el("span", "sgi-tag", skill)));
                card.append(tags);
            }
            container.append(card);
        });
        if (!items.length) container.append(el("p", "sg-empty-cell", "Chưa có dữ liệu xu hướng toàn cầu."));
    }

    // ------------------------------------------------------------------ chi tiết kỹ năng

    function detailBlock(title, iconName) {
        const block = el("div", "sgi-detail-block");
        const h = el("h5");
        h.append(icon(iconName), document.createTextNode(` ${title}`));
        block.append(h);
        return block;
    }

    function buildDetail(skillName) {
        const item = skills[skillName] || {};
        const row = el("tr", "sgi-detail-row");
        const cell = row.insertCell();
        cell.colSpan = 7;
        const grid = el("div", "sgi-detail");

        const confidence = detailBlock("Vì sao độ tin cậy ở mức này?", "fa-shield-halved");
        const reasons = String(item.confidence_reasons || "").split(";").map((s) => s.trim()).filter(Boolean);
        const list = el("ul");
        (reasons.length ? reasons : ["Không có hạn chế đáng kể."]).forEach((reason) => list.append(el("li", "", reason)));
        confidence.append(list);
        if (item.scope_note) confidence.append(el("p", "sgi-muted", item.scope_note));

        const trend = detailBlock("Xu hướng nhu cầu", "fa-chart-line");
        const rel = Number(item.trend_rel_change);
        trend.append(el("p", "", `Việt Nam: ${trendNames[item.vn_trend] || item.vn_trend || "—"}`
            + (Number.isFinite(rel) && item.vn_trend !== "Insufficient" ? ` (${rel >= 0 ? "+" : ""}${pct(rel)} so với đầu kỳ)` : "")
            + `, mức nhu cầu ${levelNames[item.vn_level] || "—"}, ${pct(item.share)} tin tuyển dụng.`));
        const spark = el("div", "sgi-sparkline");
        const points = seriesOf(skillName);
        if (points.length) {
            drawLineChart(spark, [{ name: skillName, color: "#0069ba", points }],
                { width: 320, height: 90, pad: { top: 8, right: 24, bottom: 20, left: 36 }, strokeWidth: 2 });
            trend.append(spark);
        }
        const growth = Number(item.max_growth_rate_pct);
        trend.append(el("p", "", `Toàn cầu: nhu cầu ${levelNames[item.global_level] || "chưa rõ"}`
            + (item.global_direction ? `, ${trendNames[item.global_direction] || item.global_direction}` : "")
            + (Number.isFinite(growth) ? `, tăng trưởng tối đa ${growth.toLocaleString("vi-VN")}% (WEF).` : ".")));

        const training = detailBlock("Đào tạo hiện có & ngành tuyển nhiều", "fa-graduation-cap");
        const courses = String(item.courses || "").split(/[;|,]/).map((s) => s.trim()).filter(Boolean);
        training.append(el("p", "", `Mức bao phủ: ${item.coverage_status || "—"}`));
        if (courses.length) {
            const tags = el("div", "sgi-tags");
            courses.forEach((course) => tags.append(el("span", "sgi-tag", course)));
            training.append(tags);
        } else {
            training.append(el("p", "sgi-muted", "Chưa tìm thấy học phần nào dạy kỹ năng này trong phạm vi khảo sát."));
        }
        const industries = byIndustry.filter((r) => r.skill === skillName)
            .sort((a, b) => b.share_in_industry - a.share_in_industry).slice(0, 3);
        if (industries.length) {
            training.append(el("p", "sgi-subtitle", "Ngành có tỷ lệ yêu cầu cao nhất:"));
            const ul = el("ul");
            industries.forEach((r) => ul.append(el("li", "", `${r.industry}: ${pct(r.share_in_industry, 0)}`)));
            training.append(ul);
        }
        if (item.recommendation) {
            training.append(el("p", "sgi-recommend", `Khuyến nghị: ${item.recommendation}`));
        }

        grid.append(confidence, trend, training);
        cell.append(grid);
        return row;
    }

    function setupRowDetails() {
        const body = document.getElementById("sg-table-rows");
        body.addEventListener("click", function (event) {
            const row = event.target.closest("tr");
            if (!row || row.classList.contains("sgi-detail-row")) return;
            const nameNode = row.querySelector(".sg-skill-name");
            if (!nameNode) return;
            const wasOpen = row.classList.contains("sgi-open");
            body.querySelectorAll(".sgi-detail-row").forEach((detail) => detail.remove());
            body.querySelectorAll(".sgi-open").forEach((open) => open.classList.remove("sgi-open"));
            if (wasOpen) return;
            row.classList.add("sgi-open");
            row.after(buildDetail(nameNode.textContent.trim()));
        });
    }

    Promise.all([getJson(root.dataset.detailsUrl), getJson(`${root.dataset.apiUrl}?limit=500`)])
        .then(([details, analysis]) => {
            (analysis.results || []).forEach((item) => { skills[item.skill] = item; });
            monthly = details.monthly || [];
            byIndustry = details.by_industry || [];
            renderTrendChips();
            renderIndustry();
            renderGlobal(details.global_trends || []);
            setupRowDetails();
        })
        .catch((error) => {
            ["sgi-trend-chart", "sgi-industry-bars", "sgi-global-list"].forEach((id) => {
                document.getElementById(id).replaceChildren(
                    el("p", "sg-empty-cell", `Không tải được dữ liệu bổ sung: ${error.message}`));
            });
        });
});
