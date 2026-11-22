from django.db import models


class Zone(models.Model):
    """혼잡도를 알려주는 구역 (KSPO DOME 주변, 올림픽수영장, 장미광장, 북문 러닝코스)."""

    name = models.CharField("구역 이름", max_length=50, unique=True)
    capacity = models.IntegerField("수용 기준값", help_text="평균 차량 수 ÷ 이 값 × 100 = 혼잡도 점수. 데이터 담당이 정해요.")
    lat = models.FloatField("위도")
    lng = models.FloatField("경도")
    parking_lots = models.CharField("관련 주차구역", max_length=50, blank=True, help_text="예: P1A,P1B (주차장 혼잡도 데이터의 주차구역)")
    description = models.TextField("설명", blank=True)

    class Meta:
        verbose_name = "구역"
        verbose_name_plural = "구역"
        ordering = ["id"]

    def __str__(self):
        return self.name


class HourlyStat(models.Model):
    """pandas 로 만든 평균표 한 줄 = 이 모델 한 개. (load_stats 명령어로 넣어요)"""

    zone = models.ForeignKey(Zone, on_delete=models.CASCADE, related_name="stats")
    weekday = models.IntegerField("요일", help_text="0=월 ~ 6=일")
    hour = models.IntegerField("시간", help_text="0~23")
    has_event = models.BooleanField("공연 있음")
    avg_cars = models.FloatField("평균 차량 수")

    class Meta:
        verbose_name = "시간대별 평균"
        verbose_name_plural = "시간대별 평균"
        indexes = [models.Index(fields=["zone", "weekday", "has_event", "hour"])]

    def __str__(self):
        return f"{self.zone} {'월화수목금토일'[self.weekday]} {self.hour}시 공연{'O' if self.has_event else 'X'}: {self.avg_cars}"


class EventDay(models.Model):
    """공연·행사가 있는 날. 공연정보 데이터에서 넣거나 admin 에서 직접 입력해요."""

    date = models.DateField("날짜")
    title = models.CharField("공연·행사명", max_length=200)
    venue = models.CharField("장소", max_length=50, blank=True)

    class Meta:
        verbose_name = "공연일"
        verbose_name_plural = "공연일"
        ordering = ["date"]

    def __str__(self):
        return f"{self.date} {self.title}"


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
