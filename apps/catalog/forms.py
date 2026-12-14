from django import forms
from django.contrib.auth import get_user_model

from apps.core.forms import BootstrapFormMixin, DateInput, TimeInput

from .models import Category, Project, ProjectMember, Season, Show, Venue


class SeasonForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Season
        fields = ["name_ar", "name_en", "start_date", "end_date", "is_active", "logo"]
        widgets = {"start_date": DateInput(), "end_date": DateInput()}


class CategoryForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Category
        fields = ["name_ar", "name_en", "code", "icon", "color", "has_shows", "order", "is_active"]
        widgets = {"color": forms.TextInput(attrs={"type": "color"})}


class ProjectForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Project
        fields = [
            "season",
            "category",
            "name_ar",
            "name_en",
            "location_ar",
            "location_en",
            "start_date",
            "end_date",
            "status",
            "managers_count",
            "supervisors_count",
            "organizers_count",
            "scanners_count",
            "gates_open_time",
            "gates_close_time",
            "staff_in_time",
            "staff_out_time",
            "notes",
        ]
        widgets = {
            "start_date": DateInput(),
            "end_date": DateInput(),
            "gates_open_time": TimeInput(),
            "gates_close_time": TimeInput(),
            "staff_in_time": TimeInput(),
            "staff_out_time": TimeInput(),
            "notes": forms.Textarea(attrs={"rows": 3}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["season"].queryset = Season.objects.order_by("-is_active", "-start_date")
        self.fields["category"].queryset = Category.objects.filter(is_active=True)


class MemberForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = ProjectMember
        fields = ["user", "role"]

    def __init__(self, *args, project=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.project = project
        existing = project.members.values_list("user_id", flat=True) if project else []
        self.fields["user"].queryset = (
            get_user_model().objects.filter(is_active=True).exclude(pk__in=existing)
        )

    def save(self, commit=True):
        self.instance.project = self.project
        return super().save(commit)


class VenueForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Venue
        fields = ["name_ar", "name_en", "capacity", "is_active"]


class ShowForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = Show
        fields = [
            "title_ar",
            "title_en",
            "venue",
            "category",
            "date",
            "start_time",
            "end_time",
            "is_cancelled",
        ]
        widgets = {"date": DateInput(), "start_time": TimeInput(), "end_time": TimeInput()}

    def __init__(self, *args, project=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.project = project or getattr(self.instance, "project", None)
        if self.project:
            self.instance.project = self.project
            self.fields["venue"].queryset = self.project.venues.filter(is_active=True)
        self.fields["category"].queryset = Category.objects.filter(is_active=True, has_shows=True)
