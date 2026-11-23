from datetime import date

from django.contrib import messages
from django.shortcuts import redirect, render

from accounts.models import get_profile

from .forms import CongestionForm
from .models import Zone
from .personal import hints_for
from .recommend import INTEREST_ZONES, recommend
from .services import get_congestion, get_week_calendar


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
    profile = _my_profile(request)

    # ?zone=3 으로 구역을 바꿔 볼 수 있어요 (캘린더 위 구역 탭용)
    zone_id = request.GET.get("zone", "")
    zone = Zone.objects.filter(pk=int(zone_id)).first() if zone_id.isdigit() else None
    zone = zone or _default_zone(profile)
    if zone is None:
        messages.warning(request, "구역 데이터가 없어요. python manage.py load_zones 를 먼저 실행하세요.")
        return render(request, "congestion/index.html", {"form": None, "week": [], "zone": None, "zones": []})

    transport = profile.transport if profile else "walk"
    character = _my_character(request)
    tone = character.tone if character else "다정"

    form = CongestionForm(initial={"date": date.today(), "hour": 14, "zone": zone, "transport": transport})
    week = get_week_calendar(zone, transport=transport, tone=tone)

    recs = recommend(profile, tone=tone) if profile and profile.interests else []

    return render(request, "congestion/index.html", {
        "form": form, "week": week, "zone": zone, "zones": Zone.objects.all(),
        "recs": recs, "profile": profile, "transport": transport,
    })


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
