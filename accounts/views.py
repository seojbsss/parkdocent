from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth import logout
from django.contrib.auth.decorators import login_required
from django.db.models import FileField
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


def _delete_files(obj):
    """모델에 붙은 이미지·파일을 디스크에서 지워요."""
    for f in obj._meta.get_fields():
        if isinstance(f, FileField):
            file = getattr(obj, f.name)
            if file:
                file.delete(save=False)


@login_required
def delete_account(request):
    """비밀번호 확인 → 캐릭터 이미지 파일 삭제 → 계정 삭제(Profile·캐릭터는 CASCADE로 같이 삭제)"""
    error = ""
    if request.method == "POST":
        if request.user.check_password(request.POST.get("password", "")):
            user = request.user
            for obj in list(user.characters.all()) + list(user.character_jobs.all()):
                _delete_files(obj)
            logout(request)
            user.delete()
            messages.success(request, "탈퇴가 완료됐어요. 그동안 고마웠어요!")
            return redirect("/")
        error = "비밀번호가 맞지 않아요."
    return render(request, "accounts/delete.html", {"error": error})
