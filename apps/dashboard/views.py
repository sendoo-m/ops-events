import datetime

from django import forms
from django.contrib.auth.decorators import login_required
from django.shortcuts import render
from django.utils import timezone
from django.utils.translation import get_language, gettext_lazy
from django.utils.translation import gettext as _

from apps.catalog.models import Category, Project, Season
from apps.core.forms import BootstrapFormMixin, DateInput
from apps.issues.models import Issue, Severity
from apps.operations.services import missing_reports

from . import stats

PRESETS = [
    ("today", gettext_lazy("Today")),
    ("7", gettext_lazy("Last 7 days")),
    ("14", gettext_lazy("Last 14 days")),
    ("30", gettext_lazy("Last 30 days")),
    ("season", gettext_lazy("Whole season")),
]


class DashboardFilterForm(BootstrapFormMixin, forms.Form):
    season = forms.ModelChoiceField(Season.objects.all(), required=False, label=gettext_lazy("Season"))
    category = forms.ModelChoiceField(
        Category.objects.filter(is_active=True), required=False, label=gettext_lazy("Category")
    )
    project = forms.ModelChoiceField(Project.objects.none(), required=False, label=gettext_lazy("Project"))
    period = forms.ChoiceField(choices=PRESETS, required=False, label=gettext_lazy("Period"), initial="14")
    date_from = forms.DateField(required=False, widget=DateInput(), label=gettext_lazy("From"))
    date_to = forms.DateField(required=False, widget=DateInput(), label=gettext_lazy("To"))

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["project"].queryset = Project.objects.for_user(user).order_by("name_ar")

    def to_filters(self) -> stats.Filters:
        data = self.cleaned_data if self.is_valid() else {}
        today = timezone.localdate()
        f = stats.Filters(
            season=data.get("season"), category=data.get("category"), project=data.get("project")
        )
        period = data.get("period") or "14"
        if data.get("date_from") or data.get("date_to"):
            f.date_from, f.date_to = data.get("date_from"), data.get("date_to") or today
        elif period == "today":
            f.date_from = f.date_to = today
        elif period == "season":
            season = f.season or Season.objects.filter(is_active=True).first()
            if season:
                f.date_from, f.date_to = season.start_date, min(season.end_date, today)
        else:
            days = int(period) if period.isdigit() else 14
            f.date_from, f.date_to = today - datetime.timedelta(days=days - 1), today
        return f


def _pick(row, prefix):
    en = (get_language() or "ar").startswith("en")
    return (row.get(f"{prefix}_en") if en else row.get(f"{prefix}_ar")) or row.get(f"{prefix}_ar") or "—"


def build_charts(user, f):
    trend = stats.attendance_trend(user, f)
    projects = stats.by_project(user, f)
    categories = stats.by_category(user, f)
    issue_types = stats.issues_by_type(user, f)
    issue_categories = stats.issues_by_category(user, f)
    return {
        "labels": {
            "bookings": _("Bookings"),
            "checked_in": _("Check-ins"),
            "rate": _("Attendance %"),
            "occurrences": _("Occurrences"),
            "weekdays": [_("Mon"), _("Tue"), _("Wed"), _("Thu"), _("Fri"), _("Sat"), _("Sun")],
            "no_data": _("No data for this period"),
        },
        "trend": trend,
        "projects": {
            "names": [_pick(r, "project__name") for r in projects],
            "bookings": [r["bookings"] or 0 for r in projects],
            "checked_in": [r["checked_in"] or 0 for r in projects],
        },
        "categories": [
            {
                "name": _pick(r, "project__category__name"),
                "value": r["checked_in"] or 0,
                "itemStyle": {"color": r["project__category__color"]},
            }
            for r in categories
        ],
        "issue_types": [
            {
                "name": _pick(r, "issue__category__issue_type__name"),
                "value": r["n"],
                "itemStyle": {"color": r["issue__category__issue_type__color"]},
            }
            for r in issue_types
        ],
        "issue_categories": {
            "names": [_pick(r, "issue__category__name") for r in issue_categories],
            "values": [r["n"] for r in issue_categories],
        },
        "heatmap": stats.issues_heatmap(user, f),
    }


@login_required
def home(request):
    user = request.user
    form = DashboardFilterForm(request.GET or None, user=user, initial={"period": "14"})
    f = form.to_filters()
    today = timezone.localdate()
    context = {
        "page_title": _("Dashboard"),
        "form": form,
        "filters": f,
        "kpi": stats.kpis(user, f),
        "charts": build_charts(user, f),
        "severity": stats.issues_by_severity(user, f),
        "missing_today": missing_reports(today, user),
        "critical_issues": Issue.objects.for_user(user)
        .open()
        .filter(severity__in=[Severity.CRITICAL, Severity.HIGH])
        .with_counts()
        .select_related("project", "category")[:6],
        "my_projects": Project.objects.for_user(user).active().select_related("category")[:8],
        "presets": PRESETS,
        "today": today,
    }
    if getattr(request, "htmx", False) and request.htmx.target == "dashboard-body":
        return render(request, "dashboard/_body.html", context)
    return render(request, "dashboard/home.html", context)
