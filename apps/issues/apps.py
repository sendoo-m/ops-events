from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class IssuesConfig(AppConfig):
    name = "apps.issues"
    verbose_name = _("Issues")

    def ready(self):
        from auditlog.registry import auditlog

        from .models import Issue, IssueCategory, IssueOccurrence, IssueType

        auditlog.register(IssueType)
        auditlog.register(IssueCategory)
        auditlog.register(Issue)
        auditlog.register(IssueOccurrence, mask_fields=["visitor_email", "visitor_phone"])
