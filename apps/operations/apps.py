from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class OperationsConfig(AppConfig):
    name = "apps.operations"
    verbose_name = _("Daily operations")

    def ready(self):
        from auditlog.registry import auditlog

        from .models import AttendanceReport

        auditlog.register(AttendanceReport)
