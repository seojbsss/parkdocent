from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render

from .forms import ProfileForm, SignupForm
from .models import Profile, get_profile


def signup(request):
    """회원가입 → 프로필(크레딧 3개 + 연령대·관심사) 생성 → 바로 로그인."""
    if request.user.is_authenticated:
        return redirect("congestion:index")

    if request.method == "POST":
        form = SignupForm(request.POST)
        if form.is_valid():
            user = form.save()
            Profile.objects.create(
                user=user,
                age_group=form.cleaned_data["age_group"],
                transport=form.cleaned_data["transport"],
                interests=form.cleaned_data["interests"],
                favorite_zone=form.cleaned_data["favorite_zone"],
                prefers_quiet=form.cleaned_data["prefers_quiet"],
            )
            login(request, user)
            messages.success(request, "가입을 환영해요! 캐릭터 만들기 크레딧 3개가 지급됐어요.")
            return redirect("congestion:index")
    else:
        form = SignupForm()
    return render(request, "accounts/signup.html", {"form": form})


@login_required
def profile_edit(request):
    """내 정보(연령대·관심사·한산 선호) 수정."""
    profile = get_profile(request.user)
    if request.method == "POST":
        form = ProfileForm(request.POST, instance=profile)
        if form.is_valid():
            form.save()
            messages.success(request, "내 정보를 저장했어요. 추천이 새로 맞춰져요!")
            return redirect("congestion:index")
    else:
        form = ProfileForm(instance=profile)
    return render(request, "accounts/profile.html", {"form": form, "profile": profile})
