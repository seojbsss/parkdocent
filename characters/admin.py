from django.contrib import admin

from .models import Character


@admin.register(Character)
class CharacterAdmin(admin.ModelAdmin):
    list_display = ("nickname", "user", "tone", "created_at")
    list_filter = ("tone",)
