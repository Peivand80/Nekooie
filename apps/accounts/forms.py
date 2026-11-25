import re

import jdatetime
from django import forms

from apps.core.utils import is_valid_mobile, is_valid_national_code, keyed_hash, normalize_mobile, to_latin_digits

from .models import User


class MobileForm(forms.Form):
    mobile = forms.CharField(label="شماره موبایل", max_length=14, widget=forms.TextInput(attrs={
        "inputmode": "tel", "autocomplete": "tel", "placeholder": "۰۹۱۲۳۴۵۶۷۸۹", "dir": "ltr", "autofocus": True}))

    def clean_mobile(self):
        m = normalize_mobile(self.cleaned_data["mobile"])
        if not is_valid_mobile(m):
            raise forms.ValidationError("شماره موبایل معتبر نیست (مثال: ۰۹۱۲۱۲۳۴۵۶۷).")
        return m


class OTPForm(forms.Form):
    code = forms.CharField(label="کد تایید", max_length=8, widget=forms.TextInput(attrs={
        "inputmode": "numeric", "autocomplete": "one-time-code", "dir": "ltr", "autofocus": True,
        "class": "otp-input"}))

    def clean_code(self):
        c = to_latin_digits(self.cleaned_data["code"]).strip()
        if not re.fullmatch(r"\d{4,8}", c):
            raise forms.ValidationError("کد باید عددی باشد.")
        return c


class ProfileForm(forms.Form):
    first_name = forms.CharField(label="نام", max_length=60)
    last_name = forms.CharField(label="نام خانوادگی", max_length=80)
    national_code = forms.CharField(label="کد ملی", max_length=10, widget=forms.TextInput(
        attrs={"inputmode": "numeric", "dir": "ltr"}))
    birth_date = forms.CharField(label="تاریخ تولد (شمسی)", max_length=10, widget=forms.TextInput(
        attrs={"placeholder": "۱۳۷۰/۰۵/۲۰", "dir": "ltr"}))
    email = forms.EmailField(label="ایمیل (اختیاری)", required=False)
    accept_terms = forms.BooleanField(label="قوانین و سیاست حریم خصوصی را خوانده‌ام و می‌پذیرم.")
    marketing_opt_in = forms.BooleanField(label="مایلم پیامک تخفیف‌ها و اخبار را دریافت کنم.", required=False)

    def __init__(self, *args, user=None, **kwargs):
        self.user = user
        super().__init__(*args, **kwargs)

    def clean_first_name(self):
        v = self.cleaned_data["first_name"].strip()
        if not re.fullmatch(r"[؀-ۿ‌ ]{2,60}", v):
            raise forms.ValidationError("نام را با حروف فارسی وارد کنید.")
        return v

    def clean_last_name(self):
        v = self.cleaned_data["last_name"].strip()
        if not re.fullmatch(r"[؀-ۿ‌ ]{2,80}", v):
            raise forms.ValidationError("نام خانوادگی را با حروف فارسی وارد کنید.")
        return v

    def clean_national_code(self):
        v = to_latin_digits(self.cleaned_data["national_code"]).strip()
        if not is_valid_national_code(v):
            raise forms.ValidationError("کد ملی معتبر نیست.")
        qs = User.objects.filter(national_code_hash=keyed_hash(v))
        if self.user:
            qs = qs.exclude(pk=self.user.pk)
        if qs.exists():
            raise forms.ValidationError("این کد ملی قبلاً با شماره دیگری ثبت شده است. با پشتیبانی تماس بگیرید.")
        return v

    def clean_birth_date(self):
        v = to_latin_digits(self.cleaned_data["birth_date"]).strip().replace("-", "/")
        try:
            y, m, d = (int(x) for x in v.split("/"))
            g = jdatetime.date(y, m, d).togregorian()
        except (ValueError, TypeError):
            raise forms.ValidationError("تاریخ را به شکل ۱۳۷۰/۰۵/۲۰ وارد کنید.") from None
        age = (jdatetime.date.today().year - y)
        if age < 18:
            raise forms.ValidationError("برای خرید طلا باید حداقل ۱۸ سال سن داشته باشید.")
        if age > 110:
            raise forms.ValidationError("تاریخ تولد معتبر نیست.")
        return g


class ContactPrefsForm(forms.ModelForm):
    class Meta:
        model = User
        fields = ["email", "marketing_opt_in"]


class PriceAlertForm(forms.Form):
    direction = forms.ChoiceField(label='شرط قیمت')
    target_toman = forms.CharField(label='قیمت هدف هر گرم (تومان)', max_length=24,
                                   widget=forms.TextInput(attrs={'inputmode': 'numeric', 'dir': 'ltr',
                                                                 'placeholder': 'مثلاً ۱۰٬۰۰۰٬۰۰۰'}))
    channel = forms.ChoiceField(label='اطلاع‌رسانی از طریق')

    def __init__(self, *args, user, **kwargs):
        from .models import PriceAlert
        from .price_alerts import available_channels

        super().__init__(*args, **kwargs)
        self.fields['direction'].choices = PriceAlert.Direction.choices
        self.fields['channel'].choices = [(c.value, c.label) for c in available_channels(user)]

    def clean_target_toman(self):
        number = to_latin_digits(self.cleaned_data['target_toman']).replace('٬', '').replace(',', '').strip()
        if not re.fullmatch(r'[0-9]{1,16}', number) or int(number) < 1:
            raise forms.ValidationError('قیمت را به تومان و با عدد صحیح مثبت وارد کنید.')
        return int(number)
