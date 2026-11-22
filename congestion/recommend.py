"""
회원 맞춤 추천 — 연령대·관심사·한산 선호 × 공공데이터 혼잡도(get_congestion).
AI 없이 규칙으로 동작해요. 규칙(INTEREST_ZONES, PREFERRED_HOURS)은 데이터 담당과 함께 다듬으세요.

recommend() 가 돌려주는 카드 하나의 모양:
    {
        "zone": Zone,              # 추천 구역
        "interest": "run",         # 어떤 관심사 때문에 추천했는지
        "interest_label": "러닝",
        "date": date,
        "best_hour": 9,            # 선호 시간대 중 가장 한산한 시간
        "avoid_hour": 19 or None,  # 혼잡해서 피하면 좋은 시간
        "score": 23, "level": "여유", "level_code": "easy",
        "message": "러닝엔 북문 러닝코스 9시가 딱이에요! …",
    }
"""
from datetime import date

from accounts.models import INTEREST_LABELS

from .models import EventDay, Zone
from .services import LEVEL_CODE, get_congestion, to_level

# 관심사 → 추천 구역
INTEREST_ZONES = {
    "run": "북문 러닝코스",
    "walk": "북문 러닝코스",
    "pet": "북문 러닝코스",
    "swim": "올림픽수영장",
    "show": "KSPO DOME 주변",
    "picnic": "장미광장",
    "photo": "장미광장",
    "kids": "장미광장",
}

# 연령대별로 추천할 시간 범위 (근거와 함께 데이터 담당이 조정)
PREFERRED_HOURS = {
    "50대 이상": range(7, 13),     # 오전 위주
    "10대": range(10, 21),
}
DEFAULT_HOURS = range(8, 21)

# 관심사별로 말이 되는 시간 범위 (예: 아이와 함께는 밤 시간 제외)
INTEREST_HOURS = {
    "kids": range(9, 18),
    "picnic": range(10, 18),
    "photo": range(9, 18),
    "show": range(12, 20),
}

# 혼잡을 특히 피해야 하는 관심사 (아이·반려동물 동반)
SENSITIVE = {"kids", "pet"}


def _score(cars, zone):
    return min(100, round(cars / zone.capacity * 100))


def _eun_neun(word):
    """받침이 있으면 '은', 없으면 '는' (예: 장미광장은, 러닝코스는)"""
    last = word.strip()[-1]
    if "가" <= last <= "힣":
        return "은" if (ord(last) - 0xAC00) % 28 else "는"
    return "은"


def recommend(profile, visit_date=None, top=3, tone="다정"):
    visit_date = visit_date or date.today()
    event = EventDay.objects.filter(date=visit_date).first()
    age_hours = set(PREFERRED_HOURS.get(profile.age_group, DEFAULT_HOURS))
    interests = profile.interests or ["walk"]

    cards, used_zones = [], set()
    for interest in interests:
        zone = Zone.objects.filter(name=INTEREST_ZONES.get(interest, "")).first()
        if zone is None or zone.id in used_zones:
            continue
        used_zones.add(zone.id)

        # 연령대 시간 ∩ 관심사 시간. 겹치는 시간이 없으면 관심사 시간을 우선
        interest_hours = set(INTEREST_HOURS.get(interest, range(6, 24)))
        hours = sorted(age_hours & interest_hours) or sorted(interest_hours)

        r = get_congestion(zone, visit_date.weekday(), hours[0], event is not None, tone)
        hourly = dict(zip(r["hours"], r["hourly"]))
        candidates = {h: hourly[h] for h in hours if h in hourly}
        if not candidates:
            continue

        best = min(candidates, key=candidates.get)
        score = _score(candidates[best], zone)
        level = to_level(score)

        avoid = None
        if profile.prefers_quiet or interest in SENSITIVE:
            worst = max(candidates, key=candidates.get)
            if worst != best and to_level(_score(candidates[worst], zone)) == "혼잡":
                avoid = worst

        label = INTEREST_LABELS.get(interest, interest)
        message = f"[{label}] {zone.name}{_eun_neun(zone.name)} {best}시가 가장 한산해요! ({level})"
        if avoid is not None:
            message += f" {avoid}시쯤은 붐비니 피하세요 💦"
        if event and interest != "show":
            message += f" 이날은 '{event.title}' 공연이 있어요."
        elif event and interest == "show":
            message += f" '{event.title}' 보러 가신다면 일찍 도착하는 걸 추천해요."

        cards.append({
            "zone": zone,
            "interest": interest,
            "interest_label": label,
            "date": visit_date,
            "best_hour": best,
            "avoid_hour": avoid,
            "score": score,
            "level": level,
            "level_code": LEVEL_CODE[level],
            "message": message,
        })

    if profile.prefers_quiet:
        cards.sort(key=lambda c: c["score"])          # 한산한 곳부터
    return cards[:top]
