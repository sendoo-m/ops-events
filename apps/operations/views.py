import datetime

import django_filters
from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST

from apps.catalog.models import Category, Project, Season, Show
from apps.core.crud import OpsCreateView, OpsDetailView, OpsListView, OpsUpdateView

from .forms import AttendanceReportForm
from .models import AttendanceReport
from .services import missing_reports


class ReportFilter(django_filters.FilterSet):
    season = django_filters.ModelChoiceFilter(
        field_name="project__season", queryset=Season.objects.all(), label=gettext_lazy("Season")
    )
    category = django_filters.ModelChoiceFilter(
        field_name="project__category", queryset=Category.objects.all(), label=gettext_lazy("Category")
    )
    project = django_filters.ModelChoiceFilter(queryset=Project.objects.none(), label=gettext_lazy("Project"))
    date_from = django_filters.DateFilter(field_name="date", lookup_expr="gte", label=gettext_lazy("From"))
    date_to = django_filters.DateFilter(field_name="date", lookup_expr="lte", label=gettext_lazy("To"))
    status = django_filters.ChoiceFilter(
        choices=AttendanceReport.Status.choices, label=gettext_lazy("Status")
    )

    class Meta:
        model = AttendanceReport
        fields = ["season", "category", "project", "date_from", "date_to", "status"]

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.filters["project"].queryset = Project.objects.for_user(user).order_by("name_ar")


class ReportListView(OpsListView):
    model = AttendanceReport
    filterset_class = ReportFilter
    url_prefix = "operations:report"
    template_name = "operations/report_list.html"
    partial_template_name = "operations/_report_table.html"

    def get_filterset_kwargs(self, filterset_class):
        return {**super().get_filterset_kwargs(filterset_class), "user": self.request.user}

    def get_queryset(self):
        return (
            super()
            .get_queryset()
            .select_related("project__category", "show__venue", "submitted_by", "approved_by")
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["totals"] = self.object_list.totals()
        ctx["can_approve"] = self.request.user.has_perm("operations.approve_attendancereport")
        ctx["missing_today"] = missing_reports(timezone.localdate(), self.request.user)
        return ctx


class ReportCreateView(OpsCreateView):
    model = AttendanceReport
    form_class = AttendanceReportForm
    url_prefix = "operations:report"
    template_name = "operations/report_form.html"
    success_message = gettext_lazy("Today's numbers were submitted. Thank you!")

    def get_page_title(self):
        return _("Record daily numbers")

    def get_initial(self):
        initial = {"date": self.request.GET.get("date") or timezone.localdate()}
        if self.request.GET.get("project"):
            initial["project"] = self.request.GET["project"]
        if self.request.GET.get("show"):
            initial["show"] = self.request.GET["show"]
        return initial

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "user": self.request.user}

    def form_valid(self, form):
        form.instance.submitted_by = self.request.user
        return super().form_valid(form)

    def get_success_url(self):
        return self.object.get_absolute_url()


class ReportUpdateView(OpsUpdateView):
    """Only operations managers (``change_attendancereport``) may correct submitted numbers."""

    model = AttendanceReport
    form_class = AttendanceReportForm
    url_prefix = "operations:report"
    template_name = "operations/report_form.html"

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "user": self.request.user}

    def get_success_url(self):
        return self.object.get_absolute_url()


class ReportDetailView(OpsDetailView):
    model = AttendanceReport
    url_prefix = "operations:report"
    template_name = "operations/report_detail.html"

    def get_queryset(self):
        return super().get_queryset().select_related("project__category", "project__season", "show__venue")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        user = self.request.user
        ctx["can_approve"] = (
            user.has_perm("operations.approve_attendancereport") and not self.object.is_approved
        )
        ctx["page_title"] = str(self.object)
        return ctx


def _approve(reports, user):
    now = timezone.now()
    count = 0
    for report in reports:
        if report.status != AttendanceReport.Status.APPROVED:
            report.status = AttendanceReport.Status.APPROVED
            report.approved_by, report.approved_at = user, now
            report.save(update_fields=["status", "approved_by", "approved_at", "updated_at"])
            count += 1
    return count


@require_POST
@login_required
@permission_required("operations.approve_attendancereport", raise_exception=True)
def report_approve(request, pk):
    report = get_object_or_404(AttendanceReport.objects.for_user(request.user), pk=pk)
    _approve([report], request.user)
    messages.success(request, _("Report approved."))
    return redirect(request.POST.get("next") or report.get_absolute_url())


@require_POST
@login_required
@permission_required("operations.approve_attendancereport", raise_exception=True)
def report_bulk_approve(request):
    ids = [int(i) for i in request.POST.getlist("ids") if i.isdigit()]
    reports = AttendanceReport.objects.for_user(request.user).filter(pk__in=ids)
    count = _approve(reports, request.user)
    if count:
        messages.success(request, _("%(count)s reports approved.") % {"count": count})
    else:
        messages.info(request, _("No reports were selected."))
    return redirect(request.POST.get("next") or reverse("operations:report_list"))


@login_required
def show_select(request):
    """HTMX: refresh the *show* select when project/date change on the report form."""
    project_id, date = request.GET.get("project"), request.GET.get("date")
    shows = Show.objects.none()
    if project_id and project_id.isdigit():
        project = Project.objects.for_user(request.user).filter(pk=project_id).first()
        if project:
            shows = project.shows.filter(is_cancelled=False)
            try:
                shows = shows.filter(date=datetime.date.fromisoformat(date))
            except (TypeError, ValueError):
                shows = shows.none()
    return render(request, "operations/_show_field.html", {"shows": shows.select_related("venue")})


@login_required
@permission_required("operations.view_attendancereport", raise_exception=True)
def missing_view(request):
    try:
        date = datetime.date.fromisoformat(request.GET.get("date", ""))
    except ValueError:
        date = timezone.localdate()
    return render(
        request,
        "operations/missing.html",
        {
            "page_title": _("Missing daily numbers"),
            "date": date,
            "missing": missing_reports(date, request.user),
        },
    )
