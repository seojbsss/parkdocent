"""
회원 맞춤 추천 — 프로필(연령대·이동수단·관심 운동·관심 장소) × 혼잡도(get_congestion).
AI 없이 규칙으로 동작해요. 규칙(INTEREST_ZONES, PREFERRED_HOURS, INTEREST_HOURS)은 데이터 담당과 함께 다듬으세요.

recommend() 가 돌려주는 카드 하나의 모양:
    {
        "zone": Zone, "interest": "run", "interest_label": "러닝", "date": date,
        "best_hour": 9, "avoid_hour": 19 or None,
        "score": 23, "level": "여유", "level_code": "easy", "main_label": "인파 지수",
        "message": "[러닝] 북문 러닝코스는 9시가 가장 한산해요! …",
        "hints": ["가장 가까운 화장실은 …"],   # 개인화 보조 문장 (personal.py)
    }
"""
from datetime import date

from accounts.models import INTEREST_LABELS

from .models import Zone
from .personal import hints_for
from .services import LEVEL_CODE, get_congestion, josa, to_level

# 관심 운동·목적 → 추천 구역 (없는 건 관심 장소나 기본 구역으로)
INTEREST_ZONES = {
    "run": "북문 러닝코스",
    "walk": "북문 러닝코스",
    "pet": "북문 러닝코스",
    "swim": "올림픽수영장",
    "show": "KSPO DOME 주변",
    "tennis": "장미광장",          # 올림픽테니스장이 장미광장 옆
    "picnic": "장미광장",
    "photo": "장미광장",
    "kids": "장미광장",
    # "gym": 스포츠센터 구역이 생기면 연결
}

# 연령대별 추천 시간 범위 (근거와 함께 데이터 담당이 조정)
PREFERRED_HOURS = {
    "50대 이상": range(7, 13),     # 오전 위주
    "10대": range(10, 21),
}
DEFAULT_HOURS = range(8, 21)

# 관심 운동·목적별로 말이 되는 시간 범위
INTEREST_HOURS = {
    "kids": range(9, 18),
    "picnic": range(10, 18),
    "photo": range(9, 18),
    "show": range(12, 20),
}

SENSITIVE = {"kids", "pet"}        # 혼잡을 특히 피해야 하는 경우


def recommend(profile, visit_date=None, top=3, tone="다정"):
    visit_date = visit_date or date.today()
    transport = getattr(profile, "transport", "walk") or "walk"
    age_hours = set(PREFERRED_HOURS.get(profile.age_group, DEFAULT_HOURS))
    interests = list(profile.interests or ["walk"])

    # (관심사, 구역) 후보 — 관심 장소가 있으면 맨 앞에
    pairs = []
    fav = getattr(profile, "favorite_zone", None)
    if fav:
        pairs.append((interests[0], fav))
    for interest in interests:
        zone = Zone.objects.filter(name=INTEREST_ZONES.get(interest, "")).first()
        if zone:
            pairs.append((interest, zone))

    cards, used = [], set()
    for interest, zone in pairs:
        if zone.id in used:
            continue
        used.add(zone.id)

        interest_hours = set(INTEREST_HOURS.get(interest, range(6, 24)))
        hours = sorted(age_hours & interest_hours) or sorted(interest_hours)

        r = get_congestion(zone, visit_date, hours[0], transport, tone)
        index_by_hour = dict(zip(r["hours"], r["hourly"]))
        candidates = {h: index_by_hour[h] for h in hours if index_by_hour.get(h) is not None}
        if not candidates:
            continue

        best = min(candidates, key=candidates.get)
        score = candidates[best]
        level = to_level(score, r["bounds"])

        avoid = None
        if profile.prefers_quiet or interest in SENSITIVE:
            worst = max(candidates, key=candidates.get)
            if worst != best and to_level(candidates[worst], r["bounds"]) == "혼잡":
                avoid = worst

        label = INTEREST_LABELS.get(interest, interest)
        what = "주차가 가장 여유로워요" if transport == "car" else "가장 한산해요"
        message = f"[{label}] {josa(zone.name, '은는')} {best}시가 {what}! ({r['main_label']} {score}, {level})"
        if avoid is not None:
            message += f" {avoid}시쯤은 붐비니 피하세요 💦"
        if r["event"] and interest != "show":
            message += f" 이날은 '{r['event'].title}' {josa(r['event'].kind, '이가')} 있어요."
        elif r["event"] and interest == "show":
            message += f" '{r['event'].title}' 보러 가신다면 일찍 도착하는 걸 추천해요."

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
            "main_label": r["main_label"],
            "message": message,
            "hints": hints_for(zone, visit_date, best, transport, [interest]),
        })

    if profile.prefers_quiet:
        cards.sort(key=lambda c: c["score"])
    return cards[:top]
