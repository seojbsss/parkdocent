"""
오늘 날씨 — 기상청 단기예보 조회서비스 (data.go.kr 15084084, '기상청_단기예보 ((구)_동네예보) 조회서비스')

· 초단기실황(getUltraSrtNcst): 지금 기온·강수형태·1시간 강수량·습도·풍속   (매시 정각 발표, 40분쯤부터 조회 가능)
· 초단기예보(getUltraSrtFcst): 하늘상태(맑음·구름많음·흐림)               (매시 30분 발표, 45분쯤부터 조회 가능)

필요한 것: data.go.kr 에서 이 API '활용신청' → .env 의 DATA_GO_KR_KEY (공휴일 API와 같은 키)
키가 없거나, 인터넷이 안 되거나, 기상청이 늦게 응답하면 None 을 돌려줘요 → 화면에서 날씨 칸만 숨겨져요.
같은 결과를 30분 동안 기억해서(캐시) 화면을 열 때마다 기상청을 부르지 않아요.

get_today_weather() 가 돌려주는 모양:
    {
        "temp": 3.2,            # 기온 ℃
        "sky": "맑음",           # 맑음 / 구름많음 / 흐림 (모르면 "")
        "rain": "없음",          # 없음 / 비 / 비·눈 / 눈 / 빗방울 / 빗방울·눈날림 / 눈날림
        "is_raining": False,     # 비나 눈이 오는 중인지
        "rain_mm": 0.0,          # 1시간 강수량 mm
        "humidity": 45,          # 습도 %
        "wind": 1.8,             # 풍속 m/s
        "emoji": "☀️",
        "summary": "☀️ 맑음 3.2℃",
        "tip": "산책하기 좋은 날씨예요!",   # 한 줄 안내
        "base": "11/24 10:00 발표",
    }
"""
import json
import math
import os
import urllib.error
import urllib.parse
import urllib.request
from datetime import timedelta

from django.core.cache import cache
from django.utils import timezone

BASE_URL = "https://apis.data.go.kr/1360000/VilageFcstInfoService_2.0"
OLYMPIC_PARK = (37.5207, 127.1214)        # 올림픽공원 평화의광장 근처 (위도, 경도)
CACHE_SECONDS = 30 * 60
FAIL_CACHE_SECONDS = 5 * 60               # 실패도 5분은 기억 → 매번 기다리지 않게
TIMEOUT = 3                                # 3초 넘게 걸리면 포기 (메인 화면이 느려지지 않게)

PTY = {"0": "없음", "1": "비", "2": "비·눈", "3": "눈", "5": "빗방울", "6": "빗방울·눈날림", "7": "눈날림"}
SKY = {"1": "맑음", "3": "구름많음", "4": "흐림"}


# ───────────── 위경도 → 기상청 격자(nx, ny) ─────────────

def latlon_to_grid(lat, lng):
    """기상청 공식 변환식 (Lambert Conformal Conic). 서울시청(37.5665, 126.9780) → (60, 127)"""
    RE, GRID = 6371.00877, 5.0
    SLAT1, SLAT2, OLON, OLAT, XO, YO = 30.0, 60.0, 126.0, 38.0, 43, 136
    d = math.pi / 180.0
    re = RE / GRID
    slat1, slat2, olon, olat = SLAT1 * d, SLAT2 * d, OLON * d, OLAT * d
    sn = math.log(math.cos(slat1) / math.cos(slat2)) / math.log(
        math.tan(math.pi * 0.25 + slat2 * 0.5) / math.tan(math.pi * 0.25 + slat1 * 0.5))
    sf = math.tan(math.pi * 0.25 + slat1 * 0.5) ** sn * math.cos(slat1) / sn
    ro = re * sf / math.tan(math.pi * 0.25 + olat * 0.5) ** sn
    ra = re * sf / math.tan(math.pi * 0.25 + lat * d * 0.5) ** sn
    theta = lng * d - olon
    theta = (theta + math.pi) % (2 * math.pi) - math.pi
    theta *= sn
    return int(ra * math.sin(theta) + XO + 0.5), int(ro - ra * math.cos(theta) + YO + 0.5)


# ───────────── 발표 시각 계산 ─────────────

def _ncst_base(now):
    """초단기실황: 40분 전이면 한 시간 전 정각 발표분"""
    t = now - timedelta(hours=1) if now.minute < 40 else now
    return t.strftime("%Y%m%d"), t.strftime("%H00")


def _fcst_base(now):
    """초단기예보: 45분 전이면 한 시간 전 30분 발표분"""
    t = now - timedelta(hours=1) if now.minute < 45 else now
    return t.strftime("%Y%m%d"), t.strftime("%H30")


# ───────────── 기상청 부르기 ─────────────

def _service_key():
    key = os.getenv("DATA_GO_KR_KEY", "").strip()
    # 'Encoding' 키(%2B 같은 글자가 섞인 것)를 넣었어도 동작하게 한 번 풀어 줘요
    return urllib.parse.unquote(key) if "%" in key else key


