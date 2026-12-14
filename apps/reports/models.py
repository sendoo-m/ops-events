from django.db import models
from django.utils.translation import gettext_lazy as _


class ReportAccess(models.Model):
    """Table-less model that only carries the *export reports* permission."""

    class Meta:
        managed = False
        default_permissions = ()
        verbose_name = _("report")
        verbose_name_plural = _("reports")
        permissions = [("export_reports", _("Can view and export reports"))]

    def __str__(self) -> str:
        return str(self._meta.verbose_name)
