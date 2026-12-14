from django.conf import settings
from django.db import models
from django.db.models import Count
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.accounts.models import phone_validator
from apps.catalog.models import Project, ScopedByProjectQuerySet, Show
from apps.core.models import BilingualNameModel, TimeStampedModel, localized


class Severity(models.TextChoices):
    LOW = "low", _("Low")
    MEDIUM = "medium", _("Medium")
    HIGH = "high", _("High")
    CRITICAL = "critical", _("Critical")


SEVERITY_COLORS = {"low": "secondary", "medium": "info", "high": "warning", "critical": "danger"}


class IssueType(BilingualNameModel, TimeStampedModel):
    """Top-level grouping: *App & users (technical support)* or *Event (operations)*."""

    code = models.SlugField(_("code"), max_length=40, unique=True)
    icon = models.CharField(_("icon"), max_length=40, default="exclamation-triangle")
    color = models.CharField(_("color"), max_length=7, default="#6d4aff")
    order = models.PositiveSmallIntegerField(_("order"), default=0)

    class Meta:
        verbose_name = _("issue type")
        verbose_name_plural = _("issue types")
        ordering = ["order", "name_en"]


class IssueCategory(BilingualNameModel, TimeStampedModel):
    """A recurring problem template with a ready-made suggested solution."""

    issue_type = models.ForeignKey(
        IssueType, verbose_name=_("issue type"), on_delete=models.PROTECT, related_name="categories"
    )
    suggested_solution_ar = models.TextField(_("suggested solution (Arabic)"), blank=True)
    suggested_solution_en = models.TextField(_("suggested solution (English)"), blank=True)
    default_severity = models.CharField(
        _("default priority"), max_length=10, choices=Severity.choices, default=Severity.MEDIUM
    )
    order = models.PositiveSmallIntegerField(_("order"), default=0)
    is_active = models.BooleanField(_("active"), default=True)

    class Meta:
        verbose_name = _("issue category")
        verbose_name_plural = _("issue categories")
        ordering = ["issue_type__order", "order", "name_en"]

    @property
    def suggested_solution(self):
        return localized(self, "suggested_solution")


class IssueQuerySet(ScopedByProjectQuerySet):
    def with_counts(self):
        return self.annotate(occurrence_count=Count("occurrences", distinct=True))

    def open(self):
        return self.exclude(status__in=[Issue.Status.RESOLVED, Issue.Status.CLOSED])


class Issue(TimeStampedModel):
    class Status(models.TextChoices):
        OPEN = "open", _("Open")
        IN_PROGRESS = "in_progress", _("In progress")
        RESOLVED = "resolved", _("Resolved")
        CLOSED = "closed", _("Closed")

    project = models.ForeignKey(
        Project, verbose_name=_("project"), on_delete=models.PROTECT, related_name="issues"
    )
    show = models.ForeignKey(
        Show, verbose_name=_("show"), on_delete=models.SET_NULL, related_name="issues", null=True, blank=True
    )
    category = models.ForeignKey(
        IssueCategory, verbose_name=_("category"), on_delete=models.PROTECT, related_name="issues"
    )
    title = models.CharField(_("title"), max_length=200, blank=True)
    description = models.TextField(_("description"), blank=True)
    severity = models.CharField(
        _("priority"), max_length=10, choices=Severity.choices, default=Severity.MEDIUM
    )
    status = models.CharField(_("status"), max_length=12, choices=Status.choices, default=Status.OPEN)
    occurred_at = models.DateTimeField(_("first occurred at"), default=timezone.now)
    attachment = models.ImageField(_("photo"), upload_to="issues/%Y/%m/", blank=True)
    reported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name=_("reported by"), on_delete=models.PROTECT, related_name="+"
    )
    assigned_to = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("assigned to"),
        on_delete=models.SET_NULL,
        related_name="assigned_issues",
        null=True,
        blank=True,
    )
    resolution = models.TextField(_("resolution"), blank=True)
    resolved_at = models.DateTimeField(_("resolved at"), null=True, blank=True)
    resolved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        verbose_name=_("resolved by"),
        on_delete=models.SET_NULL,
        related_name="+",
        null=True,
        blank=True,
    )

    objects = IssueQuerySet.as_manager()

    class Meta:
        verbose_name = _("issue")
        verbose_name_plural = _("issues")
        ordering = ["-occurred_at"]
        permissions = [("view_visitor_pii", _("Can see visitors' personal data"))]
        indexes = [models.Index(fields=["status", "severity"]), models.Index(fields=["occurred_at"])]

    def __str__(self):
        return self.display_title

    @property
    def display_title(self):
        return self.title or self.category.name

    @property
    def is_open(self):
        return self.status in (self.Status.OPEN, self.Status.IN_PROGRESS)

    @property
    def severity_color(self):
        return SEVERITY_COLORS.get(self.severity, "secondary")

    @property
    def resolution_minutes(self):
        if not self.resolved_at:
            return None
        return int((self.resolved_at - self.occurred_at).total_seconds() // 60)

    def get_absolute_url(self):
        return reverse("issues:issue_detail", args=[self.pk])

    def mark_resolved(self, user, resolution=""):
        self.status = self.Status.RESOLVED
        self.resolved_at = timezone.now()
        self.resolved_by = user
        if resolution:
            self.resolution = resolution


class IssueOccurrence(TimeStampedModel):
    """One affected visitor / one more time the same issue happened (decision Q6)."""

    issue = models.ForeignKey(
        Issue, verbose_name=_("issue"), on_delete=models.CASCADE, related_name="occurrences"
    )
    occurred_at = models.DateTimeField(_("time"), default=timezone.now)
    visitor_name = models.CharField(_("visitor name"), max_length=150, blank=True)
    visitor_email = models.EmailField(_("visitor email"), blank=True)
    visitor_phone = models.CharField(
        _("visitor mobile"), max_length=20, blank=True, validators=[phone_validator]
    )
    booking_reference = models.CharField(_("booking / ticket number"), max_length=60, blank=True)
    notes = models.CharField(_("notes"), max_length=300, blank=True)
    recorded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name=_("recorded by"), on_delete=models.PROTECT, related_name="+"
    )

    class Meta:
        verbose_name = _("occurrence")
        verbose_name_plural = _("occurrences")
        ordering = ["-occurred_at"]

    def __str__(self):
        return f"{self.issue} @ {self.occurred_at:%H:%M}"

    @property
    def has_visitor_data(self):
        return any([self.visitor_name, self.visitor_email, self.visitor_phone, self.booking_reference])
