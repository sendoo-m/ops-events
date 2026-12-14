"""Excel exports and dashboard."""

import io

import openpyxl
import pytest
from django.urls import reverse

pytestmark = pytest.mark.django_db

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _sheets(resp):
    body = b"".join(resp.streaming_content) if resp.streaming else resp.content
    return openpyxl.load_workbook(io.BytesIO(body)).sheetnames


def test_attendance_export(users, client_for):
    resp = client_for(users["ops"]).get(reverse("reports:attendance_xlsx"))
    assert resp.status_code == 200 and resp["Content-Type"].startswith(XLSX)
    assert _sheets(resp)


def test_issues_export_pii_sheet_depends_on_permission(users, client_for):
    with_pii = _sheets(client_for(users["ops"]).get(reverse("reports:issues_xlsx")))
    assert users["ops"].has_perm("issues.view_visitor_pii")
    viewer = users["viewer"]
    resp = client_for(viewer).get(reverse("reports:issues_xlsx"))
    if resp.status_code == 200 and not viewer.has_perm("issues.view_visitor_pii"):
        assert len(_sheets(resp)) < len(with_pii)


def test_export_requires_permission(users, client_for):
    assert not users["sup1"].has_perm("reports.export_reports")
    assert client_for(users["sup1"]).get(reverse("reports:attendance_xlsx")).status_code == 403


@pytest.mark.parametrize("lang", ["ar", "en"])
def test_dashboard_renders(users, client_for, lang):
    user = users["ops"]
    user.preferred_language = lang  # the saved preference wins over the cookie
    user.save(update_fields=["preferred_language"])
    c = client_for(user)
    resp = c.get(reverse("dashboard:home"))
    assert resp.status_code == 200
    assert resp.headers["Content-Language"] == lang
