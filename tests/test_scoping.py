"""Data scoping: project staff see only their projects; managers see everything."""

import pytest
from django.urls import reverse

from apps.catalog.models import Project
from apps.issues.models import Issue
from apps.operations.models import AttendanceReport

pytestmark = pytest.mark.django_db


def test_project_manager_sees_only_member_projects(users):
    names = set(Project.objects.for_user(users["pm1"]).values_list("name_en", flat=True))
    assert names == {"Wonder Garden", "Pop-up Market"}


def test_operations_manager_and_viewer_see_all_projects(users):
    total = Project.objects.count()
    assert Project.objects.for_user(users["ops"]).count() == total
    assert Project.objects.for_user(users["viewer"]).count() == total


def test_reports_and_issues_are_scoped(users, boulevard):
    pm1 = users["pm1"]
    assert not AttendanceReport.objects.for_user(pm1).filter(project=boulevard).exists()
    assert not Issue.objects.for_user(pm1).filter(project=boulevard).exists()
    assert AttendanceReport.objects.for_user(users["pm2"]).filter(project=boulevard).exists()


def test_anonymous_sees_nothing(db):
    from django.contrib.auth.models import AnonymousUser

    assert not Project.objects.for_user(AnonymousUser()).exists()


def test_detail_page_of_foreign_project_is_404(users, client_for, boulevard):
    c = client_for(users["pm1"])
    report = AttendanceReport.objects.filter(project=boulevard).first()
    assert c.get(reverse("operations:report_detail", args=[report.pk])).status_code == 404
    issue = Issue.objects.filter(project=boulevard).first()
    if issue:
        assert c.get(reverse("issues:issue_detail", args=[issue.pk])).status_code == 404


def test_login_required(client):
    resp = client.get(reverse("dashboard:home"))
    assert resp.status_code == 302 and reverse("accounts:login") in resp["Location"]
