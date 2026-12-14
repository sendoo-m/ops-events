from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class CoreConfig(AppConfig):
    name = "apps.core"
    verbose_name = _("System")

    def ready(self):
        from auditlog.registry import auditlog

        from .models import SiteSettings

        auditlog.register(SiteSettings)
