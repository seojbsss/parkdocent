"""
주변 도로 소통 — 서울 열린데이터광장 '서울시 실시간 도시데이터'(citydata)

· 장소 하나('올림픽공원')를 부르면 주변 도로 구간들의 속도·소통 등급과 좌표가 와요.
  → 구역(Zone) 좌표에서 가장 가까운 도로 구간 2개로 그 구역의 도로 등급을 정해요.
  → 구간 정보가 없으면 공원 전체 평균(AVG_ROAD_DATA)을 써요.
· 실시간 값이라 '오늘 · 지금 시각(±1시간)'일 때만 보여줘요. 다른 날짜는 None → 화면에서 도로 칸 숨김.
· 5분 동안 결과를 기억해요(캐시). 실패하면 2분 동안 다시 안 불러요. 실패해도 화면은 그대로(None).

.env
    SEOUL_API_KEY=서울 열린데이터광장 일반 인증키
    SEOUL_CITYDATA_PLACE=올림픽공원        (선택, 120장소 목록의 이름과 똑같이)

※ 주소가 포트 8088 이라 강의장처럼 막힌 네트워크에서는 연결이 안 될 수 있어요 → None 으로 조용히 넘어가요.
   터미널에 [도로] … 로 이유가 찍혀요.

services.get_road_level() 이 road_level_for() 를 불러요. 돌려주는 값은 RoadLevel(글자처럼 쓰는 값):
    {{ result.road_level }}        → "서행"
    {{ result.road_level.road }}   → "올림픽로"     (구간 정보 없으면 "공원 주변 도로")
    {{ result.road_level.speed }}  → 18             (km/h)
    {{ result.road_level.time }}   → "10:40"        (서울시 갱신 시각)
    {{ result.road_level.message }}→ 서울시 안내 문장 (있으면)
"""
import json
import os
import urllib.error
import urllib.parse
import urllib.request

from django.core.cache import cache
from django.utils import timezone

from .personal import _distance_m

BASE_URL = "http://openapi.seoul.go.kr:8088"
TIMEOUT = 6
CACHE_SECONDS = 5 * 60
FAIL_CACHE_SECONDS = 2 * 60
NEAREST_LINKS = 2


class RoadLevel(str):
    """'원활'/'서행'/'정체' 글자 그대로 쓰면서 도로 이름·속도도 들고 다니는 값"""

    def __new__(cls, level, road="", speed=None, time="", message=""):
        obj = super().__new__(cls, level)
        obj.level, obj.road, obj.speed, obj.time, obj.message = level, road, speed, time, message
        return obj


def level_from_speed(spd):
    """서울시 기준: 25km/h 이상 원활 / 15~25 서행 / 15 이하 정체"""
    if spd is None:
        return None
    return "원활" if spd >= 25 else "서행" if spd > 15 else "정체"


def _float(v):
    try:
        return float(v)
    except (TypeError, ValueError):
        return None


def _xy(text):
    """'126.97_37.57' → (위도 37.57, 경도 126.97)"""
    try:
        lng, lat = str(text).split("_")[:2]
        return float(lat), float(lng)
    except (ValueError, AttributeError):
        return None


def _find(obj, test):
    """응답 JSON 안에서 조건에 맞는 첫 값 찾기 (구조가 조금 바뀌어도 동작하게)"""
    if test(obj):
        return obj
    if isinstance(obj, dict):
        items = obj.values()
    elif isinstance(obj, list):
        items = obj
    else:
        return None
    for v in items:
        found = _find(v, test)
        if found is not None:
            return found
    return None


def parse(data):
    """citydata 응답 → {"avg": {...} 또는 None, "links": [...]}"""
    avg = _find(data, lambda o: isinstance(o, dict) and "ROAD_TRAFFIC_IDX" in o)
    links_raw = _find(data, lambda o: isinstance(o, list) and o and isinstance(o[0], dict) and "LINK_ID" in o[0]) or []

    links = []
    for l in links_raw:
        start, end = _xy(l.get("START_ND_XY")), _xy(l.get("END_ND_XY"))
        if not (start and end):
            continue
        spd = _float(l.get("SPD"))
        links.append({
            "road": l.get("ROAD_NM", ""),
            "speed": spd,
            "idx": l.get("IDX") or level_from_speed(spd),
            "mid": ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2),
        })

    avg_info = None
    if avg:
        spd = _float(avg.get("ROAD_TRAFFIC_SPD"))
        t = str(avg.get("ROAD_TRFFIC_TIME") or avg.get("ROAD_TRAFFIC_TIME") or "")
        avg_info = {
            "level": avg.get("ROAD_TRAFFIC_IDX") or level_from_speed(spd),
            "speed": spd,
            "time": t[-5:] if len(t) >= 5 else t,
            "message": avg.get("ROAD_MSG", ""),
        }
    return {"avg": avg_info, "links": links}


def fetch():
    """서울시에 물어보기 (5분 캐시). 실패하면 None."""
    key = os.getenv("SEOUL_API_KEY", "").strip()
    if not key:
        return None
    cached = cache.get("road:citydata")
    if cached is not None:
        return cached or None                      # {} = 최근 실패

    place = os.getenv("SEOUL_CITYDATA_PLACE", "올림픽공원").strip()
    url = f"{BASE_URL}/{key}/json/citydata/1/5/{urllib.parse.quote(place)}"
    try:
        with urllib.request.urlopen(url, timeout=TIMEOUT) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        result = _find(data, lambda o: isinstance(o, dict) and "RESULT.CODE" in o) or {}
        if result and result.get("RESULT.CODE") != "INFO-000":
            raise RuntimeError(f"{result.get('RESULT.CODE')} {result.get('RESULT.MESSAGE', '')}")
        parsed = parse(data)
        if not parsed["avg"] and not parsed["links"]:
            raise RuntimeError("응답에 도로 정보가 없음 (장소 이름 확인: SEOUL_CITYDATA_PLACE)")
        cache.set("road:citydata", parsed, CACHE_SECONDS)
        return parsed
    except Exception as e:
        print(f"[도로] 불러오기 실패 → 도로 칸 숨김: {e}")
        cache.set("road:citydata", {}, FAIL_CACHE_SECONDS)
        return None


def for_zone(parsed, zone):
    """구역 좌표에서 가까운 도로 구간 2개 → RoadLevel. 구간이 없으면 공원 평균."""
    avg = parsed.get("avg") or {}
    links = [l for l in parsed.get("links", []) if l["speed"] is not None]
    if links and getattr(zone, "lat", None) is not None:
        near = sorted(links, key=lambda l: _distance_m(zone.lat, zone.lng, *l["mid"]))[:NEAREST_LINKS]
        spd = round(sum(l["speed"] for l in near) / len(near))
        roads = list(dict.fromkeys(l["road"] for l in near if l["road"]))
        return RoadLevel(level_from_speed(spd), road="·".join(roads) or "공원 주변 도로", speed=spd,
                         time=avg.get("time", ""), message=avg.get("message", ""))
    if avg.get("level"):
        spd = avg.get("speed")
        return RoadLevel(avg["level"], road="공원 주변 도로", speed=round(spd) if spd is not None else None,
                         time=avg.get("time", ""), message=avg.get("message", ""))
    return None


def road_level_for(zone, d, hour):
    """오늘 · 지금(±1시간)일 때만 실시간 도로 등급. 아니면 None."""
    now = timezone.localtime()
    if d != now.date() or abs(int(hour) - now.hour) > 1:
        return None
    parsed = fetch()
    return for_zone(parsed, zone) if parsed else None
