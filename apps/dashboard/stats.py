"""Aggregations behind the dashboard and the exported reports.

Time-of-day bucketing is done in Python (``timezone.localtime``) instead of SQL so
it works on MySQL without timezone tables (PythonAnywhere free tier).
"""

import datetime
from collections import Counter, defaultdict
from dataclasses import dataclass

from django.db.models import Count, Sum
from django.utils import timezone

from apps.catalog.models import Category, Project, Season
from apps.issues.models import Issue, IssueOccurrence, Severity
from apps.operations.models import AttendanceReport


@dataclass
class Filters:
    season: Season | None = None
    category: Category | None = None
    project: Project | None = None
    date_from: datetime.date | None = None
    date_to: datetime.date | None = None


def _daterange(start, end):
    day = start
    while day <= end:
        yield day
        day += datetime.timedelta(days=1)


def reports_qs(user, f: Filters):
    qs = AttendanceReport.objects.for_user(user)
    if f.season:
        qs = qs.filter(project__season=f.season)
    if f.category:
        qs = qs.filter(project__category=f.category)
    if f.project:
        qs = qs.filter(project=f.project)
    if f.date_from:
        qs = qs.filter(date__gte=f.date_from)
    if f.date_to:
        qs = qs.filter(date__lte=f.date_to)
    return qs


def issues_qs(user, f: Filters):
    qs = Issue.objects.for_user(user)
    if f.season:
        qs = qs.filter(project__season=f.season)
    if f.category:
        qs = qs.filter(project__category=f.category)
    if f.project:
        qs = qs.filter(project=f.project)
    return qs


def issues_in_period(user, f: Filters):
    qs = issues_qs(user, f)
    if f.date_from:
        qs = qs.filter(occurred_at__date__gte=f.date_from)
    if f.date_to:
        qs = qs.filter(occurred_at__date__lte=f.date_to)
    return qs


def occurrences_qs(user, f: Filters):
    qs = IssueOccurrence.objects.filter(issue__in=issues_qs(user, f))
    if f.date_from:
        qs = qs.filter(occurred_at__date__gte=f.date_from)
    if f.date_to:
        qs = qs.filter(occurred_at__date__lte=f.date_to)
    return qs


def kpis(user, f: Filters):
    totals = reports_qs(user, f).totals()
    issues = issues_in_period(user, f)
    resolved = issues.filter(resolved_at__isnull=False).values_list("occurred_at", "resolved_at")
    durations = [(r - o).total_seconds() / 60 for o, r in resolved if r and o and r >= o]
    return {
        **totals,
        "issues": issues.count(),
        "occurrences": occurrences_qs(user, f).count(),
        "open_issues": issues.open().count(),
        "critical_open": issues.open().filter(severity=Severity.CRITICAL).count(),
        "avg_resolution_min": round(sum(durations) / len(durations)) if durations else None,
    }


def attendance_trend(user, f: Filters):
    rows = (
        reports_qs(user, f)
        .values("date")
        .annotate(bookings=Sum("bookings_total"), checked_in=Sum("checked_in_total"))
        .order_by("date")
    )
    by_day = {r["date"]: r for r in rows}
    if not by_day:
        return {"labels": [], "bookings": [], "checked_in": [], "rate": []}
    start = f.date_from or min(by_day)
    end = f.date_to or max(by_day)
    labels, bookings, checked_in, rate = [], [], [], []
    for day in _daterange(start, end):
        r = by_day.get(day, {"bookings": 0, "checked_in": 0})
        labels.append(day.isoformat())
        bookings.append(r["bookings"] or 0)
        checked_in.append(r["checked_in"] or 0)
        rate.append(round(r["checked_in"] / r["bookings"] * 100, 1) if r["bookings"] else None)
    return {"labels": labels, "bookings": bookings, "checked_in": checked_in, "rate": rate}


def by_project(user, f: Filters, limit=12):
    rows = (
        reports_qs(user, f)
        .values("project_id", "project__name_ar", "project__name_en")
        .annotate(bookings=Sum("bookings_total"), checked_in=Sum("checked_in_total"))
        .order_by("-bookings")[:limit]
    )
    return list(rows)


def by_category(user, f: Filters):
    return list(
        reports_qs(user, f)
        .values("project__category__name_ar", "project__category__name_en", "project__category__color")
        .annotate(bookings=Sum("bookings_total"), checked_in=Sum("checked_in_total"))
        .order_by("-checked_in")
    )


def issues_by_type(user, f: Filters):
    return list(
        occurrences_qs(user, f)
        .values(
            "issue__category__issue_type__name_ar",
            "issue__category__issue_type__name_en",
            "issue__category__issue_type__color",
        )
        .annotate(n=Count("id"))
        .order_by("-n")
    )


def issues_by_category(user, f: Filters, limit=10):
    return list(
        occurrences_qs(user, f)
        .values("issue__category__name_ar", "issue__category__name_en")
        .annotate(n=Count("id"))
        .order_by("-n")[:limit]
    )


def issues_heatmap(user, f: Filters):
    """Occurrences by weekday (0=Mon) × hour, in local time."""
    counter = Counter()
    for ts in occurrences_qs(user, f).values_list("occurred_at", flat=True).iterator():
        local = timezone.localtime(ts)
        counter[(local.weekday(), local.hour)] += 1
    return [[hour, day, n] for (day, hour), n in counter.items()]


def issues_by_severity(user, f: Filters):
    counts = defaultdict(int)
    for row in issues_in_period(user, f).values("severity").annotate(n=Count("id")):
        counts[row["severity"]] = row["n"]
    return [(value, label, counts.get(value, 0)) for value, label in Severity.choices]
