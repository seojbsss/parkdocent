"""
제한형 챗봇 — '언제, 어디로 가세요?'를 캐릭터가 차례로 물어보고 혼잡도를 알려줘요.

AI 없이 규칙으로 동작해요. 브라우저(static/js/buddy.js)가 지금까지 모은 답을 보내면,
서버는 '아직 안 정해진 것' 중 다음 질문을 골라 돌려줘요. (서버는 대화를 저장하지 않아요)

모으는 답 (answers):
    date      : "2026-11-24"           ← 오늘/내일/토요일/일요일/날짜 고르기
    hour      : "15" 또는 "best"        ← best = 가장 한산한 시간으로
    zone      : 구역 id 또는 "auto"     ← auto = 하고 싶은 걸로 골라 주기
    activity  : "run" 등 (zone=auto 일 때만 물어봐요)
    transport : "walk" / "car"

돌려주는 모양 (reply):
    {
        "messages": ["말풍선1", "말풍선2"],
        "options":  [{"label": "오늘", "set": {"date": "2026-11-24"}},     ← 누르면 answers 에 합치기
                     {"label": "날짜 고르기", "input": "date", "key": "date"},  ← 날짜 입력칸
                     {"label": "자세히 보기", "href": "/result/?..."},          ← 링크
                     {"label": "처음부터", "reset": True}],
        "answers":  {...},   # 글자로 입력한 걸 알아들었으면 반영된 답
        "done":     True/False,
        "pose":     "base" / "aha" / "happy" / "think",   ← 캐릭터 포즈
        "bubble":   "캐릭터 머리 위 말풍선에 띄울 한 문장",
    }
포즈 규칙: 질문 = 기본, 처음 인사·캐릭터 설정 = 신남, 못 알아들음 = 생각 중(물음표),
          답을 고를 때마다 = 아하!("아하! 내일, 알겠어요!"), 공연·공휴일인 날 = 아하!,
          혼잡도 답: 여유 = 신남 / 보통 = 기본 / 혼잡 = 아하!(느낌표, 주의)
          → reply() 가 "bubbles" 에 차례대로 담아 줘요
          (입력 기다리는 중 "zzz"·서버 계산 중 포즈는 static/js/buddy.js 가 정해요)
※ 회원가입 때 넣은 관심사는 쓰지 않고, 챗봇에서 고른 답만으로 알려줘요.
"""
import re
from datetime import date, timedelta
from urllib.parse import urlencode

from accounts.models import INTEREST_CHOICES, INTEREST_LABELS

from .services import HOURS, WEEKDAY_KO, get_congestion, josa

HOUR_OPTIONS = [(9, "오전 9시"), (12, "점심 12시"), (15, "오후 3시"), (18, "저녁 6시"), (20, "밤 8시")]
TRANSPORT_OPTIONS = [("walk", "🚶 걸어서·대중교통"), ("car", "🚗 자가용")]

# 말투별 질문 문장
QUESTIONS = {
    "다정": {
        "hello": "안녕하세요! 저는 {name}{iyeyo}. 언제, 어디로 가세요? 혼잡도를 알려 드릴게요 😊",
        "date": "언제 가실 거예요?",
        "hour": "몇 시쯤 가세요?",
        "zone": "어디로 가세요?",
        "activity": "무엇을 하고 싶으세요? 딱 맞는 곳을 골라 드릴게요.",
        "transport": "어떻게 오세요?",
        "again": "더 궁금한 게 있으면 골라 주세요!",
        "unknown": "음, 잘 못 알아들었어요. 아래에서 골라 주세요!",
        "character": "제 모습을 바꾸고 싶으세요? 사진을 올리면 제가 그 모습으로 바뀌어요!",
    },
    "씩씩": {
        "hello": "안녕! 나는 {name}! 언제, 어디로 가? 혼잡도 바로 알려 줄게!",
        "date": "언제 가?",
        "hour": "몇 시에 가?",
        "zone": "어디로 가?",
        "activity": "뭐 하고 싶어? 딱 맞는 곳 골라 줄게!",
        "transport": "뭐 타고 와?",
        "again": "또 궁금한 거 있어? 골라 봐!",
        "unknown": "앗, 못 알아들었어! 아래에서 골라 줘!",
        "character": "내 모습 바꾸고 싶어? 사진 올리면 변신한다!",
    },
    "츤데레": {
        "hello": "...{name}{iyeyo}. 언제, 어디 가는데? 혼잡도 정도는 알려 줄게.",
        "date": "언제 갈 건데?",
        "hour": "몇 시쯤?",
        "zone": "어디 가는데?",
        "activity": "뭐 하고 싶은데? 골라 주는 건 이번만이야.",
        "transport": "뭐 타고 와?",
        "again": "더 물어볼 거 있으면 골라. 딱히 기다리는 건 아니고.",
        "unknown": "무슨 말인지 모르겠어. 그냥 아래에서 골라.",
        "character": "내 모습이 마음에 안 들어? ...사진 올리면 바꿔 줄게.",
    },
}

