"""공휴일을 DB에 넣는 명령어 — 특일 정보 API (한국천문연구원, data.go.kr 15012690).
실행: python manage.py load_holidays 2026          (.env 의 DATA_GO_KR_KEY 필요, 활용신청 먼저)
      python manage.py load_holidays 2026 --months 11 12

API 가 안 되면 admin 의 '공휴일'에서 직접 입력해도 돼요 (발표 기간 공휴일 몇 개면 충분).
※ 요청 주소·응답 형식은 활용신청 후 명세서와 한 번 대조해 주세요.
"""
import os
from datetime import datetime

import requests
from django.core.management.base import BaseCommand, CommandError

from congestion.models import Holiday

URL = "http://apis.data.go.kr/B090041/openapi/service/SpcdeInfoService/getRestDeInfo"


class Command(BaseCommand):
    help = "특일 정보 API 로 공휴일을 받아 저장해요"

    def add_arguments(self, parser):
        parser.add_argument("year", type=int)
        parser.add_argument("--months", type=int, nargs="*", default=list(range(1, 13)))

    def handle(self, *args, **options):
        key = os.getenv("DATA_GO_KR_KEY")
        if not key:
            raise CommandError(".env 에 DATA_GO_KR_KEY(디코딩 키)를 넣어 주세요.")

        saved = 0
        for month in options["months"]:
            params = {"ServiceKey": key, "solYear": options["year"], "solMonth": f"{month:02d}",
                      "_type": "json", "numOfRows": 50}
            try:
                res = requests.get(URL, params=params, timeout=20)
                res.raise_for_status()
                body = res.json()["response"]["body"]
            except Exception as e:
                raise CommandError(f"{month}월 요청 실패: {e}\n응답 앞부분: {getattr(res, 'text', '')[:200]}")

            items = body.get("items") or {}
            items = items.get("item", []) if isinstance(items, dict) else []
            if isinstance(items, dict):
                items = [items]
            for it in items:
                if it.get("isHoliday") != "Y":
                    continue
                d = datetime.strptime(str(it["locdate"]), "%Y%m%d").date()
                Holiday.objects.update_or_create(date=d, defaults={"name": it.get("dateName", "공휴일")})
                saved += 1

        self.stdout.write(self.style.SUCCESS(f"공휴일 {saved}개 저장 완료"))
