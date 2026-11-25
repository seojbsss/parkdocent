"""캐릭터 생성기(현수 님 PC 워커)와 주고받는 주소들.

워커는 우리 서버에 '먼저' 물어보는 방식이라, 현수 님 PC를 인터넷에 열 필요가 없어요.
  1. GET  /characters/worker/next/              할 일 있어? → {"id": "..."} 또는 204(없음)
  2. GET  /characters/worker/<id>/photo/        사진 받기
  3. POST /characters/worker/<id>/result/       포즈 4장(base·aha·happy·think) 올리기 → Character 생성
  4. POST /characters/worker/<id>/fail/         실패 알리기 (크레딧은 안 깎음)
모든 요청에 헤더 X-Worker-Token 이 settings.CHARACTER_WORKER_TOKEN 과 같아야 해요.

워커가 마지막으로 연락한 시각을 기억해서, 꺼져 있으면 화면에 안내해요 (generator_online()).
※ 기억은 Django 캐시에 해요. runserver 는 그대로 OK, 배포 때 프로세스가 여러 개면 CACHES 를 DB/Redis 로.
"""
import time
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.http import FileResponse, HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from accounts.models import get_profile

from .models import POSES, Character, CharacterJob

HEARTBEAT_KEY = "character_worker_last_seen"
ONLINE_SECONDS = 60                     # 1분 안에 연락이 있었으면 '켜져 있음'
STUCK_AFTER = timedelta(minutes=10)     # 워커가 만들다 죽으면 10분 뒤 다시 대기열로


def generator_online():
    last = cache.get(HEARTBEAT_KEY)
    return bool(last) and time.time() - last < ONLINE_SECONDS


def _touch():
    cache.set(HEARTBEAT_KEY, time.time(), timeout=None)


def _is_worker(request):
    token = getattr(settings, "CHARACTER_WORKER_TOKEN", "")
    return bool(token) and request.headers.get("X-Worker-Token") == token


@require_GET
def next_job(request):
    if not _is_worker(request):
        return HttpResponse(status=403)
    _touch()
    # 너무 오래 '만드는 중'인 작업은 워커가 죽은 것 → 다시 대기로
    CharacterJob.objects.filter(status="running", updated_at__lt=timezone.now() - STUCK_AFTER).update(status="pending")
    for job in CharacterJob.objects.filter(status="pending").order_by("created_at")[:5]:
        # pending 일 때만 running 으로 바꿔서, 같은 일을 두 번 가져가지 않게
        if CharacterJob.objects.filter(pk=job.pk, status="pending").update(status="running", updated_at=timezone.now()):
            return JsonResponse({"id": str(job.pk)})
    return HttpResponse(status=204)


@require_GET
def job_photo(request, job_id):
    if not _is_worker(request):
        return HttpResponse(status=403)
    job = get_object_or_404(CharacterJob, pk=job_id)
    if not job.photo:
        return HttpResponse(status=404)
    return FileResponse(job.photo.open("rb"))       # 원본은 워커만 받을 수 있어요 (공개 주소 없음)


@csrf_exempt
@require_POST
def job_result(request, job_id):
    if not _is_worker(request):
        return HttpResponse(status=403)
    _touch()
    missing = [pose for pose in POSES if pose not in request.FILES]
    if missing:
        return JsonResponse({"error": f"빠진 포즈: {missing}"}, status=400)

    with transaction.atomic():
        job = get_object_or_404(CharacterJob.objects.select_for_update(), pk=job_id)
        if job.status != "running":
            return JsonResponse({"error": f"이미 처리된 작업 ({job.status})"}, status=409)
        user = job.user
        profile = type(get_profile(user)).objects.select_for_update().get(user=user)

        character = Character(
            user=user, nickname=job.nickname, tone=job.tone,
            is_main=not user.characters.exists(),          # 첫 캐릭터는 자동으로 대표
        )
        for pose in POSES:                                  # base · aha · happy · think
            character.pose_field(pose).save(f"{pose}_{user.id}.png", request.FILES[pose], save=False)
        character.save()

        profile.credits = max(0, profile.credits - 1)      # 성공했을 때만 크레딧 차감
        profile.save(update_fields=["credits"])

        job.delete_photo()                                  # 원본 사진 즉시 삭제
        job.status, job.character = "done", character
        job.save()
    return JsonResponse({"ok": True, "character_id": character.pk})


@csrf_exempt
@require_POST
def job_fail(request, job_id):
    if not _is_worker(request):
        return HttpResponse(status=403)
    job = get_object_or_404(CharacterJob, pk=job_id)
    job.delete_photo()
    job.status = "failed"
    job.error = request.POST.get("error", "")[:2000]
    job.save()
    return JsonResponse({"ok": True})
