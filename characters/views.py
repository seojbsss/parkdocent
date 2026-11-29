import os
import re
import uuid

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from accounts.models import get_profile

from .forms import CharacterForm
from .models import Character, CharacterJob
from .worker_api import generator_online


@login_required
def create(request):
    """사진 업로드 → CharacterJob(주문서) 만들기 → '만드는 중' 화면으로.
    그림은 현수 님 PC 워커가 만들어 올려주고, 그때 크레딧이 1 차감돼요 (실패하면 안 깎여요).
    원본 사진은 임시 보관했다가 끝나는 즉시 지워요."""
    profile = get_profile(request.user)

    # 이미 만드는 중인 캐릭터가 있으면 그 화면으로 (한 번에 하나씩)
    active = request.user.character_jobs.filter(status__in=["pending", "running"]).first()
    if active:
        return redirect("characters:job", job_id=active.pk)

    if request.method == "POST":
        if profile.credits <= 0:
            messages.error(request, "크레딧이 부족해요!")
            return redirect("characters:list")

        form = CharacterForm(request.POST, request.FILES)      # 사진은 request.FILES 로 들어와요
        if form.is_valid():
            photo = form.cleaned_data["photo"]
            # 원래 파일명(이름·날짜가 들어있을 수 있음) 대신 추측할 수 없는 랜덤 이름으로 저장
            ext = os.path.splitext(photo.name)[1].lower()
            photo.name = uuid.uuid4().hex + (ext if re.fullmatch(r"\.[a-z0-9]{1,5}", ext) else ".jpg")
            job = CharacterJob.objects.create(
                user=request.user,
                nickname=form.cleaned_data["nickname"],
                tone=form.cleaned_data["tone"],
                photo=photo,
            )
            return redirect("characters:job", job_id=job.pk)
    else:
        form = CharacterForm()

    return render(request, "characters/create.html", {
        "form": form,
        "credits": profile.credits,
        "generator_online": generator_online(),
    })


@login_required
def job_detail(request, job_id):
    """'캐릭터 만드는 중...' 화면. JS 가 2초마다 job_status 를 물어봐요."""
    job = get_object_or_404(CharacterJob, pk=job_id, user=request.user)
    return render(request, "characters/job.html", {"job": job})


@login_required
def job_status(request, job_id):
    """만드는 중 화면이 2초마다 부르는 주소 → {"status": ..., ...}"""
    job = get_object_or_404(CharacterJob, pk=job_id, user=request.user)
    data = {"status": job.status, "status_label": job.get_status_display()}
    if job.status == "pending":
        data["ahead"] = CharacterJob.objects.filter(status__in=["pending", "running"],
                                                    created_at__lt=job.created_at).count()
        data["generator_online"] = generator_online()
    elif job.status == "done" and job.character:
        data["poses"] = job.character.pose_urls()
        data["next_url"] = reverse("characters:list")
    elif job.status == "failed":
        data["message"] = "이 사진으로는 캐릭터를 만들지 못했어요. 다른 사진으로 다시 시도해 주세요. (크레딧은 그대로예요)"
        data["retry_url"] = reverse("characters:create")
    return JsonResponse(data)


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
