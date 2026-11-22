"""
혼잡도 계산 — 데이터 담당(이현수)이 채우는 파일.

★ 팀 약속: get_congestion() 이 돌려주는 딕셔너리 모양(키 이름)은 바꾸지 않는다. ★
    {
        "level": "혼잡",            # 여유 / 보통 / 혼잡
        "level_code": "busy",       # easy / normal / busy  (CSS 클래스용)
        "score": 82,                # 0~100
        "message": "…",             # 캐릭터 말풍선 문장
        "best_hour": 15,            # 가장 한산한 시간
        "hours": [6, 7, …, 23],     # 그래프 x축
        "hourly": [120, 150, …],    # 그래프 y축 (시간대별 예상 차량 수)
    }

지금은 HourlyStat(평균표)이 DB에 있으면 그걸 쓰고,
없으면 _fake_cars() 의 임시 패턴으로 그럴듯한 값을 만들어요.
→ 진짜 평균표를 load_stats 로 넣으면 자동으로 진짜 값이 나와요.
"""
from datetime import date, timedelta

from .models import EventDay, HourlyStat

HOURS = list(range(6, 24))
LEVEL_CODE = {"여유": "easy", "보통": "normal", "혼잡": "busy"}

# 말투 × 단계 = 9개 문장 ({zone}, {best} 자리에 값이 들어가요)
MESSAGES = {
    ("다정", "여유"): "{zone}은 지금 한산해요. 천천히 즐기다 오세요!",
    ("다정", "보통"): "{zone}은 적당히 붐벼요. {best}시에 오면 더 여유로워요.",
    ("다정", "혼잡"): "{zone}이 많이 붐벼요 💦 {best}시에 오는 걸 추천해요!",
    ("씩씩", "여유"): "{zone} 텅텅! 지금 바로 출발!",
    ("씩씩", "보통"): "{zone} 보통이야! {best}시면 더 좋아!",
    ("씩씩", "혼잡"): "{zone} 북적북적 💦 {best}시로 작전 변경!",
    ("츤데레", "여유"): "{zone}? 지금 한산하네. 딱히 가라는 건 아니고.",
    ("츤데레", "보통"): "{zone} 보통이야. {best}시가 낫다고... 그냥 그렇다고.",
    ("츤데레", "혼잡"): "{zone} 엄청 붐벼 💦 {best}시에 가. 걱정돼서 하는 말 아니야.",
}


def to_level(score):
    """점수 → 단계. 경계값(40, 70)은 데이터 분포를 보고 데이터 담당이 조정해요."""
    if score <= 40:
        return "여유"
    if score <= 70:
        return "보통"
    return "혼잡"


def _fake_cars(zone, weekday, hour, has_event):
    """[임시] 평균표가 아직 없을 때 쓰는 가짜 패턴. 진짜 데이터가 들어오면 안 쓰여요."""
    base = 20 + 40 * max(0, 1 - abs(hour - 14) / 8)        # 오후 2시쯤이 가장 많음
    if weekday >= 5:                                         # 주말
        base *= 1.5
    if has_event and 16 <= hour <= 22:                       # 공연 있는 날 저녁
        base *= 1.9
    return round(base * zone.capacity / 100, 1)


def get_congestion(zone, weekday, hour, has_event, tone="다정"):
    stats = HourlyStat.objects.filter(zone=zone, weekday=weekday, has_event=has_event)
    hourly_map = {s.hour: s.avg_cars for s in stats}
    if not hourly_map:                                       # 평균표 없음 → 임시 패턴
        hourly_map = {h: _fake_cars(zone, weekday, h, has_event) for h in HOURS}

    hourly = [hourly_map.get(h, 0) for h in HOURS]
    scores = {h: min(100, round(hourly_map.get(h, 0) / zone.capacity * 100)) for h in HOURS}

    hour = min(max(hour, HOURS[0]), HOURS[-1])
    score = scores[hour]
    level = to_level(score)
    best_hour = min(scores, key=scores.get)
    message = MESSAGES.get((tone, level), MESSAGES[("다정", level)]).format(zone=zone.name, best=best_hour)

    return {
        "level": level,
        "level_code": LEVEL_CODE[level],
        "score": score,
        "message": message,
        "best_hour": best_hour,
        "hours": HOURS,
        "hourly": hourly,
    }


def get_week_calendar(zone, start=None, tone="다정"):
    """오늘부터 7일 동안, 그날 가장 붐비는 시간 기준으로 색을 정해요."""
    start = start or date.today()
    week = []
    for i in range(7):
        d = start + timedelta(days=i)
        event = EventDay.objects.filter(date=d).first()
        r = get_congestion(zone, d.weekday(), 14, event is not None, tone)
        peak = max(r["hourly"]) if r["hourly"] else 0
        peak_hour = r["hours"][r["hourly"].index(peak)] if r["hourly"] else 14
        level = to_level(min(100, round(peak / zone.capacity * 100)))
        week.append({
            "date": d,
            "level": level,
            "level_code": LEVEL_CODE[level],
            "peak_hour": peak_hour,
            "best_hour": r["best_hour"],
            "event": event.title if event else "",
        })
    return week
