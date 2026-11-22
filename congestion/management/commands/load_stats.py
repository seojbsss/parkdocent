"""평균표 CSV 를 DB(HourlyStat)에 넣는 명령어 — 데이터 담당(이현수)용.
실행: python manage.py load_stats            (기본: data/hourly_stats.csv)
      python manage.py load_stats 다른파일.csv

CSV 에 꼭 있어야 하는 컬럼:  weekday, hour, has_event, avg_cars
(선택) zone 컬럼이 있으면 그 구역에만, 없으면 모든 구역에 같은 값을 넣어요.
"""
import pandas as pd
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from congestion.models import HourlyStat, Zone

REQUIRED = {"weekday", "hour", "has_event", "avg_cars"}


class Command(BaseCommand):
    help = "평균표 CSV 를 HourlyStat 으로 저장해요 (기존 값은 지우고 새로 넣음)"

    def add_arguments(self, parser):
        parser.add_argument("path", nargs="?", default="data/hourly_stats.csv")

    def handle(self, *args, **options):
        path = options["path"]
        try:
            df = pd.read_csv(path, encoding="utf-8-sig")
        except FileNotFoundError:
            raise CommandError(f"{path} 파일이 없어요.")

        missing = REQUIRED - set(df.columns)
        if missing:
            raise CommandError(f"CSV 에 필요한 컬럼이 없어요: {', '.join(sorted(missing))}")

        zones = {z.name: z for z in Zone.objects.all()}
        if not zones:
            raise CommandError("구역이 없어요. python manage.py load_zones 를 먼저 실행하세요.")

        has_event = df["has_event"].astype(str).str.lower().isin(["true", "1", "yes", "y"])
        objs = []
        for row, ev in zip(df.itertuples(index=False), has_event):
            targets = [zones[row.zone]] if "zone" in df.columns and row.zone in zones else zones.values()
            for zone in targets:
                objs.append(HourlyStat(zone=zone, weekday=int(row.weekday), hour=int(row.hour),
                                       has_event=bool(ev), avg_cars=float(row.avg_cars)))

        with transaction.atomic():
            HourlyStat.objects.all().delete()
            HourlyStat.objects.bulk_create(objs, batch_size=1000)

        self.stdout.write(self.style.SUCCESS(f"평균표 {len(objs)}줄 저장 완료"))
