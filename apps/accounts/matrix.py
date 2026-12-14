"""Builds the role × permission matrix shown on the *Roles & permissions* screen."""

from django.apps import apps
from django.contrib.auth.models import Permission
from django.utils.translation import gettext as _
from django.utils.translation import gettext_lazy

# Modules whose permissions are manageable from the UI, in display order.
MANAGED_APPS = [
    "catalog",
    "operations",
    "issues",
    "reports",
    "dashboard",
    "notifications",
    "accounts",
    "auth",
    "core",
    "auditlog",
]
HIDDEN_MODELS = {"permission", "roleprofile", "notification", "logentry_unused"}
TITLE_OVERRIDES = {"auth.group": gettext_lazy("roles"), "auditlog.logentry": gettext_lazy("audit log")}
ACTION_ORDER = {"view": 0, "add": 1, "change": 2, "delete": 3}


def action_label(codename: str) -> str:
    action = codename.split("_", 1)[0]
    return {"view": _("View"), "add": _("Add"), "change": _("Edit"), "delete": _("Delete")}.get(action, "")


def permission_label(perm: Permission) -> str:
    model = perm.content_type.model
    default_codes = {f"{a}_{model}" for a in ACTION_ORDER}
    if perm.codename in default_codes:
        return action_label(perm.codename)
    return _(perm.name)  # custom permissions are declared with gettext_lazy → translatable


def build_matrix():
    """Return ``[{"app": label, "models": [{"name": .., "perms": [(perm, label)]}]}]``."""
    perms = (
        Permission.objects.filter(content_type__app_label__in=MANAGED_APPS)
        .exclude(content_type__model__in=HIDDEN_MODELS)
        .select_related("content_type")
    )
    tree: dict[str, dict[str, list]] = {}
    for perm in perms:
        ct = perm.content_type
        tree.setdefault(ct.app_label, {}).setdefault(ct.model, []).append(perm)

    result = []
    for app_label in MANAGED_APPS:
        if app_label not in tree:
            continue
        app_config = apps.get_app_config(app_label)
        models = []
        for model_name, model_perms in tree[app_label].items():
            try:
                model_cls = apps.get_model(app_label, model_name)
            except LookupError:  # stale content type
                continue
            title = TITLE_OVERRIDES.get(f"{app_label}.{model_name}") or model_cls._meta.verbose_name_plural
            model_perms.sort(key=lambda p: (ACTION_ORDER.get(p.codename.split("_", 1)[0], 9), p.codename))
            models.append(
                {"name": str(title).capitalize(), "perms": [(p, permission_label(p)) for p in model_perms]}
            )
        models.sort(key=lambda m: m["name"])
        result.append({"app": str(app_config.verbose_name), "models": models})
    return result
