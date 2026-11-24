"""혼잡도 예측표 CSV 를 DB(CongestionStat)에 넣는 명령어 — 데이터 담당(이현수)용.
실행: python manage.py load_stats                 (기본: data/congestion_table.csv)
      python manage.py load_stats 다른파일.csv

CSV 컬럼 (팀 약속)
  필수: weekday(0=월~6=일), hour(0~23), crowd_index(0~100), parking_index(0~100)
  선택: zone(구역 이름 — 없으면 모든 구역에 같은 값),
        holiday(0/1), event_scale(0 없음/1 중간/2 대형), rain(0/1), factors("공휴일;대형 공연(+16%)" — ; 또는 , 로 구분)
  → 처음엔 필수 컬럼만 있는 간단한 표로 시작하고, GLM 예측표가 나오면 같은 이름으로 교체하면 돼요.
"""
import pandas as pd
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from congestion.models import CongestionStat, Zone

REQUIRED = {"weekday", "hour", "crowd_index", "parking_index"}
TRUE = {"true", "1", "yes", "y", "t"}


def _flag(v):
    return str(v).strip().lower() in TRUE


class Command(BaseCommand):
    help = "혼잡도 예측표 CSV 를 CongestionStat 으로 저장해요 (기존 값은 지우고 새로 넣음)"

    def add_arguments(self, parser):
        parser.add_argument("path", nargs="?", default="data/congestion_table.csv")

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

        has = set(df.columns)
        objs, unknown = [], set()
        for row in df.to_dict("records"):
            if "zone" in has and pd.notna(row.get("zone")):
                if row["zone"] not in zones:
                    unknown.add(row["zone"])
                    continue
                targets = [zones[row["zone"]]]
            else:
                targets = list(zones.values())
            for zone in targets:
                objs.append(CongestionStat(
                    zone=zone,
                    weekday=int(row["weekday"]),
                    hour=int(row["hour"]),
                    holiday=_flag(row["holiday"]) if "holiday" in has else False,
                    event_scale=int(row["event_scale"]) if "event_scale" in has and pd.notna(row["event_scale"]) else 0,
                    rain=_flag(row["rain"]) if "rain" in has else False,
                    crowd_index=float(row["crowd_index"]),
                    parking_index=float(row["parking_index"]),
                    factors=str(row["factors"]) if "factors" in has and pd.notna(row["factors"]) else "",
                ))

        with transaction.atomic():
            CongestionStat.objects.all().delete()
            CongestionStat.objects.bulk_create(objs, batch_size=2000)

        if unknown:
            self.stdout.write(self.style.WARNING(f"DB에 없는 구역 이름은 건너뛰었어요: {', '.join(sorted(unknown))}"))
        self.stdout.write(self.style.SUCCESS(f"예측표 {len(objs)}줄 저장 완료"))
