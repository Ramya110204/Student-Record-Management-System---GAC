document.addEventListener("DOMContentLoaded", () => {
  const dataEl = document.getElementById("dashboardChartsData");
  if (!dataEl || typeof Chart === "undefined") return;

  const chartsData = JSON.parse(dataEl.textContent);
  const container = document.getElementById("dashboardChartsContainer");
  const studentsUrl = (container && container.dataset.studentsUrl) || "/students/";

  const palette = [
    "#1e3a6d",
    "#4f46e5",
    "#0ea5e9",
    "#10b981",
    "#f59e0b",
    "#ec4899",
    "#8b5cf6",
    "#14b8a6",
    "#f97316",
    "#6366f1",
  ];

  const navigateWithParam = (baseUrl, paramName, paramValue) => {
    if (paramValue === undefined || paramValue === null || paramValue === "") return;
    const sep = baseUrl.includes("?") ? "&" : "?";
    window.location.href = `${baseUrl}${sep}${encodeURIComponent(paramName)}=${encodeURIComponent(paramValue)}`;
  };

  const makeChart = (canvasId, type, labels, data, options = {}) => {
    const ctx = document.getElementById(canvasId);
    if (!ctx) return;
    const hasData = Array.isArray(data) && data.length > 0;
    const chartOptions = {
      responsive: true,
      maintainAspectRatio: false,
      plugins: {
        legend: {
          display: options.showLegend !== undefined ? options.showLegend : type !== "bar",
          position: "bottom",
        },
      },
      ...(options.extra || {}),
    };

    if (typeof options.onElementClick === "function" && hasData) {
      chartOptions.onHover = (event, elements) => {
        if (event.native && event.native.target) {
          event.native.target.style.cursor = elements.length ? "pointer" : "default";
        }
      };
      chartOptions.onClick = (_event, elements) => {
        if (!elements || !elements.length) return;
        const index = elements[0].index;
        options.onElementClick(index);
      };
    }

    new Chart(ctx, {
      type,
      data: {
        labels: labels.length ? labels : ["No Data"],
        datasets: [
          {
            label: options.datasetLabel || "Count",
            data: hasData ? data : [0],
            backgroundColor: options.colors || palette,
            borderColor: options.borderColor || "#4f46e5",
            borderWidth: type === "line" ? 2 : 1,
            tension: 0.3,
            fill: type === "line",
          },
        ],
      },
      options: chartOptions,
    });
  };

  const deptMax = Math.max(0, ...(chartsData.department.data || [0]));
  const deptSuggestedMax = Math.max(60, Math.ceil(deptMax / 10) * 10);

  makeChart(
    "deptChart",
    "bar",
    chartsData.department.labels,
    chartsData.department.data,
    {
      datasetLabel: "Students",
      showLegend: false,
      extra: {
        scales: {
          y: {
            beginAtZero: true,
            min: 0,
            suggestedMax: deptSuggestedMax,
            ticks: {
              stepSize: 10,
              precision: 0,
            },
          },
        },
      },
      onElementClick: (idx) => {
        const deptId = chartsData.department.ids && chartsData.department.ids[idx];
        navigateWithParam(studentsUrl, "department", deptId);
      },
    }
  );

  makeChart(
    "ugPgChart",
    "doughnut",
    chartsData.ug_pg.labels,
    chartsData.ug_pg.data,
    {
      colors: ["#1e3a6d", "#4f46e5"],
      onElementClick: (idx) => {
        const level = chartsData.ug_pg.levels && chartsData.ug_pg.levels[idx];
        navigateWithParam(studentsUrl, "academic_level", level);
      },
    }
  );
});
