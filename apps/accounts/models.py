from django.contrib.auth.models import AbstractUser, Group
from django.core.validators import RegexValidator
from django.db import models
from django.utils.translation import get_language
from django.utils.translation import gettext_lazy as _

from apps.core.models import IMAGE_VALIDATOR

phone_validator = RegexValidator(r"^\+?[0-9 ]{7,20}$", _("Enter a valid phone number."))


class User(AbstractUser):
    LANG_CHOICES = [("ar", _("Arabic")), ("en", _("English"))]
    THEME_CHOICES = [("auto", _("Automatic")), ("light", _("Light")), ("dark", _("Dark"))]

    phone = models.CharField(_("mobile"), max_length=20, blank=True, validators=[phone_validator])
    job_title = models.CharField(_("job title"), max_length=100, blank=True)
    avatar = models.FileField(_("photo"), upload_to="avatars/", blank=True, validators=[IMAGE_VALIDATOR])
    preferred_language = models.CharField(_("language"), max_length=5, choices=LANG_CHOICES, default="ar")
    preferred_theme = models.CharField(_("theme"), max_length=5, choices=THEME_CHOICES, default="auto")

    class Meta(AbstractUser.Meta):
        verbose_name = _("user")
        verbose_name_plural = _("users")
        ordering = ["first_name", "last_name", "username"]
        permissions = [("hijack_user", _("Can log in as another user"))]

    def __str__(self):
        return self.get_full_name() or self.username

    @property
    def initials(self) -> str:
        parts = [p for p in (self.first_name, self.last_name) if p]
        if parts:
            return "".join(p[0] for p in parts[:2]).upper()
        return self.username[:2].upper()


class RoleProfile(models.Model):
    """Extra, bilingual information for a Django ``Group`` (shown as a *role* in the UI)."""

    group = models.OneToOneField(Group, on_delete=models.CASCADE, related_name="profile")
    name_en = models.CharField(_("name (English)"), max_length=150, blank=True)
    description = models.TextField(_("description"), blank=True)
    color = models.CharField(_("color"), max_length=7, default="#6d4aff")

    class Meta:
        verbose_name = _("role profile")
        verbose_name_plural = _("role profiles")

    def __str__(self):
        return self.display_name

    @property
    def display_name(self) -> str:
        if (get_language() or "ar").startswith("en") and self.name_en:
            return self.name_en
        return self.group.name


def role_name(group: Group) -> str:
    profile = getattr(group, "profile", None)
    return profile.display_name if profile else group.name
