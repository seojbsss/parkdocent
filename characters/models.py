from django.conf import settings
from django.db import models

TONE_CHOICES = [("다정", "다정"), ("씩씩", "씩씩"), ("츤데레", "츤데레")]

# 캐릭터 포즈 4가지 — 챗봇이 상황에 맞춰 골라요 (congestion/chat.py 의 "pose")
POSES = {
    "base":  "기본",
    "aha":   "아하!(느낌표)",
    "happy": "신남",
    "think": "생각 중(물음표)",
}


class Character(models.Model):
    """사용자 사진으로 만든 캐릭터. 챗봇을 열면 화면을 돌아다니며 말풍선으로 알려줘요.
    포즈 4장: image(기본) + image_aha + image_happy + image_think.
    현수 님 생성기가 4장을 주면 다 저장하고, 예비용 도트화는 기본 1장만 → 나머지 포즈는 기본 그림으로 대신해요.
    ※ 원본 사진은 저장하지 않아요."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="characters")
    image = models.ImageField("기본 포즈", upload_to="characters/")
    image_aha = models.ImageField("아하! 포즈", upload_to="characters/", blank=True)
    image_happy = models.ImageField("신난 포즈", upload_to="characters/", blank=True)
    image_think = models.ImageField("생각 중 포즈", upload_to="characters/", blank=True)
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

    # ── 포즈 ──
    def pose_field(self, pose):
        return self.image if pose == "base" else getattr(self, f"image_{pose}")

    def pose_url(self, pose):
        """포즈 그림 주소. 그 포즈가 없으면 기본 포즈."""
        f = self.pose_field(pose) if pose in POSES else None
        return f.url if f else self.image.url

    def pose_urls(self):
        return {pose: self.pose_url(pose) for pose in POSES}

    def delete_images(self):
        for pose in POSES:
            f = self.pose_field(pose)
            if f:
                f.delete(save=False)
