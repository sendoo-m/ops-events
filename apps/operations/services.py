from dataclasses import dataclass

from apps.catalog.models import Project, Show

from .models import AttendanceReport


@dataclass
class ExpectedEntry:
    project: Project
    show: Show | None = None

    @property
    def label(self) -> str:
        return f"{self.project} — {self.show.title}" if self.show else str(self.project)


def missing_reports(date, user=None):
    """Projects (or shows) running on ``date`` that have no attendance report yet."""
    projects = Project.objects.active().filter(start_date__lte=date, end_date__gte=date)
    if user is not None:
        projects = projects.for_user(user)
    projects = projects.select_related("category").prefetch_related("members__user")

    reported = AttendanceReport.objects.filter(date=date).values_list("project_id", "show_id")
    reported_projects = {p for p, s in reported if s is None}
    reported_shows = {s for _p, s in reported if s is not None}

    shows_by_project: dict[int, list[Show]] = {}
    for show in Show.objects.filter(date=date, is_cancelled=False, project__in=projects).select_related(
        "venue"
    ):
        shows_by_project.setdefault(show.project_id, []).append(show)

    missing = []
    for project in projects:
        shows = shows_by_project.get(project.id)
        if shows:
            missing.extend(ExpectedEntry(project, s) for s in shows if s.id not in reported_shows)
        elif project.id not in reported_projects:
            missing.append(ExpectedEntry(project))
    return missing
