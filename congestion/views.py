from datetime import date

from django.contrib import messages
from django.shortcuts import redirect, render

from accounts.models import get_profile

from .forms import CongestionForm
from .models import EventDay, Zone
from .recommend import recommend
from .services import get_congestion, get_week_calendar


def _my_character(request):
    """로그인했으면 대표 캐릭터(없으면 가장 최근 캐릭터). 없으면 None → 기본 캐릭터."""
    if request.user.is_authenticated:
        return request.user.characters.order_by("-is_main", "-created_at").first()
    return None


def index(request):
    zone = Zone.objects.first()
    if zone is None:
        messages.warning(request, "구역 데이터가 없어요. python manage.py load_zones 를 먼저 실행하세요.")
        return render(request, "congestion/index.html", {"form": None, "week": [], "zone": None})

    form = CongestionForm(initial={"date": date.today(), "hour": 14, "zone": zone})
    week = get_week_calendar(zone)

    # 로그인 + 관심사를 입력한 회원에게만 맞춤 추천
    recs, profile = [], None
    if request.user.is_authenticated:
        profile = get_profile(request.user)
        if profile.interests:
            character = _my_character(request)
            recs = recommend(profile, tone=character.tone if character else "다정")

    return render(request, "congestion/index.html", {
        "form": form, "week": week, "zone": zone, "recs": recs, "profile": profile,
    })


def result(request):
    # GET 으로 받아요 → 결과 주소를 복사해서 공유할 수 있음. 캘린더 링크(?date=..&zone=..)로도 들어옴
    form = CongestionForm(request.GET)
    if not form.is_valid():
        messages.error(request, "날짜와 장소를 다시 골라 주세요.")
        return redirect("congestion:index")

    d = form.cleaned_data
    event = EventDay.objects.filter(date=d["date"]).first()
    has_event = d["has_event"] or event is not None

    character = _my_character(request)
    tone = character.tone if character else "다정"

    result = get_congestion(d["zone"], d["date"].weekday(), d["hour"], has_event, tone)

    return render(request, "congestion/result.html", {
        "result": result,
        "zone": d["zone"],
        "visit_date": d["date"],
        "visit_hour": d["hour"],
        "event": event,
        "has_event": has_event,
        "character": character,
    })
