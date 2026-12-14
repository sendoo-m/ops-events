import django_filters
from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.db import transaction
from django.db.models import Count, Prefetch, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST

from apps.catalog.models import VIEW_ALL_PROJECTS, Category, Project, Season, Show
from apps.core.crud import Column, OpsCreateView, OpsDeleteView, OpsListView, OpsUpdateView
from apps.notifications.models import Notification
from apps.notifications.services import notify, users_with_perm

from .forms import IssueCategoryForm, IssueForm, IssueStatusForm, IssueTypeForm, OccurrenceForm
from .models import Issue, IssueCategory, IssueOccurrence, IssueType, Severity

# --------------------------------------------------------------------------- issues


class IssueFilter(django_filters.FilterSet):
    q = django_filters.CharFilter(method="search", label=gettext_lazy("Search"))
    season = django_filters.ModelChoiceFilter(
        field_name="project__season", queryset=Season.objects.all(), label=gettext_lazy("Season")
    )
    project_category = django_filters.ModelChoiceFilter(
        field_name="project__category",
        queryset=Category.objects.all(),
        label=gettext_lazy("Project category"),
    )
    project = django_filters.ModelChoiceFilter(queryset=Project.objects.none(), label=gettext_lazy("Project"))
    issue_type = django_filters.ModelChoiceFilter(
        field_name="category__issue_type", queryset=IssueType.objects.all(), label=gettext_lazy("Issue type")
    )
    category = django_filters.ModelChoiceFilter(
        queryset=IssueCategory.objects.select_related("issue_type"), label=gettext_lazy("Issue category")
    )
    severity = django_filters.ChoiceFilter(choices=Severity.choices, label=gettext_lazy("Priority"))
    status = django_filters.ChoiceFilter(choices=Issue.Status.choices, label=gettext_lazy("Status"))
    date_from = django_filters.DateFilter(
        field_name="occurred_at", lookup_expr="date__gte", label=gettext_lazy("From")
    )
    date_to = django_filters.DateFilter(
        field_name="occurred_at", lookup_expr="date__lte", label=gettext_lazy("To")
    )
    open_only = django_filters.BooleanFilter(method="filter_open", label=gettext_lazy("Open only"))

    class Meta:
        model = Issue
        fields = []

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.filters["project"].queryset = Project.objects.for_user(user).order_by("name_ar")

    def search(self, qs, name, value):
        return qs.filter(
            Q(title__icontains=value)
            | Q(description__icontains=value)
            | Q(category__name_ar__icontains=value)
            | Q(category__name_en__icontains=value)
            | Q(occurrences__booking_reference__icontains=value)
        ).distinct()

    def filter_open(self, qs, name, value):
        return qs.open() if value else qs


class IssueListView(OpsListView):
    model = Issue
    filterset_class = IssueFilter
    url_prefix = "issues:issue"
    template_name = "issues/issue_list.html"
    partial_template_name = "issues/_issue_table.html"
    search_placeholder = gettext_lazy("Title, description or booking number")

    def get_filterset_kwargs(self, filterset_class):
        return {**super().get_filterset_kwargs(filterset_class), "user": self.request.user}

    def get_queryset(self):
        return (
            super()
            .get_queryset()
            .with_counts()
            .select_related("project", "category__issue_type", "show", "reported_by", "assigned_to")
        )

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        qs = self.object_list
        ctx["summary"] = {
            "issues": qs.count(),
            "occurrences": IssueOccurrence.objects.filter(issue__in=qs).count(),
            "open": qs.open().count(),
            "critical": qs.open().filter(severity=Severity.CRITICAL).count(),
        }
        return ctx


def _notify_new_issue(issue, count, actor):
    if issue.severity not in (Severity.HIGH, Severity.CRITICAL):
        return
    level = Notification.Level.DANGER if issue.severity == Severity.CRITICAL else Notification.Level.WARNING
    notify(
        users_with_perm(VIEW_ALL_PROJECTS),
        title=lambda: (
            _("%(severity)s issue at %(project)s")
            % {"severity": issue.get_severity_display(), "project": issue.project}
        ),
        body=lambda: _("%(title)s — %(count)s visitor(s)") % {"title": issue.display_title, "count": count},
        url=issue.get_absolute_url(),
        level=level,
        icon="exclamation-octagon",
        exclude=actor,
    )


