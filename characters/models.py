from django.conf import settings
from django.db import models

TONE_CHOICES = [("다정", "다정"), ("씩씩", "씩씩"), ("츤데레", "츤데레")]


class Character(models.Model):
    """사용자 사진을 도트화한 캐릭터. 결과 화면에서 걸어 다니며 브리핑해요.
    ※ 원본 사진은 저장하지 않고, 도트화된 PNG 만 저장해요 (characters/pixelate.py)."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="characters")
    image = models.ImageField("도트 캐릭터 이미지", upload_to="characters/")
    nickname = models.CharField("이름", max_length=20)
    tone = models.CharField("말투", max_length=10, choices=TONE_CHOICES, default="다정")
    is_main = models.BooleanField("대표 캐릭터", default=False)
    created_at = models.DateTimeField("만든 날", auto_now_add=True)

    class Meta:
        verbose_name = "캐릭터"
        verbose_name_plural = "캐릭터"
        ordering = ["-is_main", "-created_at"]

    def __str__(self):
        return f"{self.nickname} ({self.user.username})"
