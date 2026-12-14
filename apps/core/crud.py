"""Reusable list / create / update / delete views with permissions, filters,
pagination, HTMX partial rendering and success messages."""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import ProtectedError
from django.http import HttpResponseRedirect
from django.urls import reverse
from django.utils.translation import gettext_lazy as _
from django.views.generic import CreateView, DeleteView, DetailView, UpdateView
from django_filters.views import FilterView


def model_perm(model, action: str) -> str:
    return f"{model._meta.app_label}.{action}_{model._meta.model_name}"


class Column:
    """A column of a generic list table.

    ``attr`` is a dotted attribute path (callables are called). ``kind`` controls
    rendering: text, bool, date, datetime, number, badge, link.
    """

    def __init__(self, attr, label, kind="text", link=False, css=""):
        self.attr, self.label, self.kind, self.link, self.css = attr, label, kind, link, css

    def value(self, obj):
        value = obj
        for part in self.attr.split("."):
            value = getattr(value, part, None)
            if callable(value):
                value = value()
            if value is None:
                break
        return value


class CrudMixin(LoginRequiredMixin, PermissionRequiredMixin):
    """Shared helpers. ``url_prefix`` like ``"catalog:season"`` resolves
    ``<prefix>_list``, ``_create``, ``_update``, ``_delete`` and ``_detail``."""

    url_prefix = ""
    action = "view"
    page_title = None
    has_detail = False

    def get_permission_required(self):
        if self.permission_required:
            return super().get_permission_required()
        return (model_perm(self.model, self.action),)

    def url_for(self, action, obj=None):
        name = f"{self.url_prefix}_{action}"
        return reverse(name, args=[obj.pk]) if obj is not None else reverse(name)

    def get_page_title(self):
        return self.page_title or self.model._meta.verbose_name_plural

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        user = self.request.user
        ctx.update(
            page_title=self.get_page_title(),
            model_verbose_name=self.model._meta.verbose_name,
            list_url=self.url_for("list"),
            can_add=user.has_perm(model_perm(self.model, "add")),
            can_change=user.has_perm(model_perm(self.model, "change")),
            can_delete=user.has_perm(model_perm(self.model, "delete")),
            url_prefix=self.url_prefix,
            has_detail=self.has_detail,
        )
        return ctx


class OpsListView(CrudMixin, FilterView):
    template_name = "core/crud/list.html"
    partial_template_name = "core/crud/_table.html"
    columns: list[Column] = []
    search_placeholder = _("Search…")
    strict = False

    def get_queryset(self):
        qs = super().get_queryset()
        scope = getattr(qs, "for_user", None)
        return scope(self.request.user) if scope else qs

    def get_paginate_by(self, queryset):
        try:
            per_page = int(self.request.GET.get("per_page", settings.PAGINATE_BY))
        except ValueError:
            per_page = settings.PAGINATE_BY
        return per_page if per_page in settings.PAGINATE_CHOICES else settings.PAGINATE_BY

    def get_template_names(self):
        if getattr(self.request, "htmx", False) and self.request.htmx.target == "crud-table":
            return [self.partial_template_name]
        return [self.template_name]

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx.update(
            columns=self.columns,
            create_url=self.url_for("create") if ctx["can_add"] else None,
            search_placeholder=self.search_placeholder,
            partial_template=self.partial_template_name,
        )
        return ctx


class OpsFormMixin(CrudMixin, SuccessMessageMixin):
    template_name = "core/crud/form.html"

    def get_success_url(self):
        return self.url_for("list")

    def get_queryset(self):
        qs = super().get_queryset()
        scope = getattr(qs, "for_user", None)
        return scope(self.request.user) if scope else qs


class OpsCreateView(OpsFormMixin, CreateView):
    action = "add"
    success_message = _("Saved successfully.")

    def get_page_title(self):
        return _("Add %(name)s") % {"name": self.model._meta.verbose_name}


class OpsUpdateView(OpsFormMixin, UpdateView):
    action = "change"
    success_message = _("Changes saved.")

    def get_page_title(self):
        return _("Edit %(name)s") % {"name": self.model._meta.verbose_name}


class OpsDetailView(CrudMixin, DetailView):
    def get_queryset(self):
        qs = super().get_queryset()
        scope = getattr(qs, "for_user", None)
        return scope(self.request.user) if scope else qs


class OpsDeleteView(CrudMixin, DeleteView):
    action = "delete"
    template_name = "core/crud/confirm_delete.html"

    def get_success_url(self):
        return self.url_for("list")

    def get_queryset(self):
        qs = super().get_queryset()
        scope = getattr(qs, "for_user", None)
        return scope(self.request.user) if scope else qs

    def form_valid(self, form):
        obj = self.get_object()
        try:
            obj.delete()
        except ProtectedError:
            messages.error(
                self.request,
                _("“%(obj)s” cannot be deleted because other records depend on it. Deactivate it instead.")
                % {"obj": obj},
            )
            return HttpResponseRedirect(self.get_success_url())
        messages.success(self.request, _("“%(obj)s” was deleted.") % {"obj": obj})
        return HttpResponseRedirect(self.get_success_url())