CHARACTER_WORDS = ("캐릭터", "사진", "모습", "변신", "외모", "설정")
# 정보 질문 신호 ("수영장 화장실 어디야?") vs 혼잡도 질문 신호 ("내일 수영장 붐벼?")
INFO_WORDS = ("어디", "얼마", "까지", "요금", "가격", "위치", "운영", "방법", "화장실", "음수대", "편의점", "매점",
              "자유수영", "예약", "입장료", "주차비", "누구", "왜", "어떻게", "뭐", "무슨", "있어", "있나", "알려")
CROWD_WORDS = ("붐비", "붐벼", "혼잡", "사람", "한산", "많아", "많을", "복잡", "여유", "북적")


def is_info_question(text):
    """혼잡도 말고 다른 정보를 묻는 질문인지 (그럼 키워드 대신 LLM 에게)"""
    t = text.replace(" ", "")
    return any(w in t for w in INFO_WORDS) and not any(w in t for w in CROWD_WORDS)
RESET_WORDS = ("처음", "다시", "리셋")


# ───────────── 작은 도우미 ─────────────

def _q(tone, key, **kw):
    return QUESTIONS.get(tone, QUESTIONS["다정"])[key].format(**kw)


def _iyeyo(name):
    """'공원이' → '예요', '도도' → '예요', '정빈' → '이에요'"""
    code = ord(name[-1]) - 0xAC00 if name else -1
    return "이에요" if 0 <= code <= 11171 and code % 28 else "예요"


def _date_label(d, today):
    if d == today:
        return "오늘"
    if d == today + timedelta(days=1):
        return "내일"
    return f"{d.month}/{d.day}({WEEKDAY_KO[d.weekday()]})"


def _next_weekday(today, weekday):
    """오늘 이후(오늘 포함) 가장 가까운 해당 요일. weekday: 월=0 … 일=6"""
    return today + timedelta(days=(weekday - today.weekday()) % 7)


def _parse_date(value):
    try:
        return date.fromisoformat(value)
    except (TypeError, ValueError):
        return None


def _zone_keywords(name):
    """'올림픽수영장' → ['올림픽수영장', '수영장'], 'KSPO DOME 주변' → ['KSPODOME주변', 'KSPODOME', 'KSPO']"""
    full = name.replace(" ", "")
    short = full.replace("올림픽", "").replace("주변", "")
    return list(dict.fromkeys([full, short, name.split()[0]]))


# ───────────── 글자로 입력했을 때 알아듣기 (간단한 키워드) ─────────────

