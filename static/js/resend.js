/* شمارش معکوس دکمه ارسال مجدد کد */
(function () {
  const el = document.getElementById("resend-cd"), btn = document.getElementById("resend-btn");
  if (!el || !btn) return;
  let s = parseInt(el.dataset.seconds, 10) || 0;
  const t = setInterval(() => {
    s -= 1;
    el.textContent = window.NK ? window.NK.faDigits(Math.max(s, 0)) : Math.max(s, 0);
    if (s <= 0) { clearInterval(t); btn.disabled = false; el.parentElement.remove(); }
  }, 1000);
})();
