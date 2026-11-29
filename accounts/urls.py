from django.contrib.auth import views as auth_views
from django.urls import path

from . import views

app_name = "accounts"

urlpatterns = [
    path("signup/", views.signup, name="signup"),
    path("me/", views.profile_edit, name="profile"),
    path("login/", auth_views.LoginView.as_view(template_name="registration/login.html"), name="login"),
    # Django 5부터 로그아웃은 POST 로만 돼요 (템플릿에서 form 으로 보냄)
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
        path("delete/", views.delete_account, name="delete"),
]
