import csv

from django.contrib import admin
from django.http import HttpResponse
from django.utils import timezone
from django.utils.html import format_html

from apps.core.models import AuditLog

from .models import Invoice


@admin.register(Invoice)
class InvoiceAdmin(admin.ModelAdmin):
    list_display = ["number", "buyer_name", "total", "issued_at", "tax_tracking_id", "print_link"]
    search_fields = ["number", "buyer_name", "buyer_mobile", "order__code"]
    date_hierarchy = "issued_at"
    readonly_fields = [f.name for f in Invoice._meta.fields if f.name not in ("tax_tracking_id", "tax_submitted_at")]
    exclude = ["buyer_national_code"]
    actions = ["export_for_tax"]

    def has_add_permission(self, request):
        return False

    def has_delete_permission(self, request, obj=None):
        return False  # فاکتور صادرشده هرگز حذف نمی‌شود؛ در صورت نیاز فاکتور برگشتی صادر کنید

    @admin.display(description="چاپ")
    def print_link(self, obj):
        return format_html('<a href="{}" target="_blank">نمایش/چاپ</a>', obj.get_absolute_url())

    @admin.action(description="خروجی CSV برای ارسال به سامانه مودیان / شرکت معتمد (TSP)")
    def export_for_tax(self, request, queryset):
        AuditLog.log("invoice_export", request, count=queryset.count())
        resp = HttpResponse(content_type="text/csv; charset=utf-8")
        resp["Content-Disposition"] = f'attachment; filename="invoices-{timezone.now():%Y%m%d}.csv"'
        resp.write("﻿")  # برای نمایش صحیح فارسی در اکسل
        w = csv.writer(resp)
        w.writerow(["شماره فاکتور", "تاریخ", "نام خریدار", "کد ملی خریدار", "موبایل", "شرح", "عیار", "وزن (گرم)",
                    "ارزش طلا", "اجرت", "حق‌العمل", "سود", "مالیات ارزش افزوده", "جمع کل (ریال)"])
        for inv in queryset:
            for ln in inv.lines:
                w.writerow([inv.number, timezone.localtime(inv.issued_at).strftime("%Y-%m-%d %H:%M"),
                            inv.buyer_name, inv.buyer_national_code, inv.buyer_mobile, ln["title"], ln["ayar"],
                            ln["weight"], ln["gold_value"], ln["wage"], ln["commission"], ln["profit"],
                            ln["vat"], ln["total"]])
        return resp
