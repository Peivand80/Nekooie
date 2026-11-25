from django.contrib import admin

from .models import Appointment, Holiday, WorkingHours


@admin.register(WorkingHours)
class WorkingHoursAdmin(admin.ModelAdmin):
    list_display = ["branch", "weekday", "open_time", "close_time", "slot_minutes", "capacity_per_slot"]
    list_filter = ["branch", "weekday"]


@admin.register(Holiday)
class HolidayAdmin(admin.ModelAdmin):
    list_display = ["date", "title", "branch"]


@admin.register(Appointment)
class AppointmentAdmin(admin.ModelAdmin):
    list_display = ["order", "branch", "start", "status"]
    list_filter = ["status", "branch", "start"]
    date_hierarchy = "start"
    search_fields = ["order__code", "order__user__mobile"]
    readonly_fields = ["order", "pickup_code"]
