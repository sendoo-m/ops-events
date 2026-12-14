from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class CatalogConfig(AppConfig):
    name = "apps.catalog"
    verbose_name = _("Seasons & projects")

    def ready(self):
        from auditlog.registry import auditlog

        from .models import Category, Project, ProjectMember, Season, Show, Venue

        for model in (Season, Category, Project, ProjectMember, Venue, Show):
            auditlog.register(model)
