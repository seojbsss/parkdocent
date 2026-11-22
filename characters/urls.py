from django.urls import path

from . import views

app_name = "characters"

urlpatterns = [
    path("", views.character_list, name="list"),
    path("new/", views.create, name="create"),
    path("<int:pk>/main/", views.set_main, name="set_main"),
    path("<int:pk>/delete/", views.delete, name="delete"),
]
