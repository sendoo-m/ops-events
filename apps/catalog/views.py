import django_filters
from django.contrib import messages
from django.contrib.auth.decorators import login_required, permission_required
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST

from apps.core.crud import Column, OpsCreateView, OpsDeleteView, OpsDetailView, OpsListView, OpsUpdateView

from .forms import CategoryForm, MemberForm, ProjectForm, SeasonForm, ShowForm, VenueForm
from .models import Category, Project, ProjectMember, Season, Show, Venue

# --------------------------------------------------------------------------- seasons


class SeasonFilter(django_filters.FilterSet):
    q = django_filters.CharFilter(method="search", label=gettext_lazy("Search"))
    is_active = django_filters.BooleanFilter(label=gettext_lazy("Active"))

    class Meta:
        model = Season
        fields = ["q", "is_active"]

    def search(self, qs, name, value):
        return qs.filter(Q(name_ar__icontains=value) | Q(name_en__icontains=value))


class SeasonListView(OpsListView):
    model = Season
    filterset_class = SeasonFilter
    url_prefix = "catalog:season"
    columns = [
        Column("name", gettext_lazy("Name"), link=True),
        Column("start_date", gettext_lazy("Start"), kind="date"),
        Column("end_date", gettext_lazy("End"), kind="date"),
        Column("project_count", gettext_lazy("Projects"), kind="number"),
        Column("is_active", gettext_lazy("Active"), kind="bool"),
    ]

    def get_queryset(self):
        return super().get_queryset().annotate(project_count=Count("projects"))


class SeasonCreateView(OpsCreateView):
    model = Season
    form_class = SeasonForm
    url_prefix = "catalog:season"


class SeasonUpdateView(OpsUpdateView):
    model = Season
    form_class = SeasonForm
    url_prefix = "catalog:season"


class SeasonDeleteView(OpsDeleteView):
    model = Season
    url_prefix = "catalog:season"


# --------------------------------------------------------------------------- categories


class CategoryListView(OpsListView):
    model = Category
    filterset_fields = ["is_active", "has_shows"]
    url_prefix = "catalog:category"
    template_name = "catalog/category_list.html"
    partial_template_name = "catalog/_category_table.html"

    def get_queryset(self):
        return super().get_queryset().annotate(project_count=Count("projects"))


class CategoryCreateView(OpsCreateView):
    model = Category
    form_class = CategoryForm
    url_prefix = "catalog:category"


class CategoryUpdateView(OpsUpdateView):
    model = Category
    form_class = CategoryForm
    url_prefix = "catalog:category"


class CategoryDeleteView(OpsDeleteView):
    model = Category
    url_prefix = "catalog:category"


# --------------------------------------------------------------------------- projects


class ProjectFilter(django_filters.FilterSet):
    q = django_filters.CharFilter(method="search", label=gettext_lazy("Search"))
    season = django_filters.ModelChoiceFilter(queryset=Season.objects.all(), label=gettext_lazy("Season"))
    category = django_filters.ModelChoiceFilter(
        queryset=Category.objects.filter(is_active=True), label=gettext_lazy("Category")
    )
    status = django_filters.ChoiceFilter(choices=Project.Status.choices, label=gettext_lazy("Status"))

    class Meta:
        model = Project
        fields = ["q", "season", "category", "status"]

    def search(self, qs, name, value):
        return qs.filter(
            Q(name_ar__icontains=value)
            | Q(name_en__icontains=value)
            | Q(location_ar__icontains=value)
            | Q(location_en__icontains=value)
        )


class ProjectListView(OpsListView):
    model = Project
    filterset_class = ProjectFilter
    url_prefix = "catalog:project"
    template_name = "catalog/project_list.html"
    partial_template_name = "catalog/_project_cards.html"
    search_placeholder = gettext_lazy("Project name or location")

    def get_paginate_by(self, queryset):
        return 12

    def get_queryset(self):
        return (
            super()
            .get_queryset()
            .select_related("season", "category")
            .prefetch_related("members__user")
            .order_by("status", "-start_date")
        )


class ProjectCreateView(OpsCreateView):
    model = Project
    form_class = ProjectForm
    url_prefix = "catalog:project"
    template_name = "catalog/project_form.html"

    def get_success_url(self):
        return self.object.get_absolute_url()


class ProjectUpdateView(OpsUpdateView):
    model = Project
    form_class = ProjectForm
    url_prefix = "catalog:project"
    template_name = "catalog/project_form.html"

    def get_success_url(self):
        return self.object.get_absolute_url()


class ProjectDeleteView(OpsDeleteView):
    model = Project
    url_prefix = "catalog:project"


class ProjectDetailView(OpsDetailView):
    model = Project
    url_prefix = "catalog:project"
    template_name = "catalog/project_detail.html"

    def get_queryset(self):
        return super().get_queryset().select_related("season", "category")

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        project = self.object
        user = self.request.user
        today = timezone.localdate()
        ctx.update(
            page_title=project.name,
            members=project.members.select_related("user"),
            venues=project.venues.annotate(show_count=Count("shows")),
            upcoming_shows=project.shows.select_related("venue", "category").filter(date__gte=today)[:20],
            member_form=MemberForm(project=project) if user.has_perm("catalog.add_projectmember") else None,
            venue_form=VenueForm() if user.has_perm("catalog.add_venue") else None,
            can_manage_shows=user.has_perm("catalog.add_show"),
            tab=self.request.GET.get("tab", "overview"),
        )
        return ctx


