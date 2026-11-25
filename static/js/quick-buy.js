(() => {
  const form = document.getElementById('quick-buy');
  if (!form) return;
  const input = form.querySelector('input');
  const choices = form.querySelectorAll('[data-mode]');
  for (const button of choices) {
    button.addEventListener('click', () => {
      if (button.dataset.mode === input.name) return;
      const byWeight = button.dataset.mode === 'weight';
      for (const choice of choices) choice.setAttribute('aria-pressed', String(choice === button));
      input.name = button.dataset.mode;
      input.inputMode = byWeight ? 'decimal' : 'numeric';
      input.value = '';
      input.setCustomValidity('');
      input.placeholder = byWeight ? 'مثلاً ۱٫۵' : 'مبلغ دلخواه';
      document.querySelector('#quick-unit').textContent = byWeight ? 'گرم' : 'تومان';
      document.querySelector('#quick-label').textContent = byWeight ? 'وزن درخواستی' : 'بودجه به تومان';
      input.focus();
    });
  }
  input.addEventListener('input', () => input.setCustomValidity(''));
  form.addEventListener('submit', (event) => {
    const value = window.NK.toLatin(input.value).trim().replace(/[٬,\s]/g, '').replace(/[٫/]/g, '.');
    const pattern = input.name === 'weight' ? /^\d+(?:\.\d{1,3})?$/ : /^\d+$/;
    if (!pattern.test(value) || !(Number(value) > 0 && Number(value) <= Number.MAX_SAFE_INTEGER)) {
      event.preventDefault();
      input.setCustomValidity(input.name === 'weight' ? 'وزن مثبت با حداکثر سه رقم اعشار وارد کنید.' : 'مبلغ را به تومان و به‌صورت عدد صحیح مثبت وارد کنید.');
      input.reportValidity();
      return;
    }
    input.value = value;
  });
})();
