from django import forms
from django.contrib.auth import get_user_model
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.catalog.models import Project, Show
from apps.core.forms import BootstrapFormMixin, DateTimeInput

from .models import Issue, IssueCategory, IssueOccurrence, IssueType


class CategoryChoiceField(forms.ModelChoiceField):
    def label_from_instance(self, obj):
        return f"{obj.issue_type.name} › {obj.name}"


class IssueForm(BootstrapFormMixin, forms.ModelForm):
    category = CategoryChoiceField(
        queryset=IssueCategory.objects.filter(is_active=True).select_related("issue_type"),
        label=_("category"),
    )
    affected_count = forms.IntegerField(
        label=_("number of affected visitors"),
        min_value=1,
        max_value=5000,
        initial=1,
        help_text=_("Each visitor is recorded as a separate occurrence."),
    )
    visitor_name = forms.CharField(label=_("visitor name"), max_length=150, required=False)
    visitor_email = forms.EmailField(label=_("visitor email"), required=False)
    visitor_phone = forms.CharField(
        label=_("visitor mobile"),
        max_length=20,
        required=False,
        widget=forms.TextInput(attrs={"inputmode": "tel"}),
    )
    booking_reference = forms.CharField(label=_("booking / ticket number"), max_length=60, required=False)

    class Meta:
        model = Issue
        fields = [
            "project",
            "show",
            "category",
            "title",
            "description",
            "severity",
            "occurred_at",
            "attachment",
        ]
        widgets = {"occurred_at": DateTimeInput(), "description": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        projects = Project.objects.for_user(user).exclude(status=Project.Status.CANCELLED).order_by("name_ar")
        self.fields["project"].queryset = projects
        if projects.count() == 1:
            self.fields["project"].initial = projects.first().pk
        self.fields["show"].required = False
        project_id = self.data.get("project") or self.initial.get("project")
        today = timezone.localdate()
        self.fields["show"].queryset = (
            Show.objects.filter(project_id=project_id, date=today, is_cancelled=False).select_related("venue")
            if project_id
            else Show.objects.none()
        )
        self.fields["title"].required = False
        self.fields["severity"].required = False
        self.fields["occurred_at"].initial = timezone.localtime().replace(second=0, microsecond=0)
        if self.instance.pk:  # editing: occurrences are managed on the detail page
            for name in (
                "affected_count",
                "visitor_name",
                "visitor_email",
                "visitor_phone",
                "booking_reference",
            ):
                del self.fields[name]

    def clean(self):
        cleaned = super().clean()
        show, project = cleaned.get("show"), cleaned.get("project")
        if show and project and show.project_id != project.id:
            self.add_error("show", _("This show does not belong to the selected project."))
        if not cleaned.get("severity") and cleaned.get("category"):
            cleaned["severity"] = cleaned["category"].default_severity
        if self.instance.pk is None and cleaned.get("affected_count", 1) > 1:
            visitor = [
                cleaned.get(k)
                for k in ("visitor_name", "visitor_email", "visitor_phone", "booking_reference")
            ]
            if any(visitor):
                self.add_error(
                    "affected_count",
                    _(
                        "Visitor details can be attached to one visitor at a time. Set the count to 1 or clear them."
                    ),
                )
        return cleaned

    def visitor_data(self):
        return {
            k: self.cleaned_data.get(k, "")
            for k in ("visitor_name", "visitor_email", "visitor_phone", "booking_reference")
        }


class OccurrenceForm(BootstrapFormMixin, forms.ModelForm):
    count = forms.IntegerField(
        label=_("how many visitors"),
        min_value=1,
        max_value=5000,
        initial=1,
        help_text=_("Leave 1 to record visitor details."),
    )

    class Meta:
        model = IssueOccurrence
        fields = ["visitor_name", "visitor_email", "visitor_phone", "booking_reference", "notes"]
        widgets = {"visitor_phone": forms.TextInput(attrs={"inputmode": "tel"})}

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("count", 1) > 1 and any(
            cleaned.get(k) for k in ("visitor_name", "visitor_email", "visitor_phone", "booking_reference")
        ):
            self.add_error("count", _("Visitor details can be attached to one visitor at a time."))
        return cleaned


class IssueStatusForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Issue
        fields = ["status", "severity", "assigned_to", "resolution"]
        widgets = {"resolution": forms.Textarea(attrs={"rows": 3})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["assigned_to"].queryset = get_user_model().objects.filter(is_active=True)

    def clean(self):
        cleaned = super().clean()
        if cleaned.get("status") in (Issue.Status.RESOLVED, Issue.Status.CLOSED) and not cleaned.get(
            "resolution"
        ):
            self.add_error("resolution", _("Describe how the issue was solved."))
        return cleaned


class IssueTypeForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = IssueType
        fields = ["name_ar", "name_en", "code", "icon", "color", "order"]
        widgets = {"color": forms.TextInput(attrs={"type": "color"})}


class IssueCategoryForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = IssueCategory
        fields = [
            "issue_type",
            "name_ar",
            "name_en",
            "default_severity",
            "suggested_solution_ar",
            "suggested_solution_en",
            "order",
            "is_active",
        ]
        widgets = {
            "suggested_solution_ar": forms.Textarea(attrs={"rows": 3}),
            "suggested_solution_en": forms.Textarea(attrs={"rows": 3}),
        }
