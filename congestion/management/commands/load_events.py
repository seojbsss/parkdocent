"""공연·대관 일정 CSV → EventDay (기간을 하루 단위로 풀어서 저장).
실행: python manage.py load_events                       (기본: data/events_2026.csv)
      python manage.py load_events 다른파일.csv --replace   (기존 일정 전부 지우고 새로)

CSV 컬럼
  필수: title, venue, start_date(YYYY-MM-DD), end_date(YYYY-MM-DD)
  선택: kind(공연/대관), genre, audience(예상 관람객 수), start_time(HH:MM)

출처: 올림픽공원 홈페이지 공연정보(한국체육산업개발). 공연정보 Open API(data.go.kr 3037877)는
      공연 날짜가 구조화돼 있지 않은 과거 기록 위주라 캘린더용으로는 홈페이지 일정을 사용했어요.
※ 관람객 수는 공연장 규모로 넣은 추정값이에요 (KSPO DOME 15,000 / 올림픽홀 3,000 / 우리금융아트홀 1,200).
   실제와 다르면 CSV 나 admin 에서 고치세요.
"""
from datetime import datetime, timedelta

import pandas as pd
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from congestion.models import EventDay

REQUIRED = {"title", "venue", "start_date", "end_date"}


def _date(v):
    return datetime.strptime(str(v).strip()[:10], "%Y-%m-%d").date()


def _time(v):
    if v is None or (isinstance(v, float) and pd.isna(v)) or not str(v).strip():
        return None
    return datetime.strptime(str(v).strip()[:5], "%H:%M").time()


class Command(BaseCommand):
    help = "공연·대관 일정 CSV 를 날짜별 EventDay 로 저장해요"

    def add_arguments(self, parser):
        parser.add_argument("path", nargs="?", default="data/events_2026.csv")
        parser.add_argument("--replace", action="store_true", help="기존 일정을 모두 지우고 새로 넣기")

    def handle(self, *args, **options):
        try:
            df = pd.read_csv(options["path"], encoding="utf-8-sig", dtype=str)
        except FileNotFoundError:
            raise CommandError(f"{options['path']} 파일이 없어요.")

        missing = REQUIRED - set(df.columns)
        if missing:
            raise CommandError(f"CSV 에 필요한 컬럼이 없어요: {', '.join(sorted(missing))}")

        saved = 0
        with transaction.atomic():
            if options["replace"]:
                EventDay.objects.all().delete()
            for row in df.to_dict("records"):
                start, end = _date(row["start_date"]), _date(row["end_date"])
                if end < start:
                    start, end = end, start
                audience = row.get("audience")
                audience = int(float(audience)) if audience and str(audience).strip() not in ("", "nan") else None
                d = start
                while d <= end:
                    EventDay.objects.update_or_create(
                        date=d,
                        title=str(row["title"]).strip(),
                        defaults={
                            "venue": str(row["venue"]).strip(),
                            "kind": (row.get("kind") or "공연").strip() if isinstance(row.get("kind"), str) else "공연",
                            "genre": (row.get("genre") or "").strip() if isinstance(row.get("genre"), str) else "",
                            "audience": audience,
                            "start_time": _time(row.get("start_time")),
                        },
                    )
                    saved += 1
                    d += timedelta(days=1)

        self.stdout.write(self.style.SUCCESS(f"공연 {len(df)}건 → 날짜별 일정 {saved}줄 저장 완료"))
