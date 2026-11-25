import uuid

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
    그림은 현수 님 PC의 캐릭터 생성기(워커)가 만들어서 올려줘요 → CharacterJob 참고.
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


JOB_STATUS = [
    ("pending", "대기 중"),
    ("running", "만드는 중"),
    ("done", "완료"),
    ("failed", "실패"),
]


class CharacterJob(models.Model):
    """캐릭터 만들기 '주문서' 하나.

    흐름: 사진 업로드 → CharacterJob(pending) 생성 → 현수 님 PC 워커가 가져감(running)
         → 포즈 4장을 올려주면 Character 생성 + 크레딧 차감(done) / 실패하면 failed (크레딧 그대로)
    ※ photo 는 임시 보관. 성공·실패 어느 쪽이든 끝나는 즉시 파일을 지워요.
    워커와 주고받는 주소는 characters/worker_api.py 참고."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="character_jobs")
    nickname = models.CharField("이름", max_length=20)
    tone = models.CharField("말투", max_length=10, choices=TONE_CHOICES, default="다정")
    photo = models.ImageField("임시 사진", upload_to="character_jobs/", blank=True)
    status = models.CharField("상태", max_length=10, choices=JOB_STATUS, default="pending")
    character = models.ForeignKey(
        Character, verbose_name="만들어진 캐릭터", null=True, blank=True,
        on_delete=models.SET_NULL, related_name="+",
    )
    error = models.TextField("실패 이유", blank=True)
    created_at = models.DateTimeField("요청 시각", auto_now_add=True)
    updated_at = models.DateTimeField("마지막 변경", auto_now=True)

    class Meta:
        verbose_name = "캐릭터 생성 작업"
        verbose_name_plural = "캐릭터 생성 작업"
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.nickname} ({self.user.username}) - {self.get_status_display()}"

    @property
    def is_active(self):
        return self.status in ("pending", "running")

    def delete_photo(self):
        """임시 사진 파일 삭제 (끝나면 꼭 불러요)."""
        if self.photo:
            self.photo.delete(save=False)
