from decimal import Decimal

from django import forms
from django.contrib import admin, messages
from django.utils import timezone

from apps.core.models import AuditLog

from .models import PriceFeed, PriceItem, PriceSnapshot, ShopRate
from .services import fetch_all_feeds, record_price


class PriceItemForm(forms.ModelForm):
    new_price = forms.DecimalField(label="ثبت قیمت جدید (دستی)", required=False, min_value=Decimal(1),
                                   help_text="برای ریال: مبلغ به ریال. با ثبت، در تاریخچه ذخیره می‌شود.")

    class Meta:
        model = PriceItem
        exclude = ["last_price", "prev_close", "last_source", "last_updated"]


@admin.register(PriceItem)
class PriceItemAdmin(admin.ModelAdmin):
    form = PriceItemForm
    list_display = ["title", "symbol", "category", "last_price", "change_percent", "last_source", "last_updated",
                    "show_in_ticker", "is_active"]
    list_editable = ["show_in_ticker", "is_active"]
    list_filter = ["category", "is_active"]
    readonly_fields = ["last_price", "prev_close", "last_source", "last_updated"]
    actions = ["fetch_now"]

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        new_price = form.cleaned_data.get("new_price")
        if new_price:
            record_price(obj, new_price, "manual-admin", user=request.user, force=True)
            AuditLog.log("manual_price", request, symbol=obj.symbol, price=str(new_price))

    @admin.action(description="دریافت فوری قیمت از همه منابع")
    def fetch_now(self, request, queryset):
        res = fetch_all_feeds()
        self.message_user(request, f"نتیجه: {res}", messages.INFO)


@admin.register(PriceSnapshot)
class PriceSnapshotAdmin(admin.ModelAdmin):
    list_display = ["item", "price", "source", "created_at", "created_by"]
    list_filter = ["item", "source"]
    date_hierarchy = "created_at"

    def has_change_permission(self, request, obj=None):
        return False


class PriceFeedForm(forms.ModelForm):
    auth_value = forms.CharField(label="مقدار هدر (توکن)", required=False, widget=forms.PasswordInput(render_value=False),
                                 help_text="برای حفظ مقدار قبلی خالی بگذارید.")

    class Meta:
        model = PriceFeed
        fields = "__all__"

    def clean_auth_value(self):
        v = self.cleaned_data.get("auth_value")
        return v or (self.instance.auth_value if self.instance.pk else "")


@admin.register(PriceFeed)
class PriceFeedAdmin(admin.ModelAdmin):
    form = PriceFeedForm
    list_display = ["name", "priority", "is_active", "last_ok_at", "short_error"]
    readonly_fields = ["last_ok_at", "last_error"]

    @admin.display(description="خطا")
    def short_error(self, obj):
        return (obj.last_error or "")[:60]


@admin.register(ShopRate)
class ShopRateAdmin(admin.ModelAdmin):
    list_display = ["title", "base_item", "sell_markup_percent", "use_manual", "manual_price", "manual_set_at"]

    def save_model(self, request, obj, form, change):
        if "manual_price" in form.changed_data or "use_manual" in form.changed_data:
            obj.manual_set_at = timezone.now()
            AuditLog.log("shop_rate_changed", request, rate=obj.title, manual=str(obj.manual_price),
                         use_manual=obj.use_manual)
        super().save_model(request, obj, form, change)
