from django.conf import settings
from django.db import models
from django.db.models import F, Q
from django.urls import reverse
from django.utils.translation import gettext_lazy as _

from apps.catalog.models import Project, ScopedByProjectQuerySet, Show
from apps.core.models import TimeStampedModel


class AttendanceReportQuerySet(ScopedByProjectQuerySet):
    def totals(self):
        agg = self.aggregate(bookings=models.Sum("bookings_total"), checked_in=models.Sum("checked_in_total"))
        bookings, checked_in = agg["bookings"] or 0, agg["checked_in"] or 0
        return {
            "bookings": bookings,
            "checked_in": checked_in,
            "no_show": bookings - checked_in,
            "rate": (checked_in / bookings * 100) if bookings else None,
            "count": self.count(),
        }


class AttendanceReport(TimeStampedModel):
    """End-of-day numbers: total bookings and total QR check-ins.

    One report per project per day, or — when the project has shows that day —
    one report per show (decision Q5). Check-ins can never exceed bookings (Q2) and
    the submitting team cannot edit after submission (Q3).
    """

    class Status(models.TextChoices):
        SUBMITTED = "submitted", _("Submitted")
        APPROVED = "approved", _("Approved")

    project = models.ForeignKey(
        Project, verbose_name=_("project"), on_delete=models.PROTECT, related_name="attendance_reports"
    )
    show = models.ForeignKey(
        Show,
        verbose_name=_("show"),
        on_delete=models.PROTECT,
        related_name="attendance_reports",
        null=True,
        blank=True,
    )
    date = models.DateField(_("date"))
    bookings_total = models.PositiveIntegerField(_("total bookings"))
    checked_in_total = models.PositiveIntegerField(
        _("total check-ins"), help_text=_("Visitors whose ticket QR code was scanned at the gate.")
    )
    notes = models.TextField(_("notes"), blank=True)
    status = models.CharField(_("status"), max_length=10, choices=Status.choices, default=Status.SUBMITTED)
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("submitted by"),
        on_delete=models.PROTECT,
        related_name="+",
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("approved by"),
        on_delete=models.PROTECT,
        related_name="+",
        null=True,
        blank=True,
    )
    approved_at = models.DateTimeField(_("approved at"), null=True, blank=True)

    objects = AttendanceReportQuerySet.as_manager()

    class Meta:
        verbose_name = _("attendance report")
        verbose_name_plural = _("attendance reports")
        ordering = ["-date", "project__name_en", "show__start_time"]
        permissions = [("approve_attendancereport", _("Can approve attendance reports"))]
        constraints = [
            models.CheckConstraint(
                condition=Q(checked_in_total__lte=F("bookings_total")),
                name="attendance_checkins_lte_bookings",
            ),
            models.UniqueConstraint(
                fields=["project", "date"],
                condition=Q(show__isnull=True),
                name="uniq_daily_report_per_project",
            ),
            models.UniqueConstraint(
                fields=["show"], condition=Q(show__isnull=False), name="uniq_report_per_show"
            ),
        ]
        indexes = [models.Index(fields=["date", "project"])]

    def __str__(self):
        label = self.show.title if self.show_id else self.project.name
        return f"{label} — {self.date:%Y-%m-%d}"

    @property
    def no_show(self) -> int:
        return self.bookings_total - self.checked_in_total

    @property
    def attendance_rate(self) -> float | None:
        if not self.bookings_total:
            return None
        return self.checked_in_total / self.bookings_total * 100

    @property
    def is_approved(self) -> bool:
        return self.status == self.Status.APPROVED

    def get_absolute_url(self):
        return reverse("operations:report_detail", args=[self.pk])
