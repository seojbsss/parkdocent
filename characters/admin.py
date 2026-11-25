from django.contrib import admin

from .models import Character, CharacterJob


@admin.register(Character)
class CharacterAdmin(admin.ModelAdmin):
    list_display = ("nickname", "user", "tone", "is_main", "created_at")
    list_filter = ("tone", "is_main")


@admin.register(CharacterJob)
class CharacterJobAdmin(admin.ModelAdmin):
    """캐릭터 만들기 주문서. 실패 이유(error)는 여기서 확인해요."""
    list_display = ("nickname", "user", "status", "created_at", "updated_at")
    list_filter = ("status",)
    readonly_fields = ("id", "character", "error", "created_at", "updated_at")