class IssueCreateView(OpsCreateView):
    model = Issue
    form_class = IssueForm
    url_prefix = "issues:issue"
    template_name = "issues/issue_form.html"

    def get_page_title(self):
        return _("Log an issue")

    def get_initial(self):
        initial = {}
        for key in ("project", "category", "show"):
            if self.request.GET.get(key):
                initial[key] = self.request.GET[key]
        return initial

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "user": self.request.user}

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        active = Prefetch(
            "categories", queryset=IssueCategory.objects.filter(is_active=True), to_attr="active_categories"
        )
        ctx["issue_types"] = IssueType.objects.prefetch_related(active).order_by("order")
        return ctx

    @transaction.atomic
    def form_valid(self, form):
        issue = form.save(commit=False)
        issue.reported_by = self.request.user
        issue.severity = form.cleaned_data["severity"]
        issue.save()
        count = form.cleaned_data.get("affected_count") or 1
        visitor = form.visitor_data()
        IssueOccurrence.objects.bulk_create(
            [
                IssueOccurrence(
                    issue=issue,
                    occurred_at=issue.occurred_at,
                    recorded_by=self.request.user,
                    **(visitor if i == 0 else {}),
                )
                for i in range(count)
            ]
        )
        self.object = issue
        _notify_new_issue(issue, count, self.request.user)
        messages.success(self.request, _("Issue logged with %(count)s occurrence(s).") % {"count": count})
        return redirect(issue.get_absolute_url())


class IssueUpdateView(OpsUpdateView):
    model = Issue
    form_class = IssueForm
    url_prefix = "issues:issue"
    template_name = "issues/issue_form.html"

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "user": self.request.user}

    def get_success_url(self):
        return self.object.get_absolute_url()


class IssueDeleteView(OpsDeleteView):
    model = Issue
    url_prefix = "issues:issue"


def _issue_for(request, pk):
    return get_object_or_404(
        Issue.objects.for_user(request.user).select_related(
            "project", "category__issue_type", "show__venue", "reported_by", "assigned_to", "resolved_by"
        ),
        pk=pk,
    )


@login_required
@permission_required("issues.view_issue", raise_exception=True)
def issue_detail(request, pk):
    issue = _issue_for(request, pk)
    occurrences = issue.occurrences.select_related("recorded_by")
    user = request.user
    return render(
        request,
        "issues/issue_detail.html",
        {
            "issue": issue,
            "page_title": issue.display_title,
            "occurrences": occurrences[:200],
            "occurrence_count": occurrences.count(),
            "with_visitor_data": occurrences.exclude(
                visitor_name="", visitor_email="", visitor_phone="", booking_reference=""
            ).count(),
            "can_see_pii": user.has_perm("issues.view_visitor_pii"),
            "occurrence_form": OccurrenceForm() if user.has_perm("issues.add_issueoccurrence") else None,
            "status_form": IssueStatusForm(instance=issue) if user.has_perm("issues.change_issue") else None,
        },
    )


@require_POST
@login_required
@permission_required("issues.add_issueoccurrence", raise_exception=True)
def occurrence_add(request, pk):
    issue = _issue_for(request, pk)
    form = OccurrenceForm(request.POST)
    if form.is_valid():
        count = form.cleaned_data["count"]
        if count == 1:
            occ = form.save(commit=False)
            occ.issue, occ.recorded_by = issue, request.user
            occ.save()
        else:
            IssueOccurrence.objects.bulk_create(
                [IssueOccurrence(issue=issue, recorded_by=request.user) for _i in range(count)]
            )
        if not issue.is_open:
            issue.status = Issue.Status.OPEN
            issue.save(update_fields=["status", "updated_at"])
            messages.warning(request, _("The issue was reopened because it happened again."))
        total = issue.occurrences.count()
        messages.success(
            request, _("%(count)s occurrence(s) added. Total: %(total)s.") % {"count": count, "total": total}
        )
    else:
        messages.error(request, _("Please check the visitor details: %(e)s") % {"e": form.errors.as_text()})
    return redirect(f"{issue.get_absolute_url()}#occurrences")


@require_POST
@login_required
@permission_required("issues.add_issueoccurrence", raise_exception=True)
def occurrence_quick_add(request, pk):
    """The big “+1” button — one more anonymous occurrence."""
    issue = _issue_for(request, pk)
    IssueOccurrence.objects.create(issue=issue, recorded_by=request.user)
    total = issue.occurrences.count()
    if request.htmx:
        return render(request, "issues/_occurrence_counter.html", {"issue": issue, "occurrence_count": total})
    messages.success(request, _("Occurrence added. Total: %(total)s.") % {"total": total})
    return redirect(issue.get_absolute_url())


@require_POST
@login_required
@permission_required("issues.delete_issueoccurrence", raise_exception=True)
def occurrence_delete(request, pk, occ_pk):
    issue = _issue_for(request, pk)
    get_object_or_404(IssueOccurrence, pk=occ_pk, issue=issue).delete()
    messages.success(request, _("Occurrence removed."))
    return redirect(f"{issue.get_absolute_url()}#occurrences")


