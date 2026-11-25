/* ویجت چت‌بات «طلایار» */
(function () {
  "use strict";
  const NK = window.NK;
  const fab = document.getElementById("chat-fab");
  const panel = document.getElementById("chat-panel");
  if (!fab || !panel) return;
  const body = document.getElementById("chat-body");
  const form = document.getElementById("chat-form");
  const input = document.getElementById("chat-input");
  const sugg = document.getElementById("chat-suggest");
  let opened = false;

  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));

  function add(text, who, link, linkText) {
    const el = document.createElement("div");
    el.className = "msg " + who;
    el.innerHTML = esc(text);
    if (link && /^\/[^/]/.test(link)) { // فقط لینک‌های داخلی
      const a = document.createElement("a");
      a.href = link; a.className = "msg-link"; a.textContent = (linkText || "مشاهده") + " ←";
      el.appendChild(document.createElement("br")); el.appendChild(a);
    }
    body.appendChild(el);
    body.scrollTop = body.scrollHeight;
    return el;
  }

  function chips(list) {
    sugg.innerHTML = "";
    (list || []).forEach((s) => {
      const b = document.createElement("button");
      b.type = "button"; b.className = "chip"; b.textContent = s;
      b.addEventListener("click", () => send(s));
      sugg.appendChild(b);
    });
  }

  async function send(text) {
    text = (text || "").trim();
    if (!text) return;
    add(text, "user");
    input.value = "";
    chips([]);
    const typing = add("", "bot");
    typing.innerHTML = '<span class="typing"><span></span><span></span><span></span></span>';
    try {
      const r = await fetch("/chatbot/api/", {
        method: "POST", credentials: "same-origin",
        headers: { "Content-Type": "application/json", "X-CSRFToken": NK.csrf() },
        body: JSON.stringify({ message: text }),
      });
      const d = await r.json();
      typing.remove();
      add(d.reply || "خطایی رخ داد.", "bot", d.link, d.link_text);
      chips(d.suggestions);
    } catch (e) {
      typing.remove();
      add("ارتباط برقرار نشد؛ دوباره تلاش کنید.", "bot");
    }
  }

  function toggle(force) {
    const open = force !== undefined ? force : panel.hidden;
    panel.hidden = !open;
    fab.setAttribute("aria-expanded", open);
    if (open && !opened) {
      opened = true;
      add("سلام! من طلایار هستم ✨\nقیمت لحظه‌ای، محاسبه وزن و مبلغ، مراحل خرید و پیگیری سفارش را از من بپرسید.", "bot");
      chips(["قیمت طلای ۱۸ عیار", "۵ گرم طلا چند می‌شود؟", "با ۲۰ میلیون تومان چقدر طلا می‌شود؟", "چطور خرید کنم؟"]);
    }
    if (open) setTimeout(() => input.focus(), 200);
  }

  fab.addEventListener("click", () => toggle());
  document.getElementById("chat-close").addEventListener("click", () => toggle(false));
  document.addEventListener("keydown", (e) => { if (e.key === "Escape" && !panel.hidden) toggle(false); });
  form.addEventListener("submit", (e) => { e.preventDefault(); send(input.value); });
  document.querySelectorAll("[data-open-chat]").forEach((b) => b.addEventListener("click", () => toggle(true)));
})();
