"""Roles, permission matrix and Login-as rules."""

import pytest
from django.contrib.auth.models import Group, Permission
from django.urls import reverse

from apps.accounts.permissions import can_hijack

pytestmark = pytest.mark.django_db


def test_roles_exist():
    names = set(Group.objects.values_list("name", flat=True))
    assert {"مدير التشغيل", "مدير مشروع", "مشرف", "مشاهد", "مدير النظام"} <= names


def test_project_manager_permissions(users):
    pm = users["pm1"]
    assert pm.has_perm("operations.add_attendancereport")
    assert not pm.has_perm("operations.change_attendancereport")
    assert not pm.has_perm("operations.approve_attendancereport")
    assert not pm.has_perm("catalog.view_all_projects")


def test_hijack_rules(users):
    admin, ops, pm1 = users["admin"], users["ops"], users["pm1"]
    assert can_hijack(hijacker=admin, hijacked=pm1)
    assert not can_hijack(hijacker=admin, hijacked=admin)
    assert not can_hijack(hijacker=pm1, hijacked=users["sup1"])
    if ops.has_perm("accounts.hijack_user"):
        assert not can_hijack(hijacker=ops, hijacked=admin)


def test_permission_matrix_needs_permission(users, client_for):
    assert client_for(users["pm1"]).get(reverse("accounts:permission_matrix")).status_code == 403
    assert client_for(users["admin"]).get(reverse("accounts:permission_matrix")).status_code == 200


def test_permission_toggle(users, client_for):
    group = Group.objects.get(name="مشاهد")
    perm = Permission.objects.get(codename="add_issue")
    assert not group.permissions.filter(pk=perm.pk).exists()
    resp = client_for(users["admin"]).post(
        reverse("accounts:permission_toggle"), {"group": group.pk, "perm": perm.pk, "enabled": "on"}
    )
    assert resp.status_code == 200
    assert group.permissions.filter(pk=perm.pk).exists()


def test_login_page_and_login(client, users):
    assert client.get(reverse("accounts:login")).status_code == 200
    resp = client.post(reverse("accounts:login"), {"username": "pm1", "password": "Demo@2026!"})
    assert resp.status_code == 302
