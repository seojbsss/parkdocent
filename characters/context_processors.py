"""모든 화면(base.html)에서 쓰는 '내 캐릭터' 정보.

사진으로 캐릭터를 만들기 전에는 기본 캐릭터(공원이)가 나오고, 만들면 대표 캐릭터로 바뀌어요.
챗봇도 이 캐릭터의 이름·말투로 말하고, 상황에 맞는 포즈(base·aha·happy·think)를 보여줘요.

템플릿에서: {{ buddy.name }}, {{ buddy.tone }}, {{ buddy.image }}(기본 포즈), {{ buddy.poses.aha }}, {{ buddy.is_default }}
JS 에서:   {{ buddy.poses|json_script:"buddy-poses" }} → static/js/buddy.js

기본 캐릭터 그림: static/img/default/base.png, aha.png, happy.png, think.png
  → 파일이 없는 포즈는 base.png, base.png 도 없으면 default_character.svg 로 대신해요.
"""
from django.contrib.staticfiles import finders
from django.templatetags.static import static

from .models import POSES

DEFAULT_NAME = "공원이"
DEFAULT_DIR = "img/default"
FALLBACK = "img/default_character.svg"


def _default_poses():
    base = f"{DEFAULT_DIR}/base.png" if finders.find(f"{DEFAULT_DIR}/base.png") else FALLBACK
    poses = {}
    for pose in POSES:
        path = f"{DEFAULT_DIR}/{pose}.png"
        poses[pose] = static(path if finders.find(path) else base)
    return poses


def buddy(request):
    character = None
    if request.user.is_authenticated:
        character = request.user.characters.order_by("-is_main", "-created_at").first()
    poses = character.pose_urls() if character else _default_poses()
    return {
        "buddy": {
            "name": character.nickname if character else DEFAULT_NAME,
            "tone": character.tone if character else "다정",
            "image": poses["base"],
            "poses": poses,
            "is_default": character is None,
        }
    }
