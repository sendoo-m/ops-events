"""Create in-app notifications. Titles are rendered in each recipient's language."""

from django.contrib.auth import get_user_model
from django.db.models import Q
from django.utils import translation

from .models import Notification


def notify(recipients, title, body="", url="", level=Notification.Level.INFO, icon="bell", exclude=None):
    """``title``/``body`` may be lazy strings or callables taking no args; they are
    evaluated once per recipient inside that recipient's language."""
    exclude_pk = getattr(exclude, "pk", None)
    objs = []
    seen = set()
    for user in recipients:
        if user.pk in seen or user.pk == exclude_pk or not user.is_active:
            continue
        seen.add(user.pk)
        with translation.override(user.preferred_language or "ar"):
            objs.append(
                Notification(
                    recipient=user,
                    title=str(title() if callable(title) else title)[:200],
                    body=str(body() if callable(body) else body)[:500],
                    url=url,
                    level=level,
                    icon=icon,
                )
            )
    Notification.objects.bulk_create(objs)
    return len(objs)


def users_with_perm(perm: str, project=None):
    """Active users holding ``perm`` (via role or directly) — plus superusers.

    When ``project`` is given, members of that project are included as well."""
    app_label, codename = perm.split(".")
    User = get_user_model()
    perm_q = Q(
        groups__permissions__codename=codename, groups__permissions__content_type__app_label=app_label
    ) | Q(user_permissions__codename=codename, user_permissions__content_type__app_label=app_label)
    q = perm_q | Q(is_superuser=True)
    if project is not None:
        q |= Q(memberships__project=project)
    return User.objects.filter(q, is_active=True).distinct()
