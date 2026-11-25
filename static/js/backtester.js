(() => {
  const period = document.getElementById("bt-period");
  const field = document.getElementById("bt-custom-field");
  const date = document.getElementById("bt-start");
  if (!period || !field || !date) return;
  function toggleDate() {
    const custom = period.value === "custom";
    field.hidden = !custom;
    date.disabled = !custom;
    date.required = custom;
  }
  period.addEventListener("change", toggleDate);
  toggleDate();
})();
