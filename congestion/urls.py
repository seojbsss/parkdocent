from django.urls import path

from . import views

app_name = "congestion"

urlpatterns = [
    path("", views.index, name="index"),
    path("result/", views.result, name="result"),
    # (선택) 11/26~27 디벨롭 기간에 추가:
    # path("report/<int:zone_id>/", views.report, name="report"),
    # path("chat/", views.chat, name="chat"),
]
