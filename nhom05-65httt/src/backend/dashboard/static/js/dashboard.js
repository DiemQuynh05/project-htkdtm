document.addEventListener("DOMContentLoaded", function () {
    if (typeof Chart === "undefined") return;

    const completionCanvas = document.getElementById("completionChart");
    if (completionCanvas) {
        const completionData = JSON.parse(
            document.getElementById("completion-chart-data").textContent
        );
        new Chart(completionCanvas, {
            type: "line",
            data: {
                labels: completionData.labels,
                datasets: [{
                    label: "Tỷ lệ hoàn thành",
                    data: completionData.values,
                    borderColor: "#356ae6",
                    backgroundColor: "rgba(53,106,230,.10)",
                    fill: true,
                    tension: .32,
                    pointRadius: 4,
                    pointHoverRadius: 6,
                    pointBackgroundColor: "#fff",
                    pointBorderWidth: 2
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                interaction: { intersect: false, mode: "index" },
                plugins: {
                    legend: { display: false },
                    tooltip: { callbacks: { label: item => ` Hoàn thành: ${item.formattedValue}%` } }
                },
                scales: {
                    x: { grid: { display: false }, border: { display: false } },
                    y: {
                        beginAtZero: true,
                        max: 100,
                        border: { display: false },
                        grid: { color: "#eef1f6" },
                        ticks: { stepSize: 20, callback: value => value + "%" }
                    }
                }
            }
        });
    }

    const sectorCanvas = document.getElementById("sectorChart");
    if (sectorCanvas) {
        const courseData = JSON.parse(
            document.getElementById("course-completion-data").textContent
        );
        new Chart(sectorCanvas, {
            type: "bar",
            data: {
                labels: courseData.labels,
                datasets: [{
                    label: "Lượt hoàn thành",
                    data: courseData.values,
                    backgroundColor: ["#356ae6", "#5d87ed", "#81a2f2", "#a3baf5", "#c3d1fa", "#7a62dc"],
                    borderRadius: 6,
                    borderSkipped: false,
                    barThickness: 18
                }]
            },
            options: {
                indexAxis: "y",
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: { display: false },
                    tooltip: { callbacks: { label: item => ` ${item.formattedValue} lượt hoàn thành` } }
                },
                scales: {
                    x: { beginAtZero: true, grid: { color: "#eef1f6" }, border: { display: false } },
                    y: { grid: { display: false }, border: { display: false } }
                }
            }
        });
    }
});
