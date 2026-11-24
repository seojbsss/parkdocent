"""
개인화 보조 — '개인화 보조 데이터'(이현수) 설계에 맞춤.
혼잡도 계산에는 쓰지 않고, 혼잡도 결과 옆에 붙는 설명·추천 문장만 만들어요.

우선순위 1 (데이터 확보됨): 수영장 강좌정보(ClassLoad), 편의시설(Facility)
우선순위 2·3 (테니스장 예약현황, 스포츠센터 강좌, 수목·장미광장)은 일정이 남으면 여기에 함수를 추가해요.
"""
from math import asin, cos, radians, sin, sqrt

from .models import ClassLoad, Facility

WEEKDAY_KO = "월화수목금토일"
FACILITY_NOTE = "편의시설 정보는 2021년 기준이라 실제와 다를 수 있어요."


def _distance_m(lat1, lng1, lat2, lng2):
    lat1, lng1, lat2, lng2 = map(radians, (lat1, lng1, lat2, lng2))
    a = sin((lat2 - lat1) / 2) ** 2 + cos(lat1) * cos(lat2) * sin((lng2 - lng1) / 2) ** 2
    return 6371000 * 2 * asin(sqrt(a))


def nearest_facility(zone, kinds):
    best, best_d = None, None
    for f in Facility.objects.filter(kind__in=kinds):
        d = _distance_m(zone.lat, zone.lng, f.lat, f.lng)
        if best_d is None or d < best_d:
            best, best_d = f, d
    return best, best_d


def swim_hint(visit_date, hour):
    """수영장 강좌가 몰리는 시간대 (요일 × 시간 정원 합계)."""
    wd = visit_date.weekday()
    rows = list(ClassLoad.objects.filter(facility="올림픽수영장", weekday=wd).order_by("-capacity_sum")[:2])
    if not rows:
        return None
    peaks = "·".join(f"{r.hour}시" for r in sorted(rows, key=lambda r: r.hour))
    msg = f"수영장은 {WEEKDAY_KO[wd]}요일 {peaks}에 강좌가 몰려요."
    now = ClassLoad.objects.filter(facility="올림픽수영장", weekday=wd, hour=hour).first()
    if now and now.capacity_sum >= rows[-1].capacity_sum:
        msg += f" 방문하려는 {hour}시도 강좌가 많은 시간이에요."
    return msg


def hints_for(zone, visit_date, hour, transport="walk", interests=None):
    """결과 화면·챗봇에 덧붙일 문장 리스트."""
    interests = set(interests or [])
    hints = []

    # 관심 운동: 수영 (또는 수영장 구역)
    if "swim" in interests or zone.name == "올림픽수영장":
        h = swim_hint(visit_date, hour)
        if h:
            hints.append(h)

    # 방문 목적: 공연 관람 / 자가용 → 관련 주차장
    if transport == "car" and zone.parking_lots:
        hints.append(f"{zone.name} 근처 주차장은 {zone.parking_lots.replace(',', ', ')}이에요.")

    # 러닝·산책·아이·반려동물 → 화장실·음수대
    if interests & {"run", "walk", "kids", "pet", "picnic"} or not interests:
        f, d = nearest_facility(zone, ["화장실"])
        if f:
            hints.append(f"가장 가까운 화장실은 {f.location} {f.detail}(약 {round(d, -1):.0f}m)이에요.".replace("  ", " "))
        if interests & {"run", "walk", "pet"}:
            w, wd = nearest_facility(zone, ["음수대"])
            if w:
                hints.append(f"음수대는 {w.location} {w.detail}에 있어요.".replace("  ", " "))

    # 간식·음료
    if interests & {"kids", "picnic", "show"}:
        s, sd = nearest_facility(zone, ["간이편의점", "식음료판매점"])
        if s:
            hints.append(f"가까운 편의점·매점: {s.location} {s.detail}".replace("  ", " ").strip())

    if any("화장실" in h or "음수대" in h or "편의점" in h for h in hints):
        hints.append(FACILITY_NOTE)
    return hints