def understand(text, answers, zones, today):
    """입력한 글자에서 날짜·시간·장소·이동수단을 찾아 answers 에 넣어요. 돌려주는 값: 알아들은 게 있는지"""
    t = text.replace(" ", "")
    found = False

    if "오늘" in t:
        answers["date"], found = today.isoformat(), True
    elif "내일" in t:
        answers["date"], found = (today + timedelta(days=1)).isoformat(), True
    elif "토요일" in t or "주말" in t:
        answers["date"], found = _next_weekday(today, 5).isoformat(), True
    elif "일요일" in t:
        answers["date"], found = _next_weekday(today, 6).isoformat(), True
    else:
        m = re.search(r"(\d{1,2})\s*[/월.]\s*(\d{1,2})", text)
        if m:
            try:
                d = date(today.year, int(m.group(1)), int(m.group(2)))
                if d < today:
                    d = d.replace(year=today.year + 1)
                answers["date"], found = d.isoformat(), True
            except ValueError:
                pass

    m = re.search(r"(?<![\d/.])(\d{1,2})\s*시", text)
    if m:
        h = int(m.group(1))
        if ("오후" in t or "저녁" in t or "밤" in t or h < 6) and h < 12:   # '3시' 처럼 1~5시는 오후로
            h += 12
        if h in HOURS:
            answers["hour"], found = str(h), True
    elif "한산" in t or "아무때" in t:
        answers["hour"], found = "best", True

    for z in zones:
        if any(k and k in t for k in _zone_keywords(z.name)):
            answers["zone"], found = str(z.id), True
            break

    if "차" in t and ("자가용" in t or "운전" in t or "차로" in t or "차타" in t):
        answers["transport"], found = "car", True
    elif any(w in t for w in ("걸어", "도보", "지하철", "버스", "대중교통")):
        answers["transport"], found = "walk", True

    return found


# ───────────── 메인: 다음 말 만들기 ─────────────

def _reply(answers, zones, name="공원이", tone="다정", text="", today=None, interest_zones=None, hints_for=None,
           result_url="/result/", character_url="/characters/new/", weather=None, free_answer=None):
    """
    answers : 지금까지 모은 답 (dict, 문자열 값)
    zones   : Zone 목록 (QuerySet 또는 list)
    text    : 사용자가 글자로 입력한 말 (없으면 "")
    interest_zones : 관심사 → 구역 이름 (recommend.INTEREST_ZONES)
    hints_for      : 개인화 보조 문장 함수 (personal.hints_for)
    result_url, character_url : 결과 화면·캐릭터 만들기 주소 (views 에서 reverse 로 넘겨줘요)
    weather        : 오늘 날씨 (weather.get_today_weather(), 없으면 None) — 오늘을 물어봤을 때만 말해요
    free_answer    : 키워드로 못 알아들은 질문을 넘길 함수 (llm.ask). 없거나 None 을 돌려주면 "잘 못 알아들었어요"
    """
    today = today or date.today()
    answers = {k: str(v) for k, v in (answers or {}).items() if v not in (None, "")}
    zones = list(zones)
    messages = []
    mood = None                                    # 질문할 때 포즈·말풍선을 바꿀 일이 있으면 (포즈, 말풍선)

    # 1) 글자로 입력한 경우
    if text:
        t = text.replace(" ", "")
        if any(w in t for w in CHARACTER_WORDS):
            return {
                "messages": [_q(tone, "character")],
                "options": [{"label": "🎨 캐릭터 만들러 가기", "href": character_url},
                            {"label": "혼잡도 계속 물어보기", "set": {}}],
                "answers": answers, "done": False,
                "pose": "happy", "bubble": _q(tone, "character"),
            }
        if any(w in t for w in RESET_WORDS):
            answers = {}
        elif (free_answer and is_info_question(text)) or not understand(text, answers, zones, today):
            out = free_answer(text) if free_answer else None
            if out is not None:                      # LLM 이 답했거나(관련) 거절했거나(무관)
                options = [{"label": "💬 혼잡도 물어보기 계속", "set": {}}]
                if answers:
                    options.append({"label": "↩ 처음부터", "reset": True})
                pose = "aha" if out["related"] else "think"
                return {"messages": [out["answer"]], "options": options, "answers": answers, "done": False,
                        "pose": pose, "bubble": out["answer"], "related": out["related"]}
            messages.append(_q(tone, "unknown"))
            mood = ("think", _q(tone, "unknown"))

    # 2) 처음 시작
    if not answers and not text:
        messages.append(_q(tone, "hello", name=name, iyeyo=_iyeyo(name)))
        mood = ("happy", messages[-1])

    # 3) 아직 안 정해진 것 → 다음 질문
    visit_date = _parse_date(answers.get("date"))
    if visit_date is None:
        answers.pop("date", None)
        days = [(today, "오늘"), (today + timedelta(days=1), "내일"),
                (_next_weekday(today, 5), "이번 토요일"), (_next_weekday(today, 6), "이번 일요일")]
        options, seen = [], set()
        for d, label in days:
            if d not in seen:
                seen.add(d)
                options.append({"label": label, "set": {"date": d.isoformat()}})
        options.append({"label": "📅 날짜 고르기", "input": "date", "key": "date", "min": today.isoformat()})
        return _ask(messages, _q(tone, "date"), options, answers, mood)

    if "hour" not in answers:
        options = [{"label": label, "set": {"hour": str(h)}} for h, label in HOUR_OPTIONS]
        options.append({"label": "✨ 가장 한산한 시간으로", "set": {"hour": "best"}})
        return _ask(messages, _q(tone, "hour"), options, answers, mood)

    zone_value = answers.get("zone")
    zone = next((z for z in zones if str(z.id) == zone_value), None)
    if zone is None and zone_value != "auto":
        answers.pop("zone", None)
        options = [{"label": z.name, "set": {"zone": str(z.id)}} for z in zones]
        options.append({"label": "🤔 하고 싶은 걸로 골라 줘", "set": {"zone": "auto"}})
        return _ask(messages, _q(tone, "zone"), options, answers, mood)

    if zone_value == "auto":
        activity = answers.get("activity")
        if activity not in INTEREST_LABELS:
            options = [{"label": label, "set": {"activity": key}} for key, label in INTEREST_CHOICES]
            return _ask(messages, _q(tone, "activity"), options, answers, mood)
        zone_name = (interest_zones or {}).get(activity, "")
        zone = next((z for z in zones if z.name == zone_name), zones[0] if zones else None)

    if answers.get("transport") not in ("walk", "car"):
        options = [{"label": label, "set": {"transport": key}} for key, label in TRANSPORT_OPTIONS]
        return _ask(messages, _q(tone, "transport"), options, answers, mood)

    if zone is None:
        return _ask(messages, "아직 구역 데이터가 없어요. 관리자에게 load_zones 실행을 부탁해 주세요.", [], answers,
                    ("think", "구역 데이터가 없어요…"))

    # 4) 다 모였으면 → 혼잡도 알려주기
    return _answer(messages, answers, zone, visit_date, today, tone, hints_for, result_url, weather)


