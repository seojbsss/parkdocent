from django.conf import settings
from django.db import models

# 연령대 — 개인정보 최소 수집: 생년월일 대신 연령대만 받아요
AGE_GROUPS = [
    ("10대", "10대"),
    ("20대", "20대"),
    ("30대", "30대"),
    ("40대", "40대"),
    ("50대 이상", "50대 이상"),
]

# 관심사 — 코드는 congestion/recommend.py 의 INTEREST_ZONES 와 짝이에요
INTEREST_CHOICES = [
    ("run", "러닝"),
    ("walk", "산책"),
    ("swim", "수영"),
    ("show", "공연 관람"),
    ("picnic", "피크닉"),
    ("photo", "꽃·사진"),
    ("kids", "아이와 함께"),
    ("pet", "반려동물과 함께"),
]
INTEREST_LABELS = dict(INTEREST_CHOICES)


class Profile(models.Model):
    """회원마다 하나씩. 크레딧 + 맞춤 추천에 쓰는 연령대·관심사."""

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    credits = models.IntegerField("남은 크레딧", default=3)
    age_group = models.CharField("연령대", max_length=10, choices=AGE_GROUPS, blank=True)
    interests = models.JSONField("관심사", default=list, blank=True, help_text='예: ["run", "pet"]')
    prefers_quiet = models.BooleanField("한산한 곳 선호", default=True)

    class Meta:
        verbose_name = "프로필"
        verbose_name_plural = "프로필"

    def __str__(self):
        return f"{self.user.username} (크레딧 {self.credits})"

    def interest_labels(self):
        return [INTEREST_LABELS.get(i, i) for i in (self.interests or [])]


def get_profile(user):
    """프로필이 없으면 만들어서 돌려줘요.
    (createsuperuser 로 만든 관리자 계정처럼 Profile 이 없는 경우에도 에러가 안 나게)"""
    profile, _ = Profile.objects.get_or_create(user=user)
    return profile
