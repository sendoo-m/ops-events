from django import forms
from django.utils import timezone
from django.utils.translation import gettext_lazy as _

from apps.catalog.models import Project, Show
from apps.core.forms import BootstrapFormMixin, DateInput

from .models import AttendanceReport


class AttendanceReportForm(BootstrapFormMixin, forms.ModelForm):
    """Used both by the project team (create only) and by operations managers (edit)."""

    class Meta:
        model = AttendanceReport
        fields = ["project", "date", "show", "bookings_total", "checked_in_total", "notes"]
        widgets = {
            "date": DateInput(),
            "notes": forms.Textarea(attrs={"rows": 2}),
            "bookings_total": forms.NumberInput(attrs={"inputmode": "numeric", "min": 0}),
            "checked_in_total": forms.NumberInput(attrs={"inputmode": "numeric", "min": 0}),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.user = user
        projects = Project.objects.for_user(user).exclude(status=Project.Status.CANCELLED)
        self.fields["project"].queryset = projects.select_related("category").order_by("name_ar")
        self.fields["show"].required = False
        self.fields["show"].queryset = Show.objects.none()
        project_id = self.data.get("project") or self.initial.get("project") or self.instance.project_id
        date = self.data.get("date") or self.initial.get("date") or self.instance.date
        if project_id:
            shows = Show.objects.filter(project_id=project_id, is_cancelled=False)
            if date:
                shows = shows.filter(date=date)
            self.fields["show"].queryset = shows.select_related("venue")
        if projects.count() == 1 and not self.instance.pk:
            self.fields["project"].initial = projects.first().pk

    def clean_date(self):
        date = self.cleaned_data["date"]
        if date > timezone.localdate():
            raise forms.ValidationError(_("You cannot record numbers for a future date."))
        return date

    def clean(self):
        cleaned = super().clean()
        project, date, show = cleaned.get("project"), cleaned.get("date"), cleaned.get("show")
        bookings, checked_in = cleaned.get("bookings_total"), cleaned.get("checked_in_total")

        if bookings is not None and checked_in is not None and checked_in > bookings:
            self.add_error(
                "checked_in_total",
                _("Check-ins (%(c)s) cannot exceed bookings (%(b)s). All bookings are online only.")
                % {"c": checked_in, "b": bookings},
            )

        if project and date:
            if not (project.start_date <= date <= project.end_date):
                self.add_error(
                    "date",
                    _("The project runs from %(start)s to %(end)s.")
                    % {"start": project.start_date, "end": project.end_date},
                )
            shows_today = project.shows.filter(date=date, is_cancelled=False)
            if show:
                if show.project_id != project.id or show.date != date:
                    self.add_error("show", _("This show does not belong to the selected project and date."))
            elif shows_today.exists():
                self.add_error(
                    "show",
                    _("This project has shows on this date. Record the numbers for each show separately."),
                )

            duplicates = AttendanceReport.objects.filter(project=project, date=date, show=show)
            if self.instance.pk:
                duplicates = duplicates.exclude(pk=self.instance.pk)
            if duplicates.exists():
                raise forms.ValidationError(
                    _("Numbers for this show were already submitted.")
                    if show
                    else _("Numbers for this project and date were already submitted.")
                )
        return cleaned
