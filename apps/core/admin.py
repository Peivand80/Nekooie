from django.contrib import admin

from .models import AuditLog, Branch, BranchPhoto, ContactMessage, SiteSettings


@admin.register(SiteSettings)
class SiteSettingsAdmin(admin.ModelAdmin):
    fieldsets = [
        ("اطلاعات فروشگاه", {"fields": ["shop_name", "slogan", "phone", "mobile", "email", "address", "postal_code",
                                        "working_hours", "instagram", "telegram"]}),
        ("اطلاعات قانونی (فاکتور)", {"fields": ["legal_name", "economic_code", "business_license_no",
                                                "union_member_no", "enamad_html", "license_image", "packing_details"]}),
        ("قیمت‌گذاری و سفارش", {"fields": ["vat_percent", "default_profit_percent", "price_lock_seconds",
                                           "price_stale_minutes", "ordering_enabled", "ordering_disabled_message",
                                           "max_daily_grams_per_user"]}),
        ("تحویل", {"fields": ["max_delivery_days", "min_prepare_minutes"]}),
    ]

    def has_add_permission(self, request):
        return not SiteSettings.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


class BranchPhotoInline(admin.TabularInline):
    model = BranchPhoto
    extra = 1


@admin.register(Branch)
class BranchAdmin(admin.ModelAdmin):
    inlines = [BranchPhotoInline]
    list_display = ["name", "phone", "is_active"]


@admin.register(ContactMessage)
class ContactMessageAdmin(admin.ModelAdmin):
    list_display = ["name", "mobile", "subject", "is_handled", "created_at"]
    list_filter = ["is_handled"]
    list_editable = ["is_handled"]


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ["created_at", "action", "user", "ip"]
    list_filter = ["action"]
    search_fields = ["action", "user__mobile", "ip"]
    date_hierarchy = "created_at"

    def get_readonly_fields(self, request, obj=None):
        return [f.name for f in AuditLog._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