def _call(operation, base_date, base_time, nx, ny):
    params = urllib.parse.urlencode({
        "serviceKey": _service_key(), "pageNo": 1, "numOfRows": 100, "dataType": "JSON",
        "base_date": base_date, "base_time": base_time, "nx": nx, "ny": ny,
    })
    req = urllib.request.Request(f"{BASE_URL}/{operation}?{params}", headers={"User-Agent": "Mozilla/5.0 parkdocent"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            body = resp.read().decode("utf-8")
    except urllib.error.HTTPError as e:      # 403 등: 기상청이 보낸 이유를 같이 보여줘요
        detail = e.read().decode("utf-8", "replace")[:200].replace("\n", " ")
        raise RuntimeError(f"HTTP {e.code} ({detail or '이유 없음'}) — data.go.kr 활용신청·승인 확인") from None
    data = json.loads(body)          # 키가 틀리면 XML 오류가 와서 여기서 실패 → None 처리
    header = data["response"]["header"]
    if header["resultCode"] != "00":
        raise RuntimeError(f"기상청 응답 오류 {header['resultCode']}: {header['resultMsg']}")
    return data["response"]["body"]["items"]["item"]


def _fetch(now, nx, ny):
    base_date, base_time = _ncst_base(now)
    ncst = {i["category"]: i["obsrValue"] for i in _call("getUltraSrtNcst", base_date, base_time, nx, ny)}

    sky = ""
    try:
        f_date, f_time = _fcst_base(now)
        items = [i for i in _call("getUltraSrtFcst", f_date, f_time, nx, ny) if i["category"] == "SKY"]
        if items:
            first = min(items, key=lambda i: (i["fcstDate"], i["fcstTime"]))   # 가장 가까운 시간
            sky = SKY.get(str(first["fcstValue"]), "")
    except Exception as e:
        print(f"[날씨] 하늘상태는 못 가져왔어요: {e}")

    temp = float(ncst.get("T1H", "nan"))
    rain = PTY.get(str(ncst.get("PTY", "0")), "없음")
    is_raining = rain != "없음"
    try:
        rain_mm = float(ncst.get("RN1", 0))
    except ValueError:                    # "강수없음" 같은 글자가 올 때
        rain_mm = 0.0

    if is_raining:
        emoji = "❄️" if "눈" in rain else "🌧️"
        label = rain
    else:
        emoji = {"맑음": "☀️", "구름많음": "⛅", "흐림": "☁️"}.get(sky, "🌤️")
        label = sky or "비 안 옴"

    return {
        "temp": temp,
        "sky": sky,
        "rain": rain,
        "is_raining": is_raining,
        "rain_mm": rain_mm,
        "humidity": int(float(ncst.get("REH", 0))),
        "wind": float(ncst.get("WSD", 0)),
        "emoji": emoji,
        "summary": f"{emoji} {label} {temp:.1f}℃",
        "tip": _tip(temp, is_raining, rain, float(ncst.get("WSD", 0))),
        "base": f"{int(base_date[4:6])}/{int(base_date[6:])} {base_time[:2]}:00 발표",
    }


def _tip(temp, is_raining, rain, wind):
    if is_raining:
        return "눈이 와요. 길이 미끄러우니 조심하세요!" if "눈" in rain else "비가 와요. 우산 챙기세요! 실내 시설(수영장·공연장)을 추천해요."
    if temp <= 0:
        return "영하예요. 따뜻하게 입고 오세요!"
    if temp >= 30:
        return "많이 더워요. 물 꼭 챙기고, 한낮은 피하세요!"
    if wind >= 9:
        return "바람이 세요. 모자·가벼운 소품 조심하세요!"
    if 12 <= temp <= 25:
        return "야외 운동하기 좋은 날씨예요!"
    return "산책하기 괜찮은 날씨예요."


# ───────────── 화면에서 쓰는 함수 ─────────────

def get_today_weather(lat=OLYMPIC_PARK[0], lng=OLYMPIC_PARK[1]):
    """오늘(지금) 올림픽공원 날씨. 실패하면 None."""
    if not _service_key():
        print("[날씨] .env 에 DATA_GO_KR_KEY 가 없어서 날씨 칸을 숨겨요")
        return None
    nx, ny = latlon_to_grid(lat, lng)
    now = timezone.localtime()
    cache_key = f"weather:{nx}:{ny}:{now:%Y%m%d%H}"

    cached = cache.get(cache_key)
    if cached is not None:
        return cached or None             # {} = 최근에 실패했음

    try:
        weather = _fetch(now, nx, ny)
        cache.set(cache_key, weather, CACHE_SECONDS)
        return weather
    except Exception as e:
        print(f"[날씨] 불러오기 실패 → 날씨 칸 숨김: {e}")
        cache.set(cache_key, {}, FAIL_CACHE_SECONDS)
        return None
