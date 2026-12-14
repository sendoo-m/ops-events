import django_filters
from auditlog.models import LogEntry
from django.contrib import messages
from django.contrib.auth import update_session_auth_hash
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required, permission_required
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.contrib.auth.models import Group, Permission
from django.core.exceptions import PermissionDenied
from django.db.models import Count, Q
from django.http import HttpResponse, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse, reverse_lazy
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy
from django.views.decorators.http import require_POST
from django.views.generic import ListView

from apps.core.crud import Column, OpsCreateView, OpsDeleteView, OpsListView, OpsUpdateView

from .forms import (
    AdminSetPasswordForm,
    LoginForm,
    OpsPasswordChangeForm,
    OpsPasswordResetForm,
    OpsSetPasswordForm,
    ProfileForm,
    RoleForm,
    UserForm,
)
from .matrix import build_matrix
from .models import User, role_name

# --------------------------------------------------------------------------- auth


class LoginView(auth_views.LoginView):
    template_name = "accounts/login.html"
    authentication_form = LoginForm
    redirect_authenticated_user = True

    def form_valid(self, form):
        response = super().form_valid(form)
        if not form.cleaned_data.get("remember_me"):
            self.request.session.set_expiry(0)  # until the browser closes
        user = form.get_user()
        response.set_cookie("ops_lang", user.preferred_language, max_age=60 * 60 * 24 * 365, samesite="Lax")
        messages.success(self.request, _("Welcome back, %(name)s!") % {"name": user.first_name or user})
        return response


class LogoutView(auth_views.LogoutView):
    pass


class PasswordResetView(auth_views.PasswordResetView):
    template_name = "accounts/password_reset.html"
    form_class = OpsPasswordResetForm
    email_template_name = "accounts/email/password_reset.txt"
    subject_template_name = "accounts/email/password_reset_subject.txt"
    success_url = reverse_lazy("accounts:password_reset_done")


class PasswordResetDoneView(auth_views.PasswordResetDoneView):
    template_name = "accounts/password_reset_done.html"


class PasswordResetConfirmView(auth_views.PasswordResetConfirmView):
    template_name = "accounts/password_reset_confirm.html"
    form_class = OpsSetPasswordForm
    success_url = reverse_lazy("accounts:login")

    def form_valid(self, form):
        messages.success(self.request, _("Your password was set. You can sign in now."))
        return super().form_valid(form)


class PasswordChangeView(auth_views.PasswordChangeView):
    template_name = "accounts/password_change.html"
    form_class = OpsPasswordChangeForm
    success_url = reverse_lazy("accounts:profile")

    def form_valid(self, form):
        messages.success(self.request, _("Your password was changed."))
        return super().form_valid(form)


@login_required
def profile(request):
    form = ProfileForm(request.POST or None, request.FILES or None, instance=request.user)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, _("Profile updated."))
        response = redirect("accounts:profile")
        response.set_cookie("ops_lang", request.user.preferred_language, max_age=60 * 60 * 24 * 365)
        response.set_cookie("ops_theme", request.user.preferred_theme, max_age=60 * 60 * 24 * 365)
        return response
    return render(request, "accounts/profile.html", {"form": form, "page_title": _("My profile")})


# --------------------------------------------------------------------------- users


class UserFilter(django_filters.FilterSet):
    q = django_filters.CharFilter(method="search", label=gettext_lazy("Search"))
    groups = django_filters.ModelChoiceFilter(
        queryset=Group.objects.order_by("name"), label=gettext_lazy("Role")
    )
    is_active = django_filters.BooleanFilter(label=gettext_lazy("Active"))

    class Meta:
        model = User
        fields = ["q", "groups", "is_active"]

    def search(self, qs, name, value):
        return qs.filter(
            Q(username__icontains=value)
            | Q(first_name__icontains=value)
            | Q(last_name__icontains=value)
            | Q(email__icontains=value)
            | Q(phone__icontains=value)
        )


class NonSuperuserGuardMixin:
    """Only superusers may change superuser accounts."""

    def get_object(self, queryset=None):
        obj = super().get_object(queryset)
        if obj.is_superuser and not self.request.user.is_superuser:
            raise PermissionDenied
        return obj


class UserListView(OpsListView):
    model = User
    filterset_class = UserFilter
    url_prefix = "accounts:user"
    template_name = "accounts/user_list.html"
    partial_template_name = "accounts/_user_table.html"
    search_placeholder = gettext_lazy("Name, username, email or mobile")

    def get_queryset(self):
        return super().get_queryset().prefetch_related("groups__profile").order_by("first_name", "username")


class UserCreateView(OpsCreateView):
    model = User
    form_class = UserForm
    url_prefix = "accounts:user"

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "request_user": self.request.user}


class UserUpdateView(NonSuperuserGuardMixin, OpsUpdateView):
    model = User
    form_class = UserForm
    url_prefix = "accounts:user"

    def get_form_kwargs(self):
        return {**super().get_form_kwargs(), "request_user": self.request.user}


class UserDeleteView(NonSuperuserGuardMixin, OpsDeleteView):
    model = User
    url_prefix = "accounts:user"

    def form_valid(self, form):
        if self.get_object().pk == self.request.user.pk:
            messages.error(self.request, _("You cannot delete your own account."))
            return redirect(self.get_success_url())
        return super().form_valid(form)


