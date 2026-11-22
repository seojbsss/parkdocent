from django.contrib import admin

from .models import Character


@admin.register(Character)
class CharacterAdmin(admin.ModelAdmin):
    list_display = ("nickname", "user", "tone", "is_main", "created_at")
    list_filter = ("tone", "is_main")
