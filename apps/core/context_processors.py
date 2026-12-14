from django.conf import settings

from .models import SiteSettings
from .navigation import build_navigation

THEME_COOKIE = "ops_theme"
THEMES = ("light", "dark", "auto")


def get_theme(request) -> str:
    user = getattr(request, "user", None)
    if user is not None and user.is_authenticated and user.preferred_theme in THEMES:
        return user.preferred_theme
    theme = request.COOKIES.get(THEME_COOKIE, "auto")
    return theme if theme in THEMES else "auto"


def site(request):
    return {
        "site_settings": SiteSettings.load(),
        "theme": get_theme(request),
        "nav_sections": build_navigation(request),
        "paginate_choices": settings.PAGINATE_CHOICES,
    }
