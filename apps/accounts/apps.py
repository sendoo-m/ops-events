from django.apps import AppConfig
from django.utils.translation import gettext_lazy as _


class AccountsConfig(AppConfig):
    name = "apps.accounts"
    verbose_name = _("Users & permissions")

    def ready(self):
        from auditlog.registry import auditlog
        from django.contrib.auth.models import Group

        from . import signals  # noqa: F401
        from .models import RoleProfile, User

        auditlog.register(
            User,
            exclude_fields=["password", "last_login"],
            m2m_fields={"groups", "user_permissions"},
        )
        auditlog.register(Group, m2m_fields={"permissions"})
        auditlog.register(RoleProfile)
