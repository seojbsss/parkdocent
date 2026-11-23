"""올림픽수영장 강좌정보 CSV → 요일 × 시간대 정원 합계(ClassLoad) 저장.
실행: python manage.py load_classload data/raw/올림픽수영장_강좌정보.csv
      python manage.py load_classload <파일> --month 2026-01 --keyword 수영

--month   : 'YYYY-MM' (없으면 CSV 에서 가장 최근 시작월)
--keyword : 강좌코드명에 이 단어가 들어간 강좌만 (예: 수영 — 가요교실 같은 비수영 강좌 제외)
"""
import pandas as pd
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from congestion.classload import aggregate_classes
from congestion.models import ClassLoad


class Command(BaseCommand):
    help = "강좌정보 CSV 를 요일×시간대 정원 합계로 집계해 저장해요"

    def add_arguments(self, parser):
        parser.add_argument("path")
        parser.add_argument("--month", default=None)
        parser.add_argument("--keyword", default=None)
        parser.add_argument("--facility", default="올림픽수영장")

    def handle(self, *args, **options):
        df = None
        for enc in ("cp949", "utf-8-sig"):
            try:
                df = pd.read_csv(options["path"], encoding=enc)
                break
            except UnicodeDecodeError:
                continue
            except FileNotFoundError:
                raise CommandError(f"{options['path']} 파일이 없어요.")
        if df is None:
            raise CommandError("CSV 인코딩을 읽을 수 없어요.")

        table, month = aggregate_classes(df, options["month"], options["keyword"])
        if table.empty:
            raise CommandError(f"{month} 에 해당하는 강좌가 없어요. --month 값을 확인하세요.")

        facility = options["facility"]
        with transaction.atomic():
            ClassLoad.objects.filter(facility=facility).delete()
            ClassLoad.objects.bulk_create([
                ClassLoad(facility=facility, weekday=int(r.weekday), hour=int(r.hour), capacity_sum=int(r.capacity_sum))
                for r in table.itertuples(index=False)
            ])
        top = table.sort_values("capacity_sum", ascending=False).head(3)
        peaks = ", ".join(f"{'월화수목금토일'[int(r.weekday)]} {int(r.hour)}시({int(r.capacity_sum)}명)" for r in top.itertuples())
        self.stdout.write(self.style.SUCCESS(f"{month} 기준 {len(table)}칸 저장 완료 · 가장 붐비는 시간: {peaks}"))
