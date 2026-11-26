"""
혼잡도 계산 — '혼잡도 구하는 방법 구체화'(이현수) 7번 출력 형식에 맞춤.

입력: 구역, 날짜·시간 (+ 이동수단, 말투)
출력(★ 팀 약속: 키 이름 바꾸지 않기 ★):
    {
        # 설계 7번 출력
        "crowd_index": 72,            # 인파 지수 0~100
        "parking_index": 88,          # 주차 지수 0~100
        "crowd_level": "보통",         # 여유 / 보통 / 혼잡
        "parking_level": "혼잡",
        "road_level": None,           # 도로 등급 원활/서행/정체 (TOPIS 실시간, 미연동이면 None)
        "factors": ["공연", "주말"],   # 주요 요인

        # 화면·캐릭터용 (이동수단에 맞는 '대표 지수' 기준)
        "main": "parking",            # crowd(도보·대중교통) / parking(자가용)
        "main_label": "주차 지수",
        "score": 88, "level": "혼잡", "level_code": "busy",
        "message": "…",               # 캐릭터 말풍선
        "best_hour": 10,              # 대표 지수가 가장 낮은 시간 (7~20시 중, BEST_HOURS)
        "hours": [6, …, 23],          # 그래프 x축
        "hourly": [..],               # 대표 지수 시간대별 (그래프 y축, 예측표에 없는 시간은 None)
        "hourly_crowd": [..], "hourly_parking": [..],
        "bounds": (40, 80),           # 대표 지수의 등급 경계
        "event": EventDay 또는 None, "event_scale": 0/1/2, "holiday": bool, "rain": bool,
    }

예측표(CongestionStat)가 DB에 있으면 그 값을 쓰고, 없으면 _fake() 임시 패턴을 써요.
→ 데이터 담당이 CSV 를 load_stats 로 넣으면 코드 수정 없이 진짜 값으로 바뀌어요.
"""
import re
from datetime import date, timedelta

from django.utils import timezone

from .models import CongestionStat, EventDay, Holiday

HOURS = list(range(6, 24))
BEST_HOURS = range(7, 21)      # '가장 한산한 시간' 추천은 7~20시 안에서만 (밤 11시 추천 방지)
LEVEL_CODE = {"여유": "easy", "보통": "normal", "혼잡": "busy"}

# 등급 경계 — 지수 < 앞값: 여유 / < 뒷값: 보통 / 이상: 혼잡
CROWD_BOUNDS = (40, 80)        # 설계 5번: 하위 40% 여유 / 40~80% 보통 / 상위 20% 혼잡
PARKING_BOUNDS = (40, 80)      # 주차장 혼잡도 정보(원활·혼잡·만차)와 맞도록 데이터 담당이 조정

# 공연 규모 구간 — 예상 관람객 수 기준 (데이터 담당이 조정)
BIG_EVENT_AUDIENCE = 10000     # 이 이상이면 대형(2), 미만이거나 모르면 중간(1)

WEEKDAY_KO = "월화수목금토일"

# 말투 × 단계 = 9개 문장 ({zone}, {zone_eun}=구역+은/는, {zone_i}=구역+이/가, {best} 자리에 값이 들어가요)
MESSAGES = {
    ("다정", "여유"): "{zone_eun} 지금 한산해! 천천히 즐기다 와 😊",
    ("다정", "보통"): "{zone_eun} 적당히 붐벼. {best}시에 오면 더 여유로울 거야!",
    ("다정", "혼잡"): "{zone_i} 많이 붐벼 💦 {best}시에 오는 걸 추천할게!",
    ("씩씩", "여유"): "{zone} 텅텅! 지금 바로 출발!",
    ("씩씩", "보통"): "{zone} 보통이야! {best}시면 더 좋아!",
    ("씩씩", "혼잡"): "{zone} 북적북적 💦 {best}시로 작전 변경!",
    ("츤데레", "여유"): "{zone}? 지금 한산하네. 딱히 가라는 건 아니고.",
    ("츤데레", "보통"): "{zone} 보통이야. {best}시가 낫다고... 그냥 그렇다고.",
    ("츤데레", "혼잡"): "{zone} 엄청 붐벼 💦 {best}시에 가. 걱정돼서 하는 말 아니야.",
}


# ───────────── 한국어 조사 ─────────────

def _has_batchim(word):
    last = str(word).strip()[-1:]
    if last and "가" <= last <= "힣":
        return (ord(last) - 0xAC00) % 28 != 0
    return True          # 영어·숫자로 끝나면 '은/이'로


