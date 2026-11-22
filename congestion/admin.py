from django.contrib import admin

from .models import EventDay, HourlyStat, Report, Zone


@admin.register(Zone)
class ZoneAdmin(admin.ModelAdmin):
    list_display = ("name", "capacity", "parking_lots", "lat", "lng")
    list_editable = ("capacity", "parking_lots")


@admin.register(HourlyStat)
class HourlyStatAdmin(admin.ModelAdmin):
    list_display = ("zone", "weekday", "hour", "has_event", "avg_cars")
    list_filter = ("zone", "weekday", "has_event")


@admin.register(EventDay)
class EventDayAdmin(admin.ModelAdmin):
    list_display = ("date", "title", "venue")
    list_filter = ("venue",)
    date_hierarchy = "date"


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ("zone", "status", "created_at")
    list_filter = ("zone", "status")