def _ask(messages, question, options, answers, mood=None):
    messages.append(question)
    if answers:
        options = options + [{"label": "↩ 처음부터", "reset": True}]
    pose, bubble = mood or ("base", question)
    return {"messages": messages, "options": options, "answers": answers, "done": False,
            "pose": pose, "bubble": bubble}


def _answer(messages, answers, zone, visit_date, today, tone, hints_for, result_url, weather=None):
    transport = answers["transport"]
    want_best = answers["hour"] == "best"
    hour = 14 if want_best else int(answers["hour"])

    r = get_congestion(zone, visit_date, hour, transport, tone)
    if want_best:
        hour = r["best_hour"]
        r = get_congestion(zone, visit_date, hour, transport, tone)

    activity = answers.get("activity", "")
    when = f"{_date_label(visit_date, today)} {hour}시"
    if activity:
        messages.append(f"'{INTEREST_LABELS[activity]}'에 딱 맞는 곳은 {zone.name}! {when} 혼잡도를 알려 드릴게요.")
    else:
        messages.append(f"{when} {zone.name} 혼잡도예요.")

    messages.append(r["message"])
    messages.append(f"🚶 인파 지수 {r['crowd_index']}({r['crowd_level']}) · 🚗 주차 지수 {r['parking_index']}({r['parking_level']})")
    if r["event"]:
        messages.append(f"🎵 이날은 '{r['event'].title}' {josa(r['event'].kind, '이가')} 있어요.")
    if r["holiday"]:
        messages.append("🎌 이날은 공휴일이에요.")
    if weather and visit_date == today:
        messages.append(f"지금 날씨 {weather['summary']} · {weather['tip']}")

    if hints_for:
        for h in hints_for(zone, visit_date, hour, transport, [activity] if activity else []):
            messages.append(f"💡 {h}")

    query = urlencode({"date": visit_date.isoformat(), "hour": hour, "zone": zone.id,
                       "transport": transport, "activity": activity})
    options = [
        {"label": "📊 자세히 보기", "href": f"{result_url}?{query}"},
        {"label": "🕒 다른 시간", "set": {"hour": None}},
        {"label": "📍 다른 장소", "set": {"zone": None, "activity": None}},
        {"label": "📅 다른 날", "set": {"date": None}},
        {"label": "↩ 처음부터", "reset": True},
    ]
    messages.append(_q(tone, "again"))
    pose = {"easy": "happy", "normal": "base", "busy": "aha"}[r["level_code"]]
    pre = []                                     # 결과 전에 먼저 띄울 '아하!' 말풍선
    if r["event"]:
        pre.append({"pose": "aha", "text": f"아하! 이날은 '{r['event'].title}' {josa(r['event'].kind, '이가')} 있어요!"})
    elif r["holiday"]:
        pre.append({"pose": "aha", "text": "아하! 이날은 공휴일이에요!"})
    return {"messages": messages, "options": options, "answers": answers, "done": True,
            "level_code": r["level_code"], "pose": pose, "bubble": r["message"], "pre_bubbles": pre}


