from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.core.models import IMAGE_VALIDATOR, BilingualNameModel, TimeStampedModel, localized

VIEW_ALL_PROJECTS = "catalog.view_all_projects"


def sees_all_projects(user) -> bool:
    return bool(user and user.is_authenticated and user.has_perm(VIEW_ALL_PROJECTS))


class Season(BilingualNameModel, TimeStampedModel):
    start_date = models.DateField(_("start date"))
    end_date = models.DateField(_("end date"))
    is_active = models.BooleanField(_("active"), default=True)
    logo = models.FileField(_("logo"), upload_to="seasons/", blank=True, validators=[IMAGE_VALIDATOR])

    class Meta:
        verbose_name = _("season")
        verbose_name_plural = _("seasons")
        ordering = ["-start_date"]

    def clean(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({"end_date": _("End date must be on or after the start date.")})


class Category(BilingualNameModel, TimeStampedModel):
    """Zones, Pop up, Concerts, Plays, Experiences … (editable)."""

    code = models.SlugField(_("code"), max_length=40, unique=True)
    icon = models.CharField(
        _("icon"), max_length=40, default="grid", help_text=_("Bootstrap icon name, e.g. music-note-beamed")
    )
    color = models.CharField(_("color"), max_length=7, default="#6d4aff")
    has_shows = models.BooleanField(
        _("has shows"),
        default=False,
        help_text=_("Attendance is recorded per show (concerts, plays) instead of once per day."),
    )
    order = models.PositiveSmallIntegerField(_("order"), default=0)
    is_active = models.BooleanField(_("active"), default=True)

    class Meta:
        verbose_name = _("category")
        verbose_name_plural = _("categories")
        ordering = ["order", "name_en"]


class ProjectQuerySet(models.QuerySet):
    def for_user(self, user):
        if sees_all_projects(user):
            return self
        if not user or not user.is_authenticated:
            return self.none()
        return self.filter(members__user=user).distinct()

    def active(self):
        return self.filter(status=Project.Status.ACTIVE)


class Project(TimeStampedModel):
    """A zone / venue / production inside a season, e.g. *Wonder Garden* or *Boulevard City*."""

    class Status(models.TextChoices):
        PLANNED = "planned", _("Planned")
        ACTIVE = "active", _("Running")
        COMPLETED = "completed", _("Completed")
        CANCELLED = "cancelled", _("Cancelled")

    season = models.ForeignKey(
        Season, verbose_name=_("season"), on_delete=models.PROTECT, related_name="projects"
    )
    category = models.ForeignKey(
        Category, verbose_name=_("category"), on_delete=models.PROTECT, related_name="projects"
    )
    name_ar = models.CharField(_("name (Arabic)"), max_length=150)
    name_en = models.CharField(_("name (English)"), max_length=150)
    location_ar = models.CharField(_("location (Arabic)"), max_length=200, blank=True)
    location_en = models.CharField(_("location (English)"), max_length=200, blank=True)
    start_date = models.DateField(_("start date"))
    end_date = models.DateField(_("end date"))
    status = models.CharField(_("status"), max_length=12, choices=Status.choices, default=Status.PLANNED)

    # Fixed staffing for the whole project (decision Q1)
    managers_count = models.PositiveSmallIntegerField(_("project managers"), default=1)
    supervisors_count = models.PositiveSmallIntegerField(_("supervisors"), default=0)
    organizers_count = models.PositiveSmallIntegerField(_("organizers"), default=0)
    scanners_count = models.PositiveSmallIntegerField(_("scanner devices"), default=0)

    # Fixed daily schedule
    gates_open_time = models.TimeField(_("gates open"), null=True, blank=True)
    gates_close_time = models.TimeField(_("gates close"), null=True, blank=True)
    staff_in_time = models.TimeField(_("staff check-in"), null=True, blank=True)
    staff_out_time = models.TimeField(_("staff check-out"), null=True, blank=True)

    notes = models.TextField(_("notes"), blank=True)

    objects = ProjectQuerySet.as_manager()

    class Meta:
        verbose_name = _("project")
        verbose_name_plural = _("projects")
        ordering = ["-start_date", "name_en"]
        permissions = [("view_all_projects", _("Can see all projects"))]

    def __str__(self):
        return self.name

    @property
    def name(self):
        return localized(self, "name")

    @property
    def location(self):
        return localized(self, "location")

    @property
    def team_size(self) -> int:
        return self.managers_count + self.supervisors_count + self.organizers_count

    @property
    def is_running_today(self) -> bool:
        today = timezone.localdate()
        return self.status == self.Status.ACTIVE and self.start_date <= today <= self.end_date

    def get_absolute_url(self):
        return reverse("catalog:project_detail", args=[self.pk])

    def clean(self):
        if self.start_date and self.end_date and self.end_date < self.start_date:
            raise ValidationError({"end_date": _("End date must be on or after the start date.")})

    def is_member(self, user) -> bool:
        return self.members.filter(user=user).exists()


class ProjectMember(TimeStampedModel):
    class Role(models.TextChoices):
        MANAGER = "manager", _("Project manager")
        SUPERVISOR = "supervisor", _("Supervisor")
        ORGANIZER = "organizer", _("Organizer")
        VIEWER = "viewer", _("Viewer")

    project = models.ForeignKey(
        Project, verbose_name=_("project"), on_delete=models.CASCADE, related_name="members"
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, verbose_name=_("user"), on_delete=models.CASCADE, related_name="memberships"
    )
    role = models.CharField(_("role in project"), max_length=12, choices=Role.choices, default=Role.MANAGER)

    class Meta:
        verbose_name = _("project member")
        verbose_name_plural = _("project team")
        ordering = ["role", "user__first_name"]
        constraints = [models.UniqueConstraint(fields=["project", "user"], name="uniq_project_member")]

    def __str__(self):
        return f"{self.user} — {self.get_role_display()}"


class ScopedByProjectQuerySet(models.QuerySet):
    def for_user(self, user):
        if sees_all_projects(user):
            return self
        if not user or not user.is_authenticated:
            return self.none()
        return self.filter(project__members__user=user).distinct()


class Venue(BilingualNameModel, TimeStampedModel):
    """A stage/hall inside a project, e.g. *Mohammed Abdu Arena* inside *Boulevard City*."""

    project = models.ForeignKey(
        Project, verbose_name=_("project"), on_delete=models.CASCADE, related_name="venues"
    )
    capacity = models.PositiveIntegerField(_("capacity"), null=True, blank=True)
    is_active = models.BooleanField(_("active"), default=True)

    objects = ScopedByProjectQuerySet.as_manager()

    class Meta:
        verbose_name = _("venue")
        verbose_name_plural = _("venues")
        ordering = ["name_en"]


class Show(TimeStampedModel):
    """A single performance (concert / play) on a date at a venue."""

    project = models.ForeignKey(
        Project, verbose_name=_("project"), on_delete=models.CASCADE, related_name="shows"
    )
    venue = models.ForeignKey(
        Venue, verbose_name=_("venue"), on_delete=models.PROTECT, related_name="shows", null=True, blank=True
    )
    category = models.ForeignKey(
        Category,
        verbose_name=_("type"),
        on_delete=models.PROTECT,
        related_name="shows",
        null=True,
        blank=True,
        help_text=_("Concert, play … Leave empty to use the project category."),
    )
    title_ar = models.CharField(_("title (Arabic)"), max_length=200)
    title_en = models.CharField(_("title (English)"), max_length=200, blank=True)
    date = models.DateField(_("date"))
    start_time = models.TimeField(_("start time"))
    end_time = models.TimeField(_("end time"), null=True, blank=True)
    is_cancelled = models.BooleanField(_("cancelled"), default=False)

    objects = ScopedByProjectQuerySet.as_manager()

    class Meta:
        verbose_name = _("show")
        verbose_name_plural = _("shows")
        ordering = ["date", "start_time"]

    def __str__(self):
        venue = f" — {self.venue}" if self.venue_id else ""
        return f"{self.title}{venue} ({self.date:%Y-%m-%d} {self.start_time:%H:%M})"

    @property
    def title(self):
        return localized(self, "title")

    @property
    def effective_category(self):
        return self.category or self.project.category

    def clean(self):
        if self.venue_id and self.project_id and self.venue.project_id != self.project_id:
            raise ValidationError({"venue": _("This venue belongs to another project.")})
