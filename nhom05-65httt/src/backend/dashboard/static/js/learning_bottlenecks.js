(() => {
    const form = document.getElementById("learning-bottlenecks-form");
    if (!form) return;

    const button = document.getElementById("learning-bottlenecks-submit");
    const status = document.getElementById("learning-bottlenecks-status");
    const feedbackResults = document.getElementById("feedback-bottlenecks-results");
    const assessmentResults = document.getElementById("assessment-bottlenecks-results");

    function element(tagName, className, text) {
        const node = document.createElement(tagName);
        if (className) node.className = className;
        if (text !== undefined) node.textContent = text;
        return node;
    }

    function showEmpty(container, message) {
        container.replaceChildren(element("p", "learning-bottlenecks-empty", message));
    }

    function renderFeedback(feedback) {
        if (!feedback.sample_size) {
            showEmpty(feedbackResults, "Không có phản hồi dưới 4 sao để phân tích.");
            return;
        }
        if (!feedback.topics.length) {
            showEmpty(feedbackResults, `Đã phân tích ${feedback.sample_size} phản hồi; chưa phát hiện chủ đề nghẽn rõ ràng.`);
            return;
        }

        const fragment = document.createDocumentFragment();
        const sampleNote = element(
            "p",
            "learning-bottlenecks-empty",
            `Phân loại ${feedback.sample_size} phản hồi dưới 4 sao. Một phản hồi có thể thuộc nhiều chủ đề.`,
        );
        fragment.append(sampleNote);
        for (const topic of feedback.topics) {
            const card = element("article", "learning-bottleneck-topic");
            const heading = element("div", "learning-bottleneck-topic-title");
            heading.append(
                element("strong", "", topic.label),
                element("span", "learning-bottleneck-count", `${topic.review_count} lượt nhắc`),
            );
            card.append(heading);
            card.append(element("p", "learning-bottleneck-recommendation", topic.recommendation));
            for (const evidence of topic.evidence) {
                card.append(element("blockquote", "learning-bottleneck-evidence", `“${evidence}”`));
            }
            if (topic.courses.length) {
                const courses = topic.courses
                    .map((course) => `${course.name} (${course.review_count})`)
                    .join(" · ");
                card.append(element("p", "learning-bottleneck-course", `Khóa học được nhắc: ${courses}`));
            }
            fragment.append(card);
        }
        feedbackResults.replaceChildren(fragment);
    }

    function renderAssessments(learningOutcomes) {
        if (!learningOutcomes.results.length) {
            showEmpty(
                assessmentResults,
                `Chưa có nhóm bài đánh giá với ít nhất ${learningOutcomes.minimum_submissions} bài đã chấm điểm.`,
            );
            return;
        }

        const table = element("table", "learning-bottlenecks-table");
        const head = element("thead");
        const headerRow = element("tr");
        for (const label of ["Học phần / bài", "Không đạt", "Bài đã chấm"]) {
            headerRow.append(element("th", "", label));
        }
        head.append(headerRow);
        table.append(head);

        const body = element("tbody");
        for (const result of learningOutcomes.results) {
            const row = element("tr");
            const assessment = element("td");
            assessment.append(
                element("strong", "", `${result.module} · ${result.assessment_type}`),
            );
            if (result.small_sample) {
                assessment.append(element("small", "learning-bottleneck-small-sample", "Mẫu còn nhỏ"));
            }
            row.append(assessment);

            const rate = element("td");
            rate.append(
                element("span", "learning-bottleneck-rate", `${result.failure_rate_pct}%`),
                element("small", "learning-bottleneck-course", `${result.fail_count} bài không đạt`),
            );
            row.append(
                rate,
                element("td", "", String(result.submission_count)),
            );
            body.append(row);
        }
        table.append(body);
        assessmentResults.replaceChildren(element("div", "learning-bottlenecks-table-wrap"));
        assessmentResults.firstElementChild.append(table);
    }

    form.addEventListener("submit", async (event) => {
        event.preventDefault();
        const csrfToken = form.querySelector("[name=csrfmiddlewaretoken]").value;
        button.disabled = true;
        button.querySelector("span").textContent = "Đang phân tích…";
        status.dataset.state = "loading";
        status.textContent = "Đang phân loại phản hồi bằng LLM và tổng hợp kết quả bài đánh giá…";

        try {
            const response = await fetch(form.dataset.analysisUrl, {
                method: "POST",
                credentials: "same-origin",
                headers: {
                    "Content-Type": "application/json",
                    "X-CSRFToken": csrfToken,
                },
                body: "{}",
            });
            const data = await response.json();
            if (!response.ok) {
                throw new Error(data.detail || data.error || "Không thể phân tích điểm nghẽn.");
            }

            renderFeedback(data.feedback);
            renderAssessments(data.learning_outcomes);
            status.dataset.state = "success";
            status.textContent = "Đã hoàn tất. Số lượt nhắc được đếm trên mẫu phản hồi đã phân tích; tỷ lệ không đạt tính từ các bài đã có điểm.";
        } catch (error) {
            status.dataset.state = "error";
            status.textContent = error.message;
        } finally {
            button.disabled = false;
            button.querySelector("span").textContent = "Phân tích điểm nghẽn";
        }
    });
})();
