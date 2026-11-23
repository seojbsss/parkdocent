from django.contrib import admin

from .models import ClassLoad, CongestionStat, EventDay, Facility, Holiday, Report, Zone


@admin.register(Zone)
class ZoneAdmin(admin.ModelAdmin):
    list_display = ("name", "parking_lots", "lat", "lng")
    list_editable = ("parking_lots",)


@admin.register(CongestionStat)
class CongestionStatAdmin(admin.ModelAdmin):
    list_display = ("zone", "weekday", "hour", "holiday", "event_scale", "rain", "crowd_index", "parking_index", "factors")
    list_filter = ("zone", "weekday", "holiday", "event_scale", "rain")


@admin.register(EventDay)
class EventDayAdmin(admin.ModelAdmin):
    list_display = ("date", "title", "kind", "venue", "genre", "start_time", "end_time", "audience")
    list_filter = ("kind", "venue", "genre")
    date_hierarchy = "date"


@admin.register(Holiday)
class HolidayAdmin(admin.ModelAdmin):
    list_display = ("date", "name")


@admin.register(Facility)
class FacilityAdmin(admin.ModelAdmin):
    list_display = ("kind", "location", "detail", "lat", "lng", "note")
    list_filter = ("kind", "location")


@admin.register(ClassLoad)
class ClassLoadAdmin(admin.ModelAdmin):
    list_display = ("facility", "weekday", "hour", "capacity_sum")
    list_filter = ("facility", "weekday")


@admin.register(Report)
class ReportAdmin(admin.ModelAdmin):
    list_display = ("zone", "status", "created_at")
    list_filter = ("zone", "status")
