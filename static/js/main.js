/* طلای نکویی — اسکریپت‌های عمومی (بدون وابستگی) */
(function () {
  "use strict";

  const FA = "۰۱۲۳۴۵۶۷۸۹";
  const NK = (window.NK = window.NK || {});

  NK.faDigits = (s) => String(s).replace(/\d/g, (d) => FA[d]);
  NK.toLatin = (s) => String(s || "").replace(/[۰-۹]/g, (d) => FA.indexOf(d)).replace(/[٠-٩]/g, (d) => "٠١٢٣٤٥٦٧٨٩".indexOf(d));
  NK.fmt = (n, frac = 0) => {
    if (n === null || n === undefined || isNaN(n)) return "—";
    const s = Number(n).toLocaleString("en-US", { maximumFractionDigits: frac, minimumFractionDigits: 0 });
    return NK.faDigits(s.replace(/,/g, "٬"));
  };
  NK.toman = (rial) => NK.fmt(Math.round(Number(rial) / 10));
  NK.parseNum = (v) => {
    const s = NK.toLatin(v).replace(/[٬,\s]/g, "").replace("/", ".").replace("٫", ".");
    const n = parseFloat(s);
    return isNaN(n) ? 0 : n;
  };
  NK.csrf = () => {
    const m = document.cookie.match(/(?:^|;\s*)(?:__Host-nkcsrf|csrftoken)=([^;]+)/);
    if (m) return decodeURIComponent(m[1]);
    const el = document.querySelector("[name=csrfmiddlewaretoken]");
    return el ? el.value : "";
  };

  // ------------------------------------------------ تم تیره/روشن
  const root = document.documentElement;
  const themeBtn = document.getElementById("theme-toggle");
  const setThemeIcon = () => {
    if (!themeBtn) return;
    const use = themeBtn.querySelector("use");
    const base = use.getAttribute("href").split("#")[0];
    use.setAttribute("href", base + (root.dataset.theme === "light" ? "#moon" : "#sun"));
  };
  setThemeIcon();
  themeBtn && themeBtn.addEventListener("click", () => {
    root.dataset.theme = root.dataset.theme === "light" ? "dark" : "light";
    try { localStorage.setItem("nk-theme", root.dataset.theme); } catch (e) { /* ignore */ }
    setThemeIcon();
  });

  // ------------------------------------------------ منوی موبایل
  const menuBtn = document.getElementById("menu-toggle");
  const links = document.getElementById("nav-links");
  menuBtn && menuBtn.addEventListener("click", () => {
    const open = links.classList.toggle("open");
    menuBtn.setAttribute("aria-expanded", open);
  });

  // ------------------------------------------------ پیام‌ها (خودکار محو)
  document.querySelectorAll(".messages .alert").forEach((el, i) => {
    setTimeout(() => { el.style.transition = "opacity .5s"; el.style.opacity = "0"; setTimeout(() => el.remove(), 600); }, 6000 + i * 800);
  });

  // ------------------------------------------------ نمایش تدریجی هنگام اسکرول
  if ("IntersectionObserver" in window) {
    const io = new IntersectionObserver((entries) => entries.forEach((e) => {
      if (e.isIntersecting) { e.target.classList.add("in"); io.unobserve(e.target); }
    }), { threshold: 0.12 });
    document.querySelectorAll(".reveal").forEach((el) => io.observe(el));
  } else {
    document.querySelectorAll(".reveal").forEach((el) => el.classList.add("in"));
  }

  // ------------------------------------------------ نوار قیمت زنده
  NK.prices = null;
  const listeners = [];
  NK.onPrices = (fn) => { listeners.push(fn); if (NK.prices) fn(NK.prices); };

  function renderTicker(data) {
    const track = document.getElementById("ticker-track");
    if (!track) return;
    const items = data.items.filter((i) => i.ticker);
    track.replaceChildren();
    track.classList.toggle("moving", items.length > 2);
    if (!items.length) {
      track.textContent = "هنوز نرخی ثبت نشده است";
      return;
    }
    for (const i of (items.length > 2 ? items.concat(items) : items)) {
      const item = document.createElement("span");
      item.className = "ticker-item";
      const value = document.createElement("b");
      value.className = "num";
      value.textContent = i.unit === "usd" ? NK.fmt(i.price, 1) + " دلار" : NK.toman(i.price) + " تومان";
      item.append(document.createTextNode(i.title + " "), value);
      if (i.change != null) {
        const change = document.createElement("span");
        change.className = i.change >= 0 ? "up" : "down";
        change.textContent = (i.change > 0 ? "▴ " : i.change < 0 ? "▾ " : "") + NK.fmt(Math.abs(i.change), 2) + "٪";
        item.append(change);
      }
      track.append(item);
    }
  }

  function bindLive(data) {
    document.querySelectorAll("[data-live-price]").forEach((el) => {
      const sym = el.dataset.livePrice;
      let v = null;
      if (sym === "shop") v = data.shop && data.shop.gram18;
      else { const it = data.items.find((x) => x.symbol === sym); v = it && it.price; }
      if (v) {
        const txt = el.dataset.unit === "usd" ? NK.fmt(v, 1) : NK.toman(v);
        if (el.textContent !== txt) { el.textContent = txt; el.classList.add("flash"); setTimeout(() => el.classList.remove("flash"), 900); }
      }
    });
    document.querySelectorAll("[data-live-change]").forEach((el) => {
      const it = data.items.find((x) => x.symbol === el.dataset.liveChange);
      if (!it) return;
      el.textContent = (it.change > 0 ? "▲ " : it.change < 0 ? "▼ " : "") + NK.fmt(Math.abs(it.change), 2) + "٪";
      el.className = "badge " + (it.change > 0 ? "badge-up" : it.change < 0 ? "badge-down" : "");
    });
    document.querySelectorAll("[data-live-updated]").forEach((el) => {
      if (!data.shop?.updated) { el.textContent = "—"; return; }
      const t = new Date(data.shop.updated);
      el.textContent = NK.faDigits(t.toLocaleTimeString("fa-IR-u-nu-latn", { hour: "2-digit", minute: "2-digit" }));
    });
  }

  async function loadPrices() {
    try {
      const r = await fetch("/prices/api/current/", { headers: { Accept: "application/json" }, credentials: "same-origin" });
      if (!r.ok) return;
      NK.prices = await r.json();
      renderTicker(NK.prices);
      bindLive(NK.prices);
      listeners.forEach((fn) => fn(NK.prices));
    } catch (e) { /* شبکه */ }
  }
  loadPrices();
  setInterval(() => { if (!document.hidden) loadPrices(); }, 30000);

  // ------------------------------------------------ شمارش معکوس (قفل قیمت)
  document.querySelectorAll("[data-countdown]").forEach((el) => {
    const end = new Date(el.dataset.countdown).getTime();
    const target = el.dataset.disable ? document.querySelector(el.dataset.disable) : null;
    const tick = () => {
      const s = Math.max(0, Math.floor((end - Date.now()) / 1000));
      el.textContent = NK.faDigits(`${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`);
      if (s <= 0) {
        clearInterval(t);
        el.textContent = "منقضی شد";
        if (target) { target.disabled = true; target.classList.add("is-disabled"); }
      }
    };
    const t = setInterval(tick, 1000); tick();
  });

  // ------------------------------------------------ اعداد فارسی در ورودی‌ها → لاتین هنگام ارسال
  document.querySelectorAll("form").forEach((f) => f.addEventListener("submit", () => {
    f.querySelectorAll("input[inputmode=numeric], input[inputmode=decimal], input[inputmode=tel]").forEach((i) => { i.value = NK.toLatin(i.value); });
  }));

  // ------------------------------------------------ تایید پیش از اقدام‌های حساس
  document.querySelectorAll("[data-confirm]").forEach((el) => el.addEventListener("submit", (e) => {
    if (!window.confirm(el.dataset.confirm)) e.preventDefault();
  }));

  // ------------------------------------------------ چاپ
  document.querySelectorAll("[data-print]").forEach((b) => b.addEventListener("click", () => window.print()));
})();
