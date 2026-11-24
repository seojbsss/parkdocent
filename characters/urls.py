from django.urls import path

from . import views, worker_api

app_name = "characters"

urlpatterns = [
    path("", views.character_list, name="list"),
    path("new/", views.create, name="create"),
    path("job/<uuid:job_id>/", views.job_detail, name="job"),               # 만드는 중 화면
    path("job/<uuid:job_id>/status/", views.job_status, name="job_status"),  # 2초마다 상태 확인
    path("<int:pk>/main/", views.set_main, name="set_main"),
    path("<int:pk>/delete/", views.delete, name="delete"),
    # ── 캐릭터 생성기(현수 님 PC 워커) 전용 — X-Worker-Token 필요 ──
    path("worker/next/", worker_api.next_job, name="worker_next"),
    path("worker/<uuid:job_id>/photo/", worker_api.job_photo, name="worker_photo"),
    path("worker/<uuid:job_id>/result/", worker_api.job_result, name="worker_result"),
    path("worker/<uuid:job_id>/fail/", worker_api.job_fail, name="worker_fail"),
]
