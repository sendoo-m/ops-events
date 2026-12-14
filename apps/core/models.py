from django.core.cache import cache
from django.core.validators import FileExtensionValidator, RegexValidator
from django.db import models
from django.utils.translation import get_language
from django.utils.translation import gettext_lazy as _

IMAGE_VALIDATOR = FileExtensionValidator(["png", "jpg", "jpeg", "webp", "svg"])


class TimeStampedModel(models.Model):
    created_at = models.DateTimeField(_("created at"), auto_now_add=True)
    updated_at = models.DateTimeField(_("updated at"), auto_now=True)

    class Meta:
        abstract = True


class BilingualNameModel(models.Model):
    """Arabic + English name with a ``name`` property that follows the active language."""

    name_ar = models.CharField(_("name (Arabic)"), max_length=150)
    name_en = models.CharField(_("name (English)"), max_length=150)

    class Meta:
        abstract = True

    def __str__(self) -> str:
        return self.name

    @property
    def name(self) -> str:
        if (get_language() or "ar").startswith("en"):
            return self.name_en or self.name_ar
        return self.name_ar or self.name_en


def localized(obj, field: str) -> str:
    """Return ``obj.<field>_ar`` or ``obj.<field>_en`` for the active language, with fallback."""
    ar, en = getattr(obj, f"{field}_ar", ""), getattr(obj, f"{field}_en", "")
    if (get_language() or "ar").startswith("en"):
        return en or ar
    return ar or en


class SiteSettings(models.Model):
    """Single-row table holding global configuration editable from the UI."""

    CACHE_KEY = "ops:site-settings"

    site_name_ar = models.CharField(_("system name (Arabic)"), max_length=100, default="عمليات الفعاليات")
    site_name_en = models.CharField(_("system name (English)"), max_length=100, default="Ops Events")
    organization_ar = models.CharField(_("organization (Arabic)"), max_length=100, blank=True)
    organization_en = models.CharField(_("organization (English)"), max_length=100, blank=True)
    logo_light = models.FileField(
        _("logo (light mode)"), upload_to="branding/", blank=True, validators=[IMAGE_VALIDATOR]
    )
    logo_dark = models.FileField(
        _("logo (dark mode)"),
        upload_to="branding/",
        blank=True,
        validators=[IMAGE_VALIDATOR],
        help_text=_("Optional. Falls back to the light logo."),
    )
    favicon = models.FileField(_("favicon"), upload_to="branding/", blank=True, validators=[IMAGE_VALIDATOR])
    primary_color = models.CharField(
        _("primary color"),
        max_length=7,
        default="#6d4aff",
        validators=[RegexValidator(r"^#[0-9a-fA-F]{6}$", _("Use a hex color such as #6d4aff."))],
    )
    support_email = models.EmailField(_("support email"), blank=True)
    report_footer_ar = models.CharField(_("report footer (Arabic)"), max_length=200, blank=True)
    report_footer_en = models.CharField(_("report footer (English)"), max_length=200, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = _("system settings")
        verbose_name_plural = _("system settings")

    def __str__(self) -> str:
        return str(_("System settings"))

    def save(self, *args, **kwargs):
        self.pk = 1
        super().save(*args, **kwargs)
        cache.delete(self.CACHE_KEY)

    def delete(self, *args, **kwargs):  # the singleton is never deleted
        return 0, {}

    @classmethod
    def load(cls) -> "SiteSettings":
        obj = cache.get(cls.CACHE_KEY)
        if obj is None:
            obj, _created = cls.objects.get_or_create(pk=1)
            cache.set(cls.CACHE_KEY, obj, 300)
        return obj

    @property
    def site_name(self) -> str:
        return localized(self, "site_name")

    @property
    def organization(self) -> str:
        return localized(self, "organization")

    @property
    def report_footer(self) -> str:
        return localized(self, "report_footer")
