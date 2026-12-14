from django.conf import settings
from django.utils import translation


class UserLanguageMiddleware:
    """Activate the logged-in user's preferred language (overrides the cookie)."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated:
            lang = user.preferred_language
            if lang in dict(settings.LANGUAGES):
                translation.activate(lang)
                request.LANGUAGE_CODE = lang
        return self.get_response(request)
