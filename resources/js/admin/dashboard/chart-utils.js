(() => {
  "use strict";

  const charts = new Map();

  function destroyChart(key) {
    charts.get(key)?.destroy();
    charts.delete(key);
  }

  function registerPlugins() {
    if (window.ChartDataLabels && window.Chart) {
      window.Chart.register(window.ChartDataLabels);
    }
  }

  function renderSalesFunnel(scope = document) {
    registerPlugins();
    scope.querySelectorAll("[data-sales-funnel-chart]").forEach(container => {
      const canvas = container.querySelector("canvas");
      if (!canvas || !window.Chart) return;
      const key = canvas.id || `${Date.now()}-${charts.size}`;
      destroyChart(key);
      const stages = [...container.querySelectorAll("[data-funnel-stage]")]
        .map(element => ({
          label: element.dataset.funnelLabel || "",
          value: Number(element.dataset.funnelValue) || 0,
          color: element.dataset.funnelColor || "#3478e5",
        }));
      const total = Number(container.dataset.funnelTotal) || 0;
      const unitLabel = container.dataset.funnelUnit || "";

      try {
        charts.set(key, new window.Chart(canvas, {
          type: "funnel",
          data: {
            labels: stages.map(stage => stage.label),
            datasets: [{
              data: stages.map(stage => stage.value),
              backgroundColor: stages.map(stage => stage.color),
              borderColor: "#ffffff",
              borderWidth: 3,
              spacing: 3,
            }],
          },
          options: {
            responsive: true,
            maintainAspectRatio: false,
            layout: {
              padding: {top: 12, bottom: 12, left: 8, right: 8},
            },
            plugins: {
              legend: {display: false},
              datalabels: {
                display: true,
                anchor: "center",
                align: "center",
                clamp: true,
                clip: false,
                color: "#ffffff",
                font: {
                  family: "Inter, system-ui, sans-serif",
                  size: 12,
                  weight: "800",
                },
                textStrokeColor: "rgba(15, 23, 42, 0.28)",
                textStrokeWidth: 2,
                formatter: value => `${value.toLocaleString()} ${unitLabel}`.trim(),
              },
              tooltip: {
                backgroundColor: "#172033",
                padding: 11,
                cornerRadius: 8,
                callbacks: {
                  title: items => stages[items[0]?.dataIndex]?.label || "",
                  label: context => {
                    const value = Number(context.raw) || 0;
                    const percentage = total ? value / total * 100 : 0;
                    return `${value.toLocaleString()} ${unitLabel} · ${percentage.toFixed(1)}%`.trim();
                  },
                },
              },
            },
            scales: {
              x: {display: false},
              y: {display: false},
            },
          },
        }));
        container.classList.remove("performance-chart-unavailable");
      } catch (error) {
        container.classList.add("performance-chart-unavailable");
        console.warn("Unable to render sales funnel chart.", error);
      }
    });
  }

  window.LeoChartUtils = Object.freeze({
    renderSalesFunnel,
  });
})();
