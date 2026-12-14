from django import forms
from django.contrib.auth.forms import (
    AuthenticationForm,
    PasswordChangeForm,
    PasswordResetForm,
    SetPasswordForm,
)
from django.contrib.auth.models import Group
from django.contrib.auth.password_validation import validate_password
from django.utils.translation import gettext_lazy as _

from apps.core.forms import BootstrapFormMixin

from .models import RoleProfile, User, role_name


class RoleChoiceField(forms.ModelMultipleChoiceField):
    widget = forms.CheckboxSelectMultiple

    def label_from_instance(self, obj):
        return role_name(obj)


class LoginForm(BootstrapFormMixin, AuthenticationForm):
    remember_me = forms.BooleanField(label=_("Remember me"), required=False, initial=True)

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].widget.attrs.update(autofocus=True, autocomplete="username")
        self.fields["password"].widget.attrs.update(autocomplete="current-password")


class OpsPasswordChangeForm(BootstrapFormMixin, PasswordChangeForm):
    pass


class OpsPasswordResetForm(BootstrapFormMixin, PasswordResetForm):
    pass


class OpsSetPasswordForm(BootstrapFormMixin, SetPasswordForm):
    pass


class ProfileForm(BootstrapFormMixin, forms.ModelForm):
    class Meta:
        model = User
        fields = [
            "first_name",
            "last_name",
            "email",
            "phone",
            "job_title",
            "avatar",
            "preferred_language",
            "preferred_theme",
        ]


class UserForm(BootstrapFormMixin, forms.ModelForm):
    groups = RoleChoiceField(
        queryset=Group.objects.select_related("profile").order_by("name"), required=False, label=_("Roles")
    )
    password1 = forms.CharField(
        label=_("Password"),
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        required=False,
    )
    password2 = forms.CharField(
        label=_("Confirm password"),
        widget=forms.PasswordInput(attrs={"autocomplete": "new-password"}),
        required=False,
    )

    class Meta:
        model = User
        fields = [
            "username",
            "first_name",
            "last_name",
            "email",
            "phone",
            "job_title",
            "preferred_language",
            "is_active",
            "is_superuser",
            "groups",
        ]

    def __init__(self, *args, request_user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.request_user = request_user
        self.is_new = self.instance.pk is None
        if self.is_new:
            self.fields["password1"].required = True
            self.fields["password2"].required = True
        else:
            del self.fields["password1"], self.fields["password2"]
        if not (request_user and request_user.is_superuser):
            del self.fields["is_superuser"]

    def clean(self):
        cleaned = super().clean()
        if self.is_new:
            p1, p2 = cleaned.get("password1"), cleaned.get("password2")
            if p1 and p2 and p1 != p2:
                self.add_error("password2", _("The two passwords do not match."))
            elif p1:
                try:
                    validate_password(p1, self.instance)
                except forms.ValidationError as exc:
                    self.add_error("password1", exc)
        return cleaned

    def save(self, commit=True):
        user = super().save(commit=False)
        if self.is_new:
            user.set_password(self.cleaned_data["password1"])
        if commit:
            user.save()
            self.save_m2m()
        return user


class AdminSetPasswordForm(BootstrapFormMixin, SetPasswordForm):
    pass


class RoleForm(BootstrapFormMixin, forms.ModelForm):
    name_en = forms.CharField(label=_("name (English)"), max_length=150, required=False)
    description = forms.CharField(
        label=_("description"), widget=forms.Textarea(attrs={"rows": 3}), required=False
    )
    color = forms.CharField(
        label=_("color"), widget=forms.TextInput(attrs={"type": "color"}), initial="#6d4aff"
    )

    class Meta:
        model = Group
        fields = ["name"]
        labels = {"name": _("name (Arabic)")}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        profile = getattr(self.instance, "profile", None) if self.instance.pk else None
        if profile:
            self.fields["name_en"].initial = profile.name_en
            self.fields["description"].initial = profile.description
            self.fields["color"].initial = profile.color

    def save(self, commit=True):
        group = super().save(commit=commit)
        if commit:
            RoleProfile.objects.update_or_create(
                group=group,
                defaults={
                    "name_en": self.cleaned_data["name_en"],
                    "description": self.cleaned_data["description"],
                    "color": self.cleaned_data["color"] or "#6d4aff",
                },
            )
        return group
