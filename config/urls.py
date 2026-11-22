from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("accounts/", include("accounts.urls")),
    path("", include("congestion.urls")),
    # characters 앱 URL은 11/23(월)에 추가 예정:
    # path("characters/", include("characters.urls")),
]

# 개발 중(DEBUG=True)에만 업로드 사진을 보여줘요
if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
