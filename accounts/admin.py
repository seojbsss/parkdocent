from django.contrib import admin

from .models import Profile


@admin.register(Profile)
class ProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "credits", "age_group", "transport", "interests", "favorite_zone", "prefers_quiet")
    list_filter = ("age_group", "transport", "prefers_quiet")
    search_fields = ("user__username",)
