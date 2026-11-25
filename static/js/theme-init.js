/* پیش از نمایش صفحه اجرا می‌شود تا چشمک تم رخ ندهد */
(function () {
  try {
    var t = localStorage.getItem("nk-theme");
    if (!t) t = window.matchMedia && window.matchMedia("(prefers-color-scheme: light)").matches ? "light" : "dark";
    document.documentElement.dataset.theme = t;
  } catch (e) { document.documentElement.dataset.theme = "dark"; }
})();
