from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.http import HttpResponse, HttpResponseRedirect, JsonResponse
from django.shortcuts import render
from django.utils import translation
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST

from .context_processors import THEME_COOKIE, THEMES
from .forms import SiteSettingsForm
from .models import SiteSettings

ONE_YEAR = 60 * 60 * 24 * 365


def _safe_next(request):
    nxt = request.POST.get("next") or request.META.get("HTTP_REFERER") or "/"
    if not url_has_allowed_host_and_scheme(nxt, {request.get_host()}, request.is_secure()):
        return "/"
    return nxt


@require_POST
def set_language(request):
    """Switch language, remember it in a cookie and on the user profile."""
    lang = request.POST.get("language")
    if lang not in dict(settings.LANGUAGES):
        lang = settings.LANGUAGE_CODE
    response = HttpResponseRedirect(_safe_next(request))
    response.set_cookie(settings.LANGUAGE_COOKIE_NAME, lang, max_age=ONE_YEAR, samesite="Lax")
    translation.activate(lang)
    if request.user.is_authenticated and request.user.preferred_language != lang:
        request.user.preferred_language = lang
        request.user.save(update_fields=["preferred_language"])
    return response


@require_POST
def set_theme(request):
    """Persist the light/dark/auto choice. Called by the theme switcher via fetch()."""
    theme = request.POST.get("theme")
    if theme not in THEMES:
        return JsonResponse({"ok": False}, status=400)
    response = JsonResponse({"ok": True, "theme": theme})
    response.set_cookie(THEME_COOKIE, theme, max_age=ONE_YEAR, samesite="Lax")
    if request.user.is_authenticated and request.user.preferred_theme != theme:
        request.user.preferred_theme = theme
        request.user.save(update_fields=["preferred_theme"])
    return response


@login_required
@permission_required("core.change_sitesettings", raise_exception=True)
def site_settings(request):
    instance = SiteSettings.load()
    form = SiteSettingsForm(request.POST or None, request.FILES or None, instance=instance)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, _("System settings updated."))
        return HttpResponseRedirect(request.path)
    return render(request, "core/settings.html", {"form": form, "page_title": _("System settings")})


def healthz(request):
    return HttpResponse("ok", content_type="text/plain")


def error_403(request, exception=None):
    return render(request, "errors/403.html", status=403)


def error_404(request, exception=None):
    return render(request, "errors/404.html", status=404)


def error_500(request):
    return render(request, "errors/500.html", status=500)