@require_POST
@login_required
@permission_required("issues.change_issue", raise_exception=True)
def issue_update_status(request, pk):
    issue = _issue_for(request, pk)
    old_status = issue.status
    form = IssueStatusForm(request.POST, instance=issue)
    if form.is_valid():
        issue = form.save(commit=False)
        if issue.status in (Issue.Status.RESOLVED, Issue.Status.CLOSED) and old_status not in (
            Issue.Status.RESOLVED,
            Issue.Status.CLOSED,
        ):
            issue.resolved_at, issue.resolved_by = timezone.now(), request.user
        elif issue.status in (Issue.Status.OPEN, Issue.Status.IN_PROGRESS):
            issue.resolved_at = issue.resolved_by = None
        issue.save()
        if issue.assigned_to_id and "assigned_to" in form.changed_data:
            notify(
                [issue.assigned_to],
                title=lambda: _("An issue was assigned to you"),
                body=lambda: f"{issue.display_title} — {issue.project}",
                url=issue.get_absolute_url(),
                icon="person-check",
                exclude=request.user,
            )
        messages.success(request, _("Issue updated."))
    else:
        messages.error(request, form.errors.as_text())
    return redirect(issue.get_absolute_url())


@login_required
def category_hint(request):
    """HTMX: suggested solution + default priority for the selected category."""
    category = IssueCategory.objects.filter(pk=request.GET.get("category") or 0).first()
    return render(request, "issues/_category_hint.html", {"category": category})


@login_required
def show_select(request):
    project_id = request.GET.get("project")
    shows = Show.objects.none()
    if project_id and project_id.isdigit():
        project = Project.objects.for_user(request.user).filter(pk=project_id).first()
        if project:
            shows = project.shows.filter(date=timezone.localdate(), is_cancelled=False).select_related(
                "venue"
            )
    return render(request, "issues/_show_field.html", {"shows": shows})


# --------------------------------------------------------------------------- setup


class IssueTypeListView(OpsListView):
    model = IssueType
    filterset_fields = []
    url_prefix = "issues:type"
    columns = [
        Column("name", gettext_lazy("Name")),
        Column("code", gettext_lazy("Code")),
        Column("color", gettext_lazy("Color"), kind="color"),
        Column("category_count", gettext_lazy("Categories"), kind="number"),
    ]

    def get_queryset(self):
        return super().get_queryset().annotate(category_count=Count("categories"))


class IssueTypeCreateView(OpsCreateView):
    model = IssueType
    form_class = IssueTypeForm
    url_prefix = "issues:type"


class IssueTypeUpdateView(OpsUpdateView):
    model = IssueType
    form_class = IssueTypeForm
    url_prefix = "issues:type"


class IssueTypeDeleteView(OpsDeleteView):
    model = IssueType
    url_prefix = "issues:type"


class IssueCategoryFilter(django_filters.FilterSet):
    q = django_filters.CharFilter(method="search", label=gettext_lazy("Search"))
    issue_type = django_filters.ModelChoiceFilter(
        queryset=IssueType.objects.all(), label=gettext_lazy("Issue type")
    )
    is_active = django_filters.BooleanFilter(label=gettext_lazy("Active"))

    class Meta:
        model = IssueCategory
        fields = ["q", "issue_type", "is_active"]

    def search(self, qs, name, value):
        return qs.filter(Q(name_ar__icontains=value) | Q(name_en__icontains=value))


class IssueCategoryListView(OpsListView):
    model = IssueCategory
    filterset_class = IssueCategoryFilter
    url_prefix = "issues:category"
    template_name = "issues/category_list.html"
    columns = [
        Column("name", gettext_lazy("Name")),
        Column("issue_type", gettext_lazy("Issue type")),
        Column("get_default_severity_display", gettext_lazy("Default priority"), kind="badge"),
        Column("issue_count", gettext_lazy("Issues"), kind="number"),
        Column("is_active", gettext_lazy("Active"), kind="bool"),
    ]

    def get_queryset(self):
        return super().get_queryset().select_related("issue_type").annotate(issue_count=Count("issues"))


class IssueCategoryCreateView(OpsCreateView):
    model = IssueCategory
    form_class = IssueCategoryForm
    url_prefix = "issues:category"


class IssueCategoryUpdateView(OpsUpdateView):
    model = IssueCategory
    form_class = IssueCategoryForm
    url_prefix = "issues:category"


class IssueCategoryDeleteView(OpsDeleteView):
    model = IssueCategory
    url_prefix = "issues:category"