@login_required
@permission_required("accounts.change_user", raise_exception=True)
def user_set_password(request, pk):
    user = get_object_or_404(User, pk=pk)
    if user.is_superuser and not request.user.is_superuser:
        raise PermissionDenied
    form = AdminSetPasswordForm(user, request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        if user == request.user:
            update_session_auth_hash(request, user)
        messages.success(request, _("Password updated for %(user)s.") % {"user": user})
        return redirect("accounts:user_list")
    return render(
        request,
        "core/crud/form.html",
        {
            "form": form,
            "page_title": _("Set password — %(user)s") % {"user": user},
            "list_url": reverse("accounts:user_list"),
        },
    )


@require_POST
@login_required
@permission_required("accounts.change_user", raise_exception=True)
def user_toggle_active(request, pk):
    user = get_object_or_404(User, pk=pk)
    if user == request.user or (user.is_superuser and not request.user.is_superuser):
        raise PermissionDenied
    user.is_active = not user.is_active
    user.save(update_fields=["is_active"])
    if user.is_active:
        messages.success(request, _("%(user)s was activated.") % {"user": user})
    else:
        messages.warning(request, _("%(user)s was deactivated.") % {"user": user})
    return redirect(request.POST.get("next") or "accounts:user_list")


# --------------------------------------------------------------------------- roles


class RoleListView(LoginRequiredMixin, PermissionRequiredMixin, ListView):
    permission_required = "auth.view_group"
    template_name = "accounts/role_list.html"

    def get_queryset(self):
        return (
            Group.objects.select_related("profile")
            .annotate(members=Count("user", distinct=True), perms=Count("permissions", distinct=True))
            .order_by("name")
        )

    def get_context_data(self, **kwargs):
        return super().get_context_data(page_title=_("Roles & permissions"), **kwargs)


class RoleCreateView(OpsCreateView):
    model = Group
    form_class = RoleForm
    url_prefix = "accounts:role"
    page_title = gettext_lazy("Add role")


class RoleUpdateView(OpsUpdateView):
    model = Group
    form_class = RoleForm
    url_prefix = "accounts:role"
    page_title = gettext_lazy("Edit role")


class RoleDeleteView(OpsDeleteView):
    model = Group
    url_prefix = "accounts:role"


@login_required
@permission_required("auth.view_group", raise_exception=True)
def permission_matrix(request):
    groups = list(Group.objects.select_related("profile").prefetch_related("permissions").order_by("name"))
    granted = {g.pk: {p.pk for p in g.permissions.all()} for g in groups}
    return render(
        request,
        "accounts/permission_matrix.html",
        {
            "page_title": _("Permission matrix"),
            "groups": [(g, role_name(g)) for g in groups],
            "matrix": build_matrix(),
            "granted": granted,
            "can_edit": request.user.has_perm("auth.change_group"),
        },
    )


@require_POST
@login_required
@permission_required("auth.change_group", raise_exception=True)
def permission_toggle(request):
    try:
        group = Group.objects.get(pk=int(request.POST["group"]))
        perm = Permission.objects.get(pk=int(request.POST["perm"]))
    except (KeyError, ValueError, Group.DoesNotExist, Permission.DoesNotExist):
        return HttpResponseBadRequest()
    enabled = request.POST.get("enabled") == "on"
    if enabled:
        group.permissions.add(perm)
    else:
        group.permissions.remove(perm)
    response = HttpResponse("")
    response["HX-Trigger"] = '{"ops:saved": null}'
    return response


@require_POST
@login_required
@permission_required("auth.change_group", raise_exception=True)
def permission_toggle_row(request):
    """Grant or revoke every permission of one model for a role (header checkbox)."""
    try:
        group = Group.objects.get(pk=int(request.POST["group"]))
        perm_ids = [int(x) for x in request.POST.getlist("perms")]
    except (KeyError, ValueError, Group.DoesNotExist):
        return HttpResponseBadRequest()
    perms = Permission.objects.filter(pk__in=perm_ids)
    if request.POST.get("enabled") == "on":
        group.permissions.add(*perms)
    else:
        group.permissions.remove(*perms)
    messages.success(request, _("Permissions updated for %(role)s.") % {"role": role_name(group)})
    return redirect("accounts:permission_matrix")


# --------------------------------------------------------------------------- audit


class AuditFilter(django_filters.FilterSet):
    q = django_filters.CharFilter(
        field_name="object_repr", lookup_expr="icontains", label=gettext_lazy("Search")
    )
    actor = django_filters.ModelChoiceFilter(queryset=User.objects.all(), label=gettext_lazy("User"))
    action = django_filters.ChoiceFilter(choices=LogEntry.Action.choices, label=gettext_lazy("Action"))
    date_from = django_filters.DateFilter(
        field_name="timestamp", lookup_expr="date__gte", label=gettext_lazy("From")
    )
    date_to = django_filters.DateFilter(
        field_name="timestamp", lookup_expr="date__lte", label=gettext_lazy("To")
    )

    class Meta:
        model = LogEntry
        fields = ["q", "actor", "action", "date_from", "date_to"]


class AuditLogView(OpsListView):
    model = LogEntry
    filterset_class = AuditFilter
    permission_required = "auditlog.view_logentry"
    url_prefix = "accounts:audit"
    template_name = "accounts/audit_log.html"
    partial_template_name = "accounts/_audit_table.html"
    page_title = gettext_lazy("Audit log")
    columns = [
        Column("timestamp", gettext_lazy("Time"), kind="datetime"),
        Column("actor", gettext_lazy("User")),
        Column("get_action_display", gettext_lazy("Action"), kind="badge"),
        Column("content_type.name", gettext_lazy("Type")),
        Column("object_repr", gettext_lazy("Record")),
    ]

    def url_for(self, action, obj=None):
        return reverse("accounts:audit_log") if action == "list" else ""

    def get_queryset(self):
        return LogEntry.objects.select_related("actor", "content_type").order_by("-timestamp")
