"""구역 4개를 DB에 넣는 명령어.  실행: python manage.py load_zones
좌표는 '올림픽공원 편의시설 정보' CSV 에서 뽑은 값이에요.
capacity 는 임시값(100) — 데이터 담당이 확정하면 여기나 admin 에서 고치세요.
"""
from django.core.management.base import BaseCommand

from congestion.models import Zone

ZONES = [
    # (이름, 위도, 경도, capacity, 관련 주차구역, 설명)
    ("KSPO DOME 주변", 37.5190, 127.1268, 100, "", "KSPO DOME(체조경기장)·핸드볼경기장 일대. 공연 날 가장 붐벼요."),
    ("올림픽수영장", 37.5207, 127.1270, 100, "", "올림픽수영장·88호수 수변무대 일대."),
    ("장미광장", 37.5130, 127.1275, 100, "", "장미광장·테니스장 일대."),
    ("북문 러닝코스", 37.5226, 127.1267, 100, "", "북2문·까치다리·몽촌토성 산책로 일대."),
]


class Command(BaseCommand):
    help = "구역 4개를 DB에 넣어요 (여러 번 실행해도 중복 안 생김)"

    def handle(self, *args, **options):
        for name, lat, lng, cap, lots, desc in ZONES:
            Zone.objects.update_or_create(
                name=name,
                defaults={"lat": lat, "lng": lng, "capacity": cap, "parking_lots": lots, "description": desc},
            )
        self.stdout.write(self.style.SUCCESS(f"구역 {len(ZONES)}개 저장 완료"))