# ───────────── 아하! 맞장구 + 말풍선 순서 ─────────────

ACK = {
    "다정": "아하! {x}, 알겠어요!",
    "씩씩": "아하! {x}, 오케이!",
    "츤데레": "아하… {x}? 알았어.",
}


def _ack_label(key, value, zones, today):
    """방금 고른 답을 사람 말로: date → '내일', hour → '오후 3시' …"""
    if key == "date":
        d = _parse_date(value)
        return _date_label(d, today) if d else None
    if key == "hour":
        if value == "best":
            return "가장 한산한 시간"
        h = int(value)
        return f"{'오전' if h < 12 else '오후'} {h if h <= 12 else h - 12}시"
    if key == "zone":
        if value == "auto":
            return None                      # 다음 질문(하고 싶은 것)으로 바로
        return next((z.name for z in zones if str(z.id) == value), None)
    if key == "activity":
        return INTEREST_LABELS.get(value)
    if key == "transport":
        return {"walk": "걸어서·대중교통", "car": "자가용"}.get(value)
    return None


def reply(answers, zones, name="공원이", tone="다정", text="", new_keys=(), today=None, **kw):
    """챗봇 한 턴. _reply() 결과에 캐릭터 말풍선 순서(bubbles)를 붙여요.

    new_keys : 방금 버튼으로 고른 답의 이름들 (예: ["date"]) — 글자로 입력해서 알아들은 건 자동으로 찾아요
    bubbles  : [{"pose": "aha", "text": "아하! 내일, 알겠어요!"}, {"pose": "base", "text": "몇 시쯤 가세요?"}]
               → static/js/buddy.js 가 차례로 보여주고 마지막 것을 남겨 둬요
    """
    today = today or date.today()
    zones = list(zones)
    before = {k: str(v) for k, v in (answers or {}).items() if v not in (None, "")}
    res = _reply(dict(before), zones, name=name, tone=tone, text=text, today=today, **kw)

    # 방금 정해진 답 = 버튼으로 고른 것 + 글자로 새로 알아들은 것
    after = res.get("answers", {})
    keys = [k for k in new_keys if k in after] + [k for k in after if after.get(k) != before.get(k) and k not in new_keys]
    if text:
        keys = [k for k in after if after.get(k) != before.get(k)]

    bubbles = []
    labels = [lbl for k in keys if (lbl := _ack_label(k, after[k], zones, today))]
    if labels and res.get("pose") != "think":
        bubbles.append({"pose": "aha", "text": ACK.get(tone, ACK["다정"]).format(x=" · ".join(labels))})
    bubbles += res.pop("pre_bubbles", [])
    bubbles.append({"pose": res.get("pose", "base"), "text": res.get("bubble", "")})
    res["bubbles"] = bubbles
    return res