def josa(word, pair):
    """josa("장미광장", "은는") → "장미광장은",  josa("러닝코스", "이가") → "러닝코스가" """
    return f"{word}{pair[0] if _has_batchim(word) else pair[1]}"


# ───────────── 조건 판단 ─────────────

def to_level(index, bounds=CROWD_BOUNDS):
    lo, hi = bounds
    if index < lo:
        return "여유"
    if index < hi:
        return "보통"
    return "혼잡"


def is_holiday(d):
    return Holiday.objects.filter(date=d).exists()


def event_info(d):
    """그날 가장 큰 공연·대관과 규모(0 없음 / 1 중간 / 2 대형)."""
    events = list(EventDay.objects.filter(date=d))
    if not events:
        return None, 0
    biggest = max(events, key=lambda e: e.audience or 0)
    scale = 2 if (biggest.audience or 0) >= BIG_EVENT_AUDIENCE else 1
    return biggest, scale


def will_rain(d):
    """강수 여부 — 오늘이면 기상청 초단기실황(지금 비·눈 오는지), 다른 날은 아직 모름(False).
    [선택] 내일·모레는 기상청 단기예보(getVilageFcst)의 PTY/POP 로 확장 가능."""
    if d != timezone.localdate():
        return False
    from .weather import get_today_weather          # 날씨 API 실패하면 None → 비 안 옴으로
    w = get_today_weather()
    return bool(w and w["is_raining"])


def get_road_level(zone, d, hour):
    """서울 실시간 도시데이터 → 구역 근처 도로 원활/서행/정체 ('오늘 지금'만, 아니면 None). congestion/road.py"""
    from .road import road_level_for
    return road_level_for(zone, d, hour)


# ───────────── 예측표 조회 ─────────────

def _lookup(zone, weekday, holiday, scale, rain):
    """조건에 맞는 예측표 행들 {hour: CongestionStat}. 딱 맞는 게 없으면 조건을 하나씩 풀어서 찾아요."""
    tries = [
        (holiday, scale, rain),
        (holiday, scale, False),
        (False, scale, rain),
        (False, scale, False),
        (False, min(scale, 1), False),
        (False, 0, False),
    ]
    for h, s, r in tries:
        rows = CongestionStat.objects.filter(zone=zone, weekday=weekday, holiday=h, event_scale=s, rain=r)
        found = {row.hour: row for row in rows}
        if found:
            return found
    return {}


# [임시] 구역별 붐비는 시간대 — (가운데 시각, 폭, 높이). 예측표가 들어오면 안 쓰여요.
FAKE_PEAKS = {
    "KSPO DOME 주변": [(14, 6, 25)],                      # 평소 한산, 공연 날 저녁에 크게 붐빔(아래 공연 보정)
    "올림픽수영장":   [(7, 1.5, 45), (10.5, 2, 55), (19.5, 2, 50)],   # 강좌 시간
    "장미광장":       [(15, 3, 55)],                      # 오후 나들이 (주말에 더 붐빔)
    "북문 러닝코스":  [(7, 1.5, 55), (20, 2, 60)],         # 아침·저녁 운동
}
FAKE_WEEKEND = {"장미광장": 1.5, "KSPO DOME 주변": 1.3, "올림픽수영장": 1.1, "북문 러닝코스": 1.2}
FAKE_PARKING_RATIO = {"KSPO DOME 주변": 1.1, "올림픽수영장": 0.9, "장미광장": 0.8, "북문 러닝코스": 0.5}


def _fake(zone, weekday, hour, holiday, scale, rain):
    """[임시] 예측표가 없을 때 쓰는 가짜 패턴 → (인파, 주차, 요인 리스트). 구역마다 붐비는 시간이 달라요."""
    peaks = FAKE_PEAKS.get(zone.name, [(14, 8, 45)])
    crowd = 12 + sum(h * max(0.0, 1 - abs(hour - c) / w) for c, w, h in peaks)
    parking = crowd * FAKE_PARKING_RATIO.get(zone.name, 0.8)
    if weekday >= 5 or holiday:
        crowd *= FAKE_WEEKEND.get(zone.name, 1.4)
        parking *= FAKE_WEEKEND.get(zone.name, 1.4) + 0.1
    if scale and 16 <= hour <= 22:
        near_dome = zone.name.startswith("KSPO")
        boost = (2.2 if scale == 2 else 1.6) if near_dome else (1.3 if scale == 2 else 1.1)
        crowd *= boost
        parking *= boost + 0.3
    if rain and zone.name != "올림픽수영장":            # 실내 수영장은 비 영향 적음
        crowd *= 0.6
    return min(100, round(crowd)), min(100, round(parking)), []


