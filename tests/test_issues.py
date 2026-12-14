"""Issues, repeated occurrences and visitor PII (decision Q5)."""

import pytest
from django.urls import reverse
from django.utils import timezone

from apps.issues.models import Issue, IssueCategory, IssueOccurrence

pytestmark = pytest.mark.django_db


@pytest.fixture
def apple_category(db):
    return IssueCategory.objects.filter(name_en__icontains="Apple").first()


def _create(c, project, category, **extra):
    data = {
        "project": project.pk,
        "category": category.pk,
        "occurred_at": timezone.localtime().strftime("%Y-%m-%dT%H:%M"),
        "affected_count": 1,
        **extra,
    }
    return c.post(reverse("issues:issue_create"), data)


def test_bulk_affected_count_creates_one_occurrence_each(users, client_for, wonder, apple_category):
    c = client_for(users["sup1"])
    resp = _create(c, wonder, apple_category, affected_count=40, title="Hide my email code")
    assert resp.status_code == 302, getattr(resp, "context", None) and resp.context["form"].errors
    issue = Issue.objects.get(title="Hide my email code")
    assert issue.occurrences.count() == 40
    assert issue.severity == apple_category.default_severity


def test_visitor_details_only_for_single_visitor(users, client_for, wonder, apple_category):
    c = client_for(users["sup1"])
    resp = _create(c, wonder, apple_category, affected_count=3, visitor_name="Visitor X", title="pii-bulk")
    assert resp.status_code == 200
    assert not Issue.objects.filter(title="pii-bulk").exists()


def test_quick_add_increments(users, client_for, wonder):
    issue = Issue.objects.filter(project=wonder).first()
    before = issue.occurrences.count()
    client_for(users["sup1"]).post(reverse("issues:occurrence_quick_add", args=[issue.pk]))
    assert issue.occurrences.count() == before + 1


def test_pii_hidden_without_permission(users, client_for, wonder):
    issue = Issue.objects.filter(project=wonder).first()
    IssueOccurrence.objects.create(
        issue=issue,
        visitor_email="secret.visitor@example.com",
        visitor_phone="0500000000",
        recorded_by=users["sup1"],
    )
    url = reverse("issues:issue_detail", args=[issue.pk])
    assert not users["sup1"].has_perm("issues.view_visitor_pii")
    hidden = client_for(users["sup1"]).get(url).content.decode()
    assert "secret.visitor@example.com" not in hidden
    shown = client_for(users["ops"]).get(url).content.decode()
    assert "secret.visitor@example.com" in shown


def test_resolving_requires_resolution(users, client_for, wonder):
    issue = Issue.objects.filter(project=wonder, status=Issue.Status.OPEN).first()
    c = client_for(users["ops"])
    c.post(reverse("issues:issue_status", args=[issue.pk]), {"status": "resolved", "resolution": ""})
    issue.refresh_from_db()
    assert issue.status != Issue.Status.RESOLVED