def _project_for(request, pk):
    return get_object_or_404(Project.objects.for_user(request.user), pk=pk)


@require_POST
@login_required
@permission_required("catalog.add_projectmember", raise_exception=True)
def member_add(request, pk):
    project = _project_for(request, pk)
    form = MemberForm(request.POST, project=project)
    if form.is_valid():
        member = form.save()
        messages.success(request, _("%(user)s was added to the team.") % {"user": member.user})
    else:
        messages.error(request, _("Could not add the member: %(errors)s") % {"errors": form.errors.as_text()})
    return redirect(f"{project.get_absolute_url()}?tab=team")


@require_POST
@login_required
@permission_required("catalog.delete_projectmember", raise_exception=True)
def member_remove(request, pk, member_pk):
    project = _project_for(request, pk)
    member = get_object_or_404(ProjectMember, pk=member_pk, project=project)
    member.delete()
    messages.success(request, _("%(user)s was removed from the team.") % {"user": member.user})
    return redirect(f"{project.get_absolute_url()}?tab=team")


@require_POST
@login_required
@permission_required("catalog.add_venue", raise_exception=True)
def venue_add(request, pk):
    project = _project_for(request, pk)
    form = VenueForm(request.POST)
    if form.is_valid():
        venue = form.save(commit=False)
        venue.project = project
        venue.save()
        messages.success(request, _("Venue “%(venue)s” added.") % {"venue": venue})
    else:
        messages.error(request, _("Could not add the venue: %(errors)s") % {"errors": form.errors.as_text()})
    return redirect(f"{project.get_absolute_url()}?tab=venues")


@login_required
@permission_required("catalog.change_venue", raise_exception=True)
def venue_edit(request, pk, venue_pk):
    project = _project_for(request, pk)
    venue = get_object_or_404(Venue, pk=venue_pk, project=project)
    form = VenueForm(request.POST or None, instance=venue)
    if request.method == "POST":
        if request.POST.get("delete") and request.user.has_perm("catalog.delete_venue"):
            if venue.shows.exists():
                messages.error(request, _("This venue has shows. Deactivate it instead of deleting."))
            else:
                venue.delete()
                messages.success(request, _("Venue deleted."))
            return redirect(f"{project.get_absolute_url()}?tab=venues")
        if form.is_valid():
            form.save()
            messages.success(request, _("Changes saved."))
            return redirect(f"{project.get_absolute_url()}?tab=venues")
    return render(
        request,
        "core/crud/form.html",
        {
            "form": form,
            "page_title": _("Edit venue — %(venue)s") % {"venue": venue},
            "list_url": f"{project.get_absolute_url()}?tab=venues",
        },
    )


# --------------------------------------------------------------------------- shows


class ShowFilter(django_filters.FilterSet):
    date_from = django_filters.DateFilter(field_name="date", lookup_expr="gte", label=gettext_lazy("From"))
    date_to = django_filters.DateFilter(field_name="date", lookup_expr="lte", label=gettext_lazy("To"))
    venue = django_filters.ModelChoiceFilter(queryset=Venue.objects.all(), label=gettext_lazy("Venue"))

    class Meta:
        model = Show
        fields = ["date_from", "date_to", "venue"]


class ProjectShowMixin:
    """Shows are always handled inside their project."""

    url_prefix = "catalog:show"

    def dispatch(self, request, *args, **kwargs):
        if request.user.is_authenticated:
            self.project = _project_for(request, kwargs["project_pk"])
        return super().dispatch(request, *args, **kwargs)

    def get_queryset(self):
        return Show.objects.filter(project=self.project).select_related("venue", "category")

    def url_for(self, action, obj=None):
        if action in ("list", "create"):
            return reverse(f"catalog:show_{action}", args=[self.project.pk])
        return reverse(f"catalog:show_{action}", args=[self.project.pk, obj.pk])

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "project": self.project}

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["project"] = self.project
        return ctx


class ShowListView(ProjectShowMixin, OpsListView):
    model = Show
    filterset_class = ShowFilter
    template_name = "catalog/show_list.html"
    partial_template_name = "catalog/_show_table.html"

    def get_filterset(self, filterset_class):
        fs = super().get_filterset(filterset_class)
        fs.filters["venue"].queryset = self.project.venues.all()
        return fs

    def get_page_title(self):
        return _("Shows — %(project)s") % {"project": self.project}


class ShowCreateView(ProjectShowMixin, OpsCreateView):
    model = Show
    form_class = ShowForm

    def get_initial(self):
        return {"date": self.request.GET.get("date") or timezone.localdate()}


class ShowUpdateView(ProjectShowMixin, OpsUpdateView):
    model = Show
    form_class = ShowForm


class ShowDeleteView(ProjectShowMixin, OpsDeleteView):
    model = Show

    def get_form_kwargs(self):  # DeleteView's form takes no project
        kwargs = super(ProjectShowMixin, self).get_form_kwargs()
        return kwargs
