"""
혼잡도 관련 모델 — '혼잡도 구하는 방법 구체화'(이현수) 설계에 맞춤.

- CongestionStat : 데이터 담당이 GLM 등으로 미리 계산한 예측표 (인파 지수·주차 지수, 0~100)
- EventDay       : 공연·대관 일정 (공연 규모·시작·종료 시간 = 모델 변수)
- Holiday        : 공휴일 (특일 정보 API)
- Facility       : 편의시설 (개인화 보조 — 가까운 화장실 등)
- ClassLoad      : 강좌 시간대별 정원 합계 (개인화 보조 — 수영장 붐비는 시간)
- Report         : (선택) 실시간 제보
"""
from django.db import models


class Zone(models.Model):
    """혼잡도를 알려주는 구역."""

    name = models.CharField("구역 이름", max_length=50, unique=True)
    lat = models.FloatField("위도")
    lng = models.FloatField("경도")
    parking_lots = models.CharField("관련 주차장", max_length=50, blank=True, help_text="예: P1A,P1B (주차장 혼잡도 데이터의 주차구역)")
    description = models.TextField("설명", blank=True)

    class Meta:
        verbose_name = "구역"
        verbose_name_plural = "구역"
        ordering = ["id"]

    def __str__(self):
        return self.name


class CongestionStat(models.Model):
    """예측표 한 줄 = (구역, 요일, 시간, 공휴일, 공연 규모, 강수) 조건의 예측 지수.
    데이터 담당이 만든 CSV 를 load_stats 명령어로 넣어요."""

    EVENT_SCALE_CHOICES = [(0, "없음"), (1, "중간"), (2, "대형")]

    zone = models.ForeignKey(Zone, on_delete=models.CASCADE, related_name="stats")
    weekday = models.IntegerField("요일", help_text="0=월 ~ 6=일")
    hour = models.IntegerField("시간", help_text="0~23")
    holiday = models.BooleanField("공휴일", default=False)
    event_scale = models.IntegerField("공연 규모", choices=EVENT_SCALE_CHOICES, default=0)
    rain = models.BooleanField("강수", default=False)
    crowd_index = models.FloatField("인파 지수", default=0, help_text="0~100 (2025년 분포 백분위)")
    parking_index = models.FloatField("주차 지수", default=0, help_text="0~100")
    factors = models.CharField("주요 요인", max_length=100, blank=True, help_text="쉼표로 구분. 예: 공연,주말")

    class Meta:
        verbose_name = "혼잡도 예측표"
        verbose_name_plural = "혼잡도 예측표"
        indexes = [models.Index(fields=["zone", "weekday", "holiday", "event_scale", "rain", "hour"])]

    def __str__(self):
        return (f"{self.zone} {'월화수목금토일'[self.weekday]} {self.hour}시 "
                f"공휴일{'O' if self.holiday else 'X'} 공연{self.event_scale} 비{'O' if self.rain else 'X'}: "
                f"인파 {self.crowd_index} / 주차 {self.parking_index}")


class EventDay(models.Model):
    """공연·대관 일정. 공연정보·대관정보 데이터에서 넣거나 admin 에서 직접 입력해요."""

    KIND_CHOICES = [("공연", "공연"), ("대관", "대관")]

    date = models.DateField("날짜")
    title = models.CharField("공연·행사명", max_length=200)
    kind = models.CharField("구분", max_length=10, choices=KIND_CHOICES, default="공연")
    venue = models.CharField("공연장", max_length=50, blank=True, help_text="예: KSPO DOME, 핸드볼경기장")
    genre = models.CharField("장르", max_length=30, blank=True, help_text="예: 콘서트, 뮤지컬, 스포츠")
    start_time = models.TimeField("시작 시간", null=True, blank=True)
    end_time = models.TimeField("종료 시간", null=True, blank=True)
    audience = models.IntegerField("예상 관람객 수", null=True, blank=True, help_text="공연 규모 판단에 사용")

    class Meta:
        verbose_name = "공연·대관 일정"
        verbose_name_plural = "공연·대관 일정"
        ordering = ["date", "start_time"]

    def __str__(self):
        return f"{self.date} {self.title}"


class Holiday(models.Model):
    """공휴일. load_holidays 명령어(특일 정보 API)로 넣거나 admin 에서 직접 입력해요."""

    date = models.DateField("날짜", unique=True)
    name = models.CharField("이름", max_length=50)

    class Meta:
        verbose_name = "공휴일"
        verbose_name_plural = "공휴일"
        ordering = ["date"]

    def __str__(self):
        return f"{self.date} {self.name}"


class Facility(models.Model):
    """올림픽공원 편의시설 (2021년 기준 데이터). load_facilities 명령어로 넣어요."""

    kind = models.CharField("구분", max_length=20, help_text="화장실, 음수대, 간이편의점 …")
    location = models.CharField("위치", max_length=50)
    detail = models.CharField("상세 위치", max_length=100, blank=True)
    lat = models.FloatField("위도")
    lng = models.FloatField("경도")
    note = models.CharField("비고", max_length=100, blank=True)

    class Meta:
        verbose_name = "편의시설"
        verbose_name_plural = "편의시설"

    def __str__(self):
        return f"{self.kind} · {self.location} {self.detail}".strip()


class ClassLoad(models.Model):
    """강좌 시간대별 정원 합계 (요일 × 시간). load_classload 명령어로 강좌정보 CSV 에서 바로 만들어요."""

    facility = models.CharField("시설", max_length=30, default="올림픽수영장")
    weekday = models.IntegerField("요일", help_text="0=월 ~ 6=일")
    hour = models.IntegerField("시간")
    capacity_sum = models.IntegerField("정원 합계")

    class Meta:
        verbose_name = "강좌 시간대별 정원"
        verbose_name_plural = "강좌 시간대별 정원"
        ordering = ["facility", "weekday", "hour"]

    def __str__(self):
        return f"{self.facility} {'월화수목금토일'[self.weekday]} {self.hour}시: {self.capacity_sum}명"


class Report(models.Model):
    """(선택 기능) "지금 혼잡해요/한산해요" 실시간 제보."""

    STATUS_CHOICES = [("busy", "혼잡해요"), ("calm", "한산해요")]

    zone = models.ForeignKey(Zone, on_delete=models.CASCADE, related_name="reports")
    status = models.CharField("제보", max_length=10, choices=STATUS_CHOICES)
    created_at = models.DateTimeField("제보 시각", auto_now_add=True)

    class Meta:
        verbose_name = "실시간 제보"
        verbose_name_plural = "실시간 제보"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.zone} {self.get_status_display()} ({self.created_at:%m/%d %H:%M})"
