from django.contrib import admin, messages
from django.db import transaction
from django.utils import timezone
from django.utils.html import format_html

from apps.accounts.sms import notify
from apps.core.models import AuditLog
from apps.core.templatetags.fa import toman

from .models import Order, OrderItem, Product, ProductImage


class ProductImageInline(admin.TabularInline):
    model = ProductImage
    extra = 1


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ["title", "kind", "ayar", "wage_percent", "stock_weight", "stock_qty", "is_active", "is_featured"]
    list_editable = ["is_active", "is_featured"]
    list_filter = ["kind", "is_active"]
    search_fields = ["title", "assay_code", "assay_lab"]
    prepopulated_fields = {"slug": ["title"]}
    inlines = [ProductImageInline]
    fieldsets = [
        (None, {"fields": ["title", "slug", "kind", "ayar", "image", "short_description", "description"]}),
        ("شناسنامه طلای آب‌شده", {
            "fields": ["assay_code", "assay_lab", "assay_fineness"],
            "description": "برای هر قطعه یا محموله با کد انگ متفاوت، یک محصول جدا ثبت کنید."
        }),
        ("وزن", {"fields": ["sold_by_weight", "fixed_weight", "min_weight", "max_weight", "weight_step"]}),
        ("قیمت‌گذاری", {"fields": ["wage_percent", "commission_percent", "profit_percent"]}),
        ("موجودی", {"fields": ["stock_weight", "stock_qty"]}),
        ("نمایش", {"fields": ["is_active", "is_featured", "sort"]}),
    ]

    def save_model(self, request, obj, form, change):
        if change and {"stock_weight", "stock_qty"} & set(form.changed_data):
            AuditLog.log("stock_changed", request, product=obj.pk, weight=str(obj.stock_weight), qty=obj.stock_qty)
        super().save_model(request, obj, form, change)


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    can_delete = False
    readonly_fields = ["title", "ayar", "assay_passport", "weight", "quantity", "gram_price", "gold_value", "wage", "commission",
                       "profit", "vat", "total"]
    exclude = ["product", "wage_percent", "commission_percent", "profit_percent"]

    def has_add_permission(self, request, obj=None):
        return False


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = ["code", "user", "status_badge", "total_toman", "created_at", "paid_at", "pickup"]
    list_filter = ["status", "created_at"]
    search_fields = ["code", "user__mobile", "user__last_name"]
    date_hierarchy = "created_at"
    inlines = [OrderItemInline]
    readonly_fields = ["code", "user", "gram18_price", "price_source", "price_time", "vat_percent", "gold_value",
                       "wage", "commission", "profit", "vat", "total", "expires_at", "paid_at", "delivered_at",
                       "delivered_by", "ip", "created_at", "status"]
    fields = ["code", "user", "status", "gram18_price", "price_source", "price_time", "vat_percent", "gold_value",
              "wage", "commission", "profit", "vat", "total", "expires_at", "paid_at", "delivered_at",
              "delivered_by", "customer_note", "staff_note", "ip", "created_at"]
    actions = ["mark_ready", "mark_delivered"]

    def has_delete_permission(self, request, obj=None):
        return False  # سوابق مالی حذف نمی‌شوند

    @admin.display(description="مبلغ (تومان)")
    def total_toman(self, obj):
        return toman(obj.total)

    @admin.display(description="وضعیت")
    def status_badge(self, obj):
        colors = {"pending": "#b58b00", "paid": "#1f6feb", "ready": "#8250df", "delivered": "#1a7f37",
                  "cancelled": "#888", "expired": "#888", "refunded": "#cf222e"}
        return format_html('<b style="color:{}">{}</b>', colors.get(obj.status, "#000"), obj.get_status_display())

    @admin.display(description="نوبت تحویل")
    def pickup(self, obj):
        a = getattr(obj, "appointment", None)
        return a.start.strftime("%Y-%m-%d %H:%M") if a else "—"

    @admin.action(description="آماده تحویل + پیامک به مشتری")
    def mark_ready(self, request, queryset):
        n = 0
        for o in queryset.filter(status=Order.Status.PAID):
            o.status = Order.Status.READY
            o.save(update_fields=["status", "updated_at"])
            notify(o.user.mobile, token=o.code, token2="آماده‌تحویل")
            AuditLog.log("order_ready", request, order=o.code)
            n += 1
        self.message_user(request, f"{n} سفارش آماده تحویل شد.", messages.SUCCESS)

    @admin.action(description="تحویل داده شد (پس از تطبیق کارت ملی و کد تحویل)")
    def mark_delivered(self, request, queryset):
        n = 0
        with transaction.atomic():
            for o in queryset.select_for_update().filter(status__in=[Order.Status.PAID, Order.Status.READY]):
                o.status, o.delivered_at, o.delivered_by = Order.Status.DELIVERED, timezone.now(), request.user
                o.save(update_fields=["status", "delivered_at", "delivered_by", "updated_at"])
                if hasattr(o, "appointment"):
                    o.appointment.status = "done"
                    o.appointment.save(update_fields=["status"])
                AuditLog.log("order_delivered", request, order=o.code)
                n += 1
        self.message_user(request, f"{n} سفارش تحویل شد.", messages.SUCCESS)
