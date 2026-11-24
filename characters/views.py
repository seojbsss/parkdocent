from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.files.base import ContentFile
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from accounts.models import get_profile

from .forms import CharacterForm
from .models import Character
from .maker import make_character


@login_required
def create(request):
    """사진 업로드 → 캐릭터 포즈 그림(현수 님 생성기 4장, 실패 시 도트화 1장) → 저장 → 크레딧 1 차감. 원본 사진은 저장하지 않아요."""
    profile = get_profile(request.user)

    if request.method == "POST":
        if profile.credits <= 0:
            messages.error(request, "크레딧이 부족해요!")
            return redirect("characters:list")

        form = CharacterForm(request.POST, request.FILES)      # 사진은 request.FILES 로 들어와요
        if form.is_valid():
            try:
                poses, _source = make_character(form.cleaned_data["photo"])
            except Exception:
                form.add_error("photo", "이 사진으로는 캐릭터를 만들 수 없어요. 다른 사진을 올려 주세요.")
            else:
                with transaction.atomic():
                    # 동시에 두 번 눌러도 크레딧이 음수가 되지 않게 잠그고 다시 확인
                    profile = type(profile).objects.select_for_update().get(pk=profile.pk)
                    if profile.credits <= 0:
                        messages.error(request, "크레딧이 부족해요!")
                        return redirect("characters:list")
                    is_first = not request.user.characters.exists()
                    character = Character(
                        user=request.user,
                        nickname=form.cleaned_data["nickname"],
                        tone=form.cleaned_data["tone"],
                        is_main=is_first,                       # 첫 캐릭터는 자동으로 대표
                    )
                    for pose, png in poses.items():           # 기본 + (있으면) 아하·신남·생각 중
                        character.pose_field(pose).save(f"{pose}_{request.user.id}.png", ContentFile(png), save=False)
                    character.save()
                    profile.credits -= 1
                    profile.save()
                messages.success(request, f"'{character.nickname}' 캐릭터가 만들어졌어요! (남은 크레딧 {profile.credits}개)")
                return redirect("characters:list")
    else:
        form = CharacterForm()

    return render(request, "characters/create.html", {"form": form, "credits": profile.credits})


@login_required
def character_list(request):
    characters = request.user.characters.all()
    return render(request, "characters/list.html", {
        "characters": characters,
        "credits": get_profile(request.user).credits,
    })


@login_required
@require_POST
def set_main(request, pk):
    character = get_object_or_404(Character, pk=pk, user=request.user)
    with transaction.atomic():
        request.user.characters.update(is_main=False)
        character.is_main = True
        character.save(update_fields=["is_main"])
    messages.success(request, f"'{character.nickname}'을(를) 대표 캐릭터로 정했어요.")
    return redirect("characters:list")


@login_required
@require_POST
def delete(request, pk):
    character = get_object_or_404(Character, pk=pk, user=request.user)
    was_main = character.is_main
    character.delete_images()                   # 포즈 그림 파일도 같이 삭제
    character.delete()
    if was_main:                                # 대표를 지웠으면 가장 최근 캐릭터를 대표로
        next_one = request.user.characters.order_by("-created_at").first()
        if next_one:
            next_one.is_main = True
            next_one.save(update_fields=["is_main"])
    messages.success(request, "캐릭터를 삭제했어요.")
    return redirect("characters:list")
