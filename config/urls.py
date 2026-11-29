import posixpath

from django.conf import settings
from django.contrib import admin
from django.http import Http404
from django.urls import include, path, re_path
from django.views.static import serve

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("characters/", include("characters.urls")),
    path("", include("congestion.urls")),
]


def public_media(request, path):
    """업로드 파일 중 '완성된 캐릭터 그림'(media/characters/)만 공개해요.
    원본 사진(media/character_jobs/)은 공개 주소로 열리지 않고, 워커만 토큰으로 받아요.
    ('../' 같은 경로로 다른 폴더를 여는 것도 막아요)"""
    path = posixpath.normpath(path).lstrip("/")
    if not path.startswith("characters/"):
        raise Http404
    return serve(request, path, document_root=settings.MEDIA_ROOT)


# runserver 로 운영하는 동안은 DEBUG 와 상관없이 캐릭터 그림을 보여줘요.
# (정식 웹서버로 배포하면 웹서버가 /media/characters/ 만 서빙하도록 설정)
urlpatterns += [
    re_path(r"^%s(?P<path>.+)$" % settings.MEDIA_URL.lstrip("/"), public_media),
]
