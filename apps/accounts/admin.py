from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils import timezone

from apps.core.models import AuditLog

from .models import OTPCode, User


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    ordering = ["-date_joined"]
    list_display = ["mobile", "first_name", "last_name", "kyc_status", "is_active", "is_staff", "date_joined"]
    list_filter = ["kyc_status", "is_active", "is_staff"]
    search_fields = ["mobile", "first_name", "last_name"]
    readonly_fields = ["masked_national_code", "kyc_verified_at", "date_joined", "last_login", "accepted_terms_at"]
    fieldsets = [
        (None, {"fields": ["mobile", "password"]}),
        ("اطلاعات هویتی", {"fields": ["first_name", "last_name", "masked_national_code", "birth_date", "email"]}),
        ("احراز هویت", {"fields": ["kyc_status", "kyc_note", "kyc_verified_at"]}),
        ("رضایت‌ها", {"fields": ["accepted_terms_at", "marketing_opt_in"]}),
        ("دسترسی‌ها", {"fields": ["is_active", "is_staff", "is_superuser", "groups", "user_permissions"]}),
        ("زمان‌ها", {"fields": ["last_login", "date_joined"]}),
    ]
    add_fieldsets = [(None, {"classes": ["wide"], "fields": ["mobile", "password1", "password2"]})]
    actions = ["approve_kyc", "reject_kyc"]

    @admin.display(description="کد ملی")
    def masked_national_code(self, obj):
        return obj.masked_national_code

    @admin.action(description="تایید احراز هویت (پس از بررسی مدارک)")
    def approve_kyc(self, request, queryset):
        n = queryset.update(kyc_status=User.KYC.VERIFIED, kyc_verified_at=timezone.now())
        for u in queryset:
            AuditLog.log("kyc_approved_by_staff", request, target=u.pk)
        self.message_user(request, f"{n} کاربر تایید شد.", messages.SUCCESS)

    @admin.action(description="رد احراز هویت")
    def reject_kyc(self, request, queryset):
        queryset.update(kyc_status=User.KYC.REJECTED)
        self.message_user(request, "رد شد.", messages.WARNING)


@admin.register(OTPCode)
class OTPAdmin(admin.ModelAdmin):
    list_display = ["mobile", "purpose", "attempts", "is_used", "created_at", "expires_at"]
    readonly_fields = [f.name for f in OTPCode._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False
