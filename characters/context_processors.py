"""모든 화면(base.html)에서 쓰는 '내 캐릭터' 정보.

사진으로 캐릭터를 만들기 전에는 기본 캐릭터(공원이)가 돌아다니고,
만들면 대표 캐릭터로 바뀌어요. 챗봇도 이 캐릭터의 이름·말투로 말해요.
템플릿에서: {{ buddy.name }}, {{ buddy.tone }}, {{ buddy.image }}, {{ buddy.is_default }}
"""
from django.templatetags.static import static

DEFAULT_NAME = "공원이"


def buddy(request):
    character = None
    if request.user.is_authenticated:
        character = request.user.characters.order_by("-is_main", "-created_at").first()
    return {
        "buddy": {
            "name": character.nickname if character else DEFAULT_NAME,
            "tone": character.tone if character else "다정",
            "image": character.image.url if character else static("img/default_character.svg"),
            "is_default": character is None,
        }
    }
