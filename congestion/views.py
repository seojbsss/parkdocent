from datetime import date

from django.contrib import messages
from django.http import JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET

from accounts.models import get_profile

from . import chat, llm
from .forms import CongestionForm
from .models import Zone
from .personal import hints_for
from .recommend import INTEREST_ZONES, recommend
from .services import HOURS, get_congestion
from .weather import get_today_weather


def _my_character(request):
    """로그인했으면 대표 캐릭터(없으면 가장 최근 캐릭터). 없으면 None → 기본 캐릭터."""
    if request.user.is_authenticated:
        return request.user.characters.order_by("-is_main", "-created_at").first()
    return None


def _my_profile(request):
    return get_profile(request.user) if request.user.is_authenticated else None


def _default_zone(profile):
    """관심 장소 → 첫 관심 운동의 구역 → 첫 구역 순으로 기본 구역 결정."""
    if profile and profile.favorite_zone:
        return profile.favorite_zone
    if profile and profile.interests:
        z = Zone.objects.filter(name=INTEREST_ZONES.get(profile.interests[0], "")).first()
        if z:
            return z
    return Zone.objects.first()


def index(request):
    """메인: ① 오늘 날씨 ② 관심사 기반 오늘 추천 1개 ③ 4개 구역 '지금' 혼잡도. 자세한 질문은 챗봇(chat_api)이 맡아요."""
    profile = _my_profile(request)
    zones = list(Zone.objects.all())
    if not zones:
        messages.warning(request, "구역 데이터가 없어요. python manage.py load_zones 를 먼저 실행하세요.")
        return render(request, "congestion/index.html", {"now_list": [], "rec": None})

    transport = profile.transport if profile else "walk"
    character = _my_character(request)
    tone = character.tone if character else "다정"

    # 지금 시각 (운영 시간 6~23시 밖이면 가장 가까운 시간으로)
    now = timezone.localtime()
    today = now.date()
    hour = min(max(now.hour, HOURS[0]), HOURS[-1])

    now_list = []
    for z in zones:
        r = get_congestion(z, today, hour, transport, tone)
        now_list.append({"zone": z, "hour": hour, **r})

    recs = recommend(profile, today, top=1, tone=tone) if profile and profile.interests else []

    return render(request, "congestion/index.html", {
        "rec": recs[0] if recs else None,
        "now_list": now_list,
        "now_hour": hour,
        "weather": get_today_weather(),          # 실패하면 None → 날씨 칸 숨김
        "transport": transport,
        "profile": profile,
    })


@require_GET
def chat_api(request):
    """챗봇 한 턴. 브라우저가 지금까지 모은 답(date, hour, zone, activity, transport)과 입력한 글자(text)를 보내요."""
    character = _my_character(request)
    answers = {k: request.GET.get(k, "") for k in ("date", "hour", "zone", "activity", "transport")}
    name = character.nickname if character else "공원이"
    tone = character.tone if character else "다정"

    # 하루 질문 수 제한용: 로그인했으면 사용자, 아니면 세션
    if not request.session.session_key:
        request.session.save()
    client_key = f"u{request.user.id}" if request.user.is_authenticated else f"s{request.session.session_key}"

    data = chat.reply(
        answers,
        Zone.objects.all(),
        name=name,
        tone=tone,
        text=request.GET.get("text", "").strip()[:100],
        new_keys=[k for k in request.GET.get("new", "").split(",") if k],   # 방금 버튼으로 고른 답
        today=timezone.localdate(),
        interest_zones=INTEREST_ZONES,
        hints_for=hints_for,
        result_url=reverse("congestion:result"),
        character_url=reverse("characters:create"),
        weather=get_today_weather(),
        free_answer=lambda text: llm.ask(text, tone=tone, name=name, client_key=client_key),   # 자유 질문 (.env 에 키 있을 때만)
    )
    return JsonResponse(data, json_dumps_params={"ensure_ascii": False})


def result(request):
    # GET 으로 받아요 → 결과 주소를 복사해서 공유할 수 있음. 캘린더 링크(?date=..&zone=..)로도 들어옴
    form = CongestionForm(request.GET)
    if not form.is_valid():
        messages.error(request, "날짜와 장소를 다시 골라 주세요.")
        return redirect("congestion:index")

    d = form.cleaned_data
    profile = _my_profile(request)
    transport = d["transport"] or (profile.transport if profile else "walk")

    character = _my_character(request)
    tone = character.tone if character else "다정"

    result = get_congestion(d["zone"], d["date"], d["hour"], transport, tone)

    interests = list(profile.interests) if profile and profile.interests else []
    if d["activity"]:
        interests = [d["activity"]] + interests
    hints = hints_for(d["zone"], d["date"], d["hour"], transport, interests)

    return render(request, "congestion/result.html", {
        "result": result,
        "zone": d["zone"],
        "visit_date": d["date"],
        "visit_hour": d["hour"],
        "transport": transport,
        "hints": hints,
        "character": character,
    })
