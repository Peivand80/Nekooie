/* نمودار تاریخچه قیمت (Chart.js — نسخه محلی) */
(function () {
  "use strict";
  const NK = window.NK;
  const canvas = document.getElementById("price-chart");
  if (!canvas || !window.Chart) return;
  let chart = null, symbol = canvas.dataset.symbol || "gold18", days = 7;

  const css = getComputedStyle(document.documentElement);
  const color = (v) => css.getPropertyValue(v).trim() || "#d4a017";

  let requestNumber = 0;
  const status = document.getElementById("chart-status");
  async function load() {
    const request = ++requestNumber;
    try {
      const r = await fetch(`/prices/api/history/${symbol}/?days=${days}`);
      if (!r.ok) throw new Error("history unavailable");
      const d = await r.json();
      if (request !== requestNumber) return;
      status.textContent = d.points.length < 2 ? "برای رسم نمودار این بازه هنوز دو نرخ ثبت نشده است." : (d.demo ? "تاریخچهٔ آزمایشی" : "");
      const btn = document.querySelector(`[data-chart-symbol="${symbol}"]`);
      const unitUsd = btn ? btn.dataset.unit === "usd" : false;
      const labels = d.points.map((p) => {
        const t = new Date(p.t);
        return NK.faDigits(t.toLocaleDateString("fa-IR-u-nu-latn", { month: "short", day: "numeric" }) +
          (days <= 2 ? " " + t.toLocaleTimeString("fa-IR-u-nu-latn", { hour: "2-digit", minute: "2-digit" }) : ""));
      });
      const values = d.points.map((p) => (unitUsd ? p.p : p.p / 10));
      const ctx = canvas.getContext("2d");
      const grad = ctx.createLinearGradient(0, 0, 0, canvas.clientHeight || 300);
      grad.addColorStop(0, "rgba(242,201,76,.35)");
      grad.addColorStop(1, "rgba(242,201,76,0)");
      const cfg = {
        type: "line",
        data: { labels, datasets: [{ label: d.title, data: values, borderColor: "#e2b13c", backgroundColor: grad,
          fill: true, tension: .35, pointRadius: d.points.length === 1 ? 4 : 0, pointHoverRadius: 5, borderWidth: 2.2 }] },
        options: {
          responsive: true, maintainAspectRatio: false, interaction: { mode: "index", intersect: false },
          plugins: { legend: { display: false },
            tooltip: { rtl: true, callbacks: { label: (c) => " " + NK.fmt(c.parsed.y) + (unitUsd ? " دلار" : " تومان") } } },
          scales: {
            x: { ticks: { color: color("--muted"), maxTicksLimit: 8, font: { family: "Vazirmatn" } }, grid: { display: false } },
            y: { position: "right", ticks: { color: color("--muted"), callback: (v) => NK.fmt(v), font: { family: "Vazirmatn" } },
                 grid: { color: "rgba(212,160,23,.08)" } },
          },
        },
      };
      if (chart) chart.destroy();
      chart = new window.Chart(ctx, cfg);
      document.getElementById("chart-title").textContent = d.title;
    } catch {
      if (request !== requestNumber) return;
      if (chart) chart.destroy();
      chart = null;
      status.textContent = "دریافت تاریخچهٔ این نماد ممکن نشد.";
    }
  }

  document.querySelectorAll("[data-chart-symbol]").forEach((b) => b.addEventListener("click", () => {
    symbol = b.dataset.chartSymbol;
    document.querySelectorAll("[data-chart-symbol]").forEach((x) => x.classList.toggle("active", x === b));
    load();
    canvas.scrollIntoView({ behavior: "smooth", block: "center" });
  }));
  document.querySelectorAll("[data-chart-days]").forEach((b) => b.addEventListener("click", () => {
    days = +b.dataset.chartDays;
    document.querySelectorAll("[data-chart-days]").forEach((x) => x.classList.toggle("active", x === b));
    load();
  }));
  load();
})();
