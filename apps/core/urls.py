from django.urls import path

from . import views

app_name = "core"

urlpatterns = [
    path("settings/", views.site_settings, name="settings"),
    path("prefs/language/", views.set_language, name="set_language"),
    path("prefs/theme/", views.set_theme, name="set_theme"),
]
