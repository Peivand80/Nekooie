/* ماشین‌حساب طلا — فرمول‌ها دقیقاً مطابق apps/pricing/calculator.py */
(function () {
  "use strict";
  const NK = window.NK;
  const root = document.getElementById("calculator");
  if (!root) return;

  const UNITS = { gram: 1, mesghal: 4.6083, soot: 0.001, nokhod: 4.6083 / 24, ounce: 31.1034768, kilogram: 1000 };
  const $ = (s) => root.querySelector(s);
  const val = (s) => NK.parseNum($(s).value);
  let gram18 = 0;

  // تب‌ها
  root.querySelectorAll("[role=tab]").forEach((tab) => tab.addEventListener("click", () => {
    root.querySelectorAll("[role=tab]").forEach((t) => t.setAttribute("aria-selected", t === tab));
    root.querySelectorAll(".panel").forEach((p) => { p.hidden = p.id !== tab.getAttribute("aria-controls"); });
  }));

  function breakdown(w, g18, ayar, wage, comm, profit, vat) {
    const gp = g18 * ayar / 750;
    const gold = w * gp, wg = gold * wage / 100, cm = gold * comm / 100;
    const pr = (gold + wg + cm) * profit / 100;
    const tx = (wg + cm + pr) * vat / 100;
    const r = [gold, wg, cm, pr, tx].map(Math.round);
    return { gp: Math.round(gp), gold: r[0], wage: r[1], comm: r[2], profit: r[3], vat: r[4], total: r.reduce((a, b) => a + b, 0) };
  }

  function weightForBudget(budget, g18, ayar, wage, comm, profit, vat) {
    const gp = g18 * ayar / 750, w = wage / 100, c = comm / 100, p = profit / 100, v = vat / 100;
    const k = 1 + w + c + (1 + w + c) * p;
    const f = k + v * (k - 1);
    return gp > 0 ? Math.floor(budget / (gp * f) * 1000) / 1000 : 0;
  }

  function getG18() {
    const manual = val("#c-price");
    return manual > 0 ? manual * 10 : gram18; // ورودی کاربر به تومان
  }

  function calcPrice() {
    const b = breakdown(val("#c-weight"), getG18(), +$("#c-ayar").value, val("#c-wage"), 0, val("#c-profit"), val("#c-vat"));
    $("#r-gp").textContent = NK.toman(b.gp);
    $("#r-gold").textContent = NK.toman(b.gold);
    $("#r-wage").textContent = NK.toman(b.wage);
    $("#r-profit").textContent = NK.toman(b.profit);
    $("#r-vat").textContent = NK.toman(b.vat);
    $("#r-total").textContent = NK.toman(b.total);
  }

  function calcBudget() {
    const budget = val("#b-amount") * 10;
    const w = weightForBudget(budget, getG18(), +$("#b-ayar").value, val("#b-wage"), 0, val("#c-profit"), val("#c-vat"));
    $("#rb-weight").textContent = NK.fmt(w, 3);
    $("#rb-mesghal").textContent = NK.fmt(w / UNITS.mesghal, 3);
  }

  function calcUnits() {
    const g = val("#u-value") * UNITS[$("#u-from").value];
    root.querySelectorAll("[data-unit-out]").forEach((el) => {
      el.textContent = NK.fmt(g / UNITS[el.dataset.unitOut], 4);
    });
  }

  function calcAyar() {
    const w = val("#a-weight"), from = +$("#a-from").value, to = +$("#a-to").value;
    $("#ra-weight").textContent = NK.fmt(w * from / to, 3);
    $("#ra-pure").textContent = NK.fmt(w * from / 1000, 3);
  }

  function calcMesghal() {
    const m = val("#m-price") * 10;
    $("#rm-gram18").textContent = NK.toman(m / 4.3318);
    $("#rm-gram24").textContent = NK.toman(m / 4.3318 * 999 / 750);
  }

  function calcCurrency() {
    const t = val("#t-amount");
    $("#rt-rial").textContent = NK.fmt(t * 10);
    $("#rt-words").textContent = t ? numberToWords(Math.round(t)) + " تومان" : "";
  }

  // عدد به حروف (معادل number_to_words در پایتون)
  const ONES = ["", "یک", "دو", "سه", "چهار", "پنج", "شش", "هفت", "هشت", "نه"];
  const TENS = ["", "ده", "بیست", "سی", "چهل", "پنجاه", "شصت", "هفتاد", "هشتاد", "نود"];
  const TEENS = ["ده", "یازده", "دوازده", "سیزده", "چهارده", "پانزده", "شانزده", "هفده", "هجده", "نوزده"];
  const HUND = ["", "صد", "دویست", "سیصد", "چهارصد", "پانصد", "ششصد", "هفتصد", "هشتصد", "نهصد"];
  const SCALE = ["", "هزار", "میلیون", "میلیارد", "هزار میلیارد"];
  function three(n) {
    const p = []; const h = Math.floor(n / 100), r = n % 100;
    if (h) p.push(HUND[h]);
    if (r >= 10 && r < 20) p.push(TEENS[r - 10]);
    else { const t = Math.floor(r / 10), o = r % 10; if (t) p.push(TENS[t]); if (o) p.push(ONES[o]); }
    return p.join(" و ");
  }
  function numberToWords(n) {
    if (n === 0) return "صفر";
    const g = []; let i = 0;
    while (n > 0 && i < SCALE.length) { const x = n % 1000; if (x) g.push((three(x) + " " + SCALE[i]).trim()); n = Math.floor(n / 1000); i++; }
    return g.reverse().join(" و ");
  }

  function all() { calcPrice(); calcBudget(); calcUnits(); calcAyar(); calcMesghal(); calcCurrency(); }
  root.addEventListener("input", all);
  root.addEventListener("change", all);

  NK.onPrices((d) => {
    if (d.shop && d.shop.gram18) gram18 = d.shop.gram18;
    const vatEl = $("#c-vat"), profEl = $("#c-profit");
    if (vatEl && !vatEl.dataset.touched) vatEl.value = d.vat;
    if (profEl && !profEl.dataset.touched) profEl.value = d.profit;
    const mes = d.items.find((i) => i.symbol === "mesghal");
    if (mes && !$("#m-price").value) $("#m-price").placeholder = NK.fmt(Math.round(mes.price / 10));
    $("#live-g18").textContent = gram18 ? NK.toman(gram18) : "—";
    all();
  });
  ["#c-vat", "#c-profit"].forEach((s) => $(s).addEventListener("input", (e) => { e.target.dataset.touched = 1; }));
  all();
})();
