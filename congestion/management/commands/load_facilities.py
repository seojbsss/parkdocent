"""편의시설 CSV 를 DB(Facility)에 넣는 명령어.
실행: python manage.py load_facilities data/raw/올림픽공원_편의시설정보.csv

CSV 컬럼: 순번, 구분, 위치, 상세위치, 위도, 경도, 비고  (data.go.kr 15089799, 2021년 기준)
기본으로 쓰레기통은 빼고 넣어요 (--all 이면 전부).
"""
import pandas as pd
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction

from congestion.models import Facility

SKIP_KINDS = {"쓰레기통"}


def read_csv_any(path):
    for enc in ("utf-8-sig", "cp949"):
        try:
            return pd.read_csv(path, encoding=enc)
        except UnicodeDecodeError:
            continue
    raise CommandError(f"{path} 인코딩을 읽을 수 없어요.")


class Command(BaseCommand):
    help = "편의시설 CSV 를 Facility 로 저장해요 (기존 값은 지우고 새로 넣음)"

    def add_arguments(self, parser):
        parser.add_argument("path")
        parser.add_argument("--all", action="store_true", help="쓰레기통까지 전부 넣기")

    def handle(self, *args, **options):
        try:
            df = read_csv_any(options["path"])
        except FileNotFoundError:
            raise CommandError(f"{options['path']} 파일이 없어요.")

        need = {"구분", "위치", "위도", "경도"}
        if need - set(df.columns):
            raise CommandError(f"필요한 컬럼이 없어요: {', '.join(sorted(need - set(df.columns)))}")

        objs = []
        for row in df.to_dict("records"):
            kind = str(row["구분"]).strip()
            if not options["all"] and kind in SKIP_KINDS:
                continue
            if pd.isna(row["위도"]) or pd.isna(row["경도"]):
                continue
            objs.append(Facility(
                kind=kind,
                location=str(row["위치"]).strip(),
                detail=str(row.get("상세위치") or "").strip() if pd.notna(row.get("상세위치")) else "",
                lat=float(row["위도"]),
                lng=float(row["경도"]),
                note=str(row.get("비고") or "").strip() if pd.notna(row.get("비고")) else "",
            ))

        with transaction.atomic():
            Facility.objects.all().delete()
            Facility.objects.bulk_create(objs)
        self.stdout.write(self.style.SUCCESS(f"편의시설 {len(objs)}곳 저장 완료"))
