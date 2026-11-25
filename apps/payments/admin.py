from django.contrib import admin

from .models import Payment


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ["order", "gateway", "amount", "status", "ref_id", "card_pan", "created_at", "verified_at"]
    list_filter = ["status", "gateway"]
    search_fields = ["order__code", "ref_id", "authority"]
    readonly_fields = [f.name for f in Payment._meta.fields]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False

    def get_readonly_fields(self, request, obj=None):
        # فقط وضعیت «نیازمند بازگشت وجه» قابل تغییر دستی است (پس از استرداد)
        ro = list(self.readonly_fields)
        if obj and obj.status == Payment.Status.NEEDS_REFUND:
            ro.remove("status")
        return ro