def _computed_factors(weekday, holiday, scale, rain, event):
    f = []
    if event:
        f.append("대형 공연" if scale == 2 else event.kind)
    if holiday:
        f.append("공휴일")
    elif weekday >= 5:
        f.append("주말")
    if rain:
        f.append("비")
    return f


# ───────────── 메인 함수 ─────────────

def get_congestion(zone, visit_date, hour, transport="walk", tone="다정"):
    weekday = visit_date.weekday()
    holiday = is_holiday(visit_date)
    event, scale = event_info(visit_date)
    rain = will_rain(visit_date)

    rows = _lookup(zone, weekday, holiday, scale, rain)
    crowd, parking, row_factors = {}, {}, {}
    for h in HOURS:
        if rows:                                   # 예측표가 있으면 예측표에 있는 시간만 사용 (없는 시간은 None)
            if h in rows:
                crowd[h] = round(rows[h].crowd_index)
                parking[h] = round(rows[h].parking_index)
                row_factors[h] = [x.strip() for x in re.split(r"[;,]", rows[h].factors) if x.strip()]   # ';' 또는 ',' 로 구분
            else:
                crowd[h], parking[h], row_factors[h] = None, None, []
        else:                                      # 예측표가 아예 없으면 임시 패턴
            crowd[h], parking[h], row_factors[h] = _fake(zone, weekday, h, holiday, scale, rain)

    is_car = transport == "car"
    main_map = parking if is_car else crowd
    bounds = PARKING_BOUNDS if is_car else CROWD_BOUNDS
    known = {h: v for h, v in main_map.items() if v is not None}

    # 요청 시간에 값이 없으면 가장 가까운 시간 값 사용
    hour = min(max(hour, HOURS[0]), HOURS[-1])
    if hour not in known:
        hour = min(known, key=lambda h: abs(h - hour))

    score = main_map[hour]
    level = to_level(score, bounds)
    in_range = {h: v for h, v in known.items() if h in BEST_HOURS} or known
    best_hour = min(in_range, key=in_range.get)

    factors = row_factors[hour] or _computed_factors(weekday, holiday, scale, rain, event)

    message = MESSAGES.get((tone, level), MESSAGES[("다정", level)]).format(
        zone=zone.name, zone_eun=josa(zone.name, "은는"), zone_i=josa(zone.name, "이가"), best=best_hour,
    )
    if factors:
        message += f" (주요 요인: {', '.join(factors)})"

    return {
        "crowd_index": crowd[hour],
        "parking_index": parking[hour],
        "crowd_level": to_level(crowd[hour], CROWD_BOUNDS),
        "parking_level": to_level(parking[hour], PARKING_BOUNDS),
        "road_level": get_road_level(zone, visit_date, hour),
        "factors": factors,
        "main": "parking" if is_car else "crowd",
        "main_label": "주차 지수" if is_car else "인파 지수",
        "score": score,
        "level": level,
        "level_code": LEVEL_CODE[level],
        "message": message,
        "best_hour": best_hour,
        "hours": HOURS,
        "hourly": [main_map[h] for h in HOURS],
        "hourly_crowd": [crowd[h] for h in HOURS],
        "hourly_parking": [parking[h] for h in HOURS],
        "bounds": bounds,
        "event": event,
        "event_scale": scale,
        "holiday": holiday,
        "rain": rain,
    }


def get_week_calendar(zone, start=None, transport="walk", tone="다정"):
    """오늘부터 7일, 그날 대표 지수가 가장 높은 시간 기준으로 색을 정해요."""
    start = start or date.today()
    week = []
    for i in range(7):
        d = start + timedelta(days=i)
        r = get_congestion(zone, d, 14, transport, tone)
        peak = max(v for v in r["hourly"] if v is not None)
        level = to_level(peak, r["bounds"])
        week.append({
            "date": d,
            "level": level,
            "level_code": LEVEL_CODE[level],
            "peak_hour": r["hours"][r["hourly"].index(peak)],
            "best_hour": r["best_hour"],
            "event": r["event"].title if r["event"] else "",
            "holiday": r["holiday"],
        })
    return week
