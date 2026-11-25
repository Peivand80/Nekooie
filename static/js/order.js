/* Live estimate on the product page. Prices from the server are in rials. */
(function () {
  "use strict";
  const box = document.getElementById("order-box");
  if (!box) return;
  const NK = window.NK;
  const byWeight = box.dataset.byWeight === "1";
  const el = (id) => document.getElementById(id);
  const weight = el("o-weight");
  const budget = el("o-budget");
  const qty = el("o-qty");
  const range = el("o-range");
  const submit = el("o-submit");
  const error = el("o-error");
  const bar = box.querySelector("[data-price-shares]");
  const amountFields = {
    "q-gp": "gram_price", "q-gold": "gold_value", "q-wage": "wage",
    "q-commission": "commission", "q-profit": "profit", "q-vat": "vat", "q-total": "total",
  };
  let mode = "weight";
  let timer;
  let controller;

  function selectMode(value) {
    mode = value;
    box.querySelectorAll("[data-mode]").forEach((button) => {
      button.classList.toggle("active", button.dataset.mode === mode);
      button.setAttribute("aria-pressed", String(button.dataset.mode === mode));
    });
    el("mode-weight").hidden = mode !== "weight";
    el("mode-budget").hidden = mode !== "budget";
  }

  function readNumber(value) {
    const number = NK.toLatin(value).trim().replace(/[٬,]/g, "").replace(/[٫/]/g, ".");
    return /^\d+(?:\.\d+)?$/.test(number) ? Number(number) : NaN;
  }

  function reset(message = "") {
    submit.disabled = true;
    error.textContent = message;
    error.hidden = !message;
    bar.hidden = true;
    el("h-weight").value = "";
    for (const id of [...Object.keys(amountFields), "q-weight"]) el(id).textContent = "—";
  }

  function schedule() {
    clearTimeout(timer);
    if (controller) controller.abort();
    reset();
    timer = setTimeout(fetchQuote, 220);
  }

  function renderShares(shares) {
    bar.hidden = !shares.length;
    for (const row of shares) {
      const segment = bar.querySelector('[data-segment="' + row.key + '"]');
      segment.setAttribute("width", row.width);
      segment.setAttribute("x", row.x);
      bar.querySelector('[data-share="' + row.key + '"]').textContent = NK.faDigits(row.percent.replace(".", "٫")) + "٪";
    }
  }

  async function fetchQuote() {
    if (controller) controller.abort();
    const p = new URLSearchParams({ product: box.dataset.product });
    const input = !byWeight ? qty : mode === "budget" ? budget : weight;
    const value = readNumber(input.value);
    if (!Number.isFinite(value) || value <= 0 || (!byWeight && (!Number.isInteger(value) || value > 20))) {
      reset(input.value ? "مقدار واردشده معتبر نیست." : "");
      return;
    }
    if (!byWeight) p.set("qty", value);
    else if (mode === "budget") p.set("budget", Math.floor(value * 10));
    else p.set("weight", value);
    controller = new AbortController();
    const signal = controller.signal;
    try {
      const response = await fetch(box.dataset.quoteUrl + "?" + p, { signal, credentials: "same-origin" });
      const data = await response.json();
      if (signal.aborted) return;
      if (!response.ok) {
        reset(data.error || "دریافت پیش‌فاکتور ممکن نشد.");
        return;
      }
      for (const [id, key] of Object.entries(amountFields)) {
        // The invoice template also shows whole tomans by truncating sub-toman rials.
        el(id).textContent = NK.fmt(Math.trunc(data.breakdown[key] / 10));
      }
      el("q-weight").textContent = NK.fmt(Number(data.weight) * data.quantity, 3);
      el("h-weight").value = data.weight;
      renderShares(data.shares);
      submit.disabled = !data.in_stock;
      error.hidden = data.in_stock;
      error.textContent = data.in_stock ? "" : "موجودی برای این مقدار کافی نیست.";
    } catch (problem) {
      if (!signal.aborted) reset("ارتباط برقرار نشد.");
    }
  }

  if (byWeight) {
    const params = new URLSearchParams(window.location.search);
    if (params.has("budget")) {
      selectMode("budget");
      budget.value = params.get("budget");
    } else {
      selectMode("weight");
      if (params.has("weight")) weight.value = params.get("weight");
    }
    box.querySelectorAll("[data-mode]").forEach((button) => button.addEventListener("click", () => {
      selectMode(button.dataset.mode);
      schedule();
    }));
    range.addEventListener("input", () => { weight.value = NK.faDigits(range.value); schedule(); });
    weight.addEventListener("input", () => {
      const value = readNumber(weight.value);
      if (Number.isFinite(value)) range.value = value;
      schedule();
    });
    box.querySelectorAll("[data-quick]").forEach((chip) => chip.addEventListener("click", () => {
      weight.value = NK.faDigits(chip.dataset.quick);
      range.value = chip.dataset.quick;
      schedule();
    }));
    budget.addEventListener("input", () => {
      const value = readNumber(budget.value);
      el("o-budget-words").textContent = Number.isFinite(value) ? NK.fmt(value) + " تومان" : "";
      schedule();
    });
  } else {
    qty.addEventListener("input", schedule);
  }
  // A quote can be obtained even when the independent ticker request fails.
  schedule();
  NK.onPrices(() => {
    clearTimeout(timer);
    fetchQuote();
  });
})();
