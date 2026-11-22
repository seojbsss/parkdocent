from django.contrib import admin

from .models import Profile


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "credits", "age_group", "interests", "prefers_quiet")
    list_filter = ("age_group", "prefers_quiet")
    search_fields = ("user__username",)
