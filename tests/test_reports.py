"""Daily attendance rules (decisions Q2–Q4)."""

import datetime

import pytest
from django.db import IntegrityError, transaction
from django.urls import reverse
from django.utils import timezone

from apps.operations.forms import AttendanceReportForm
from apps.operations.models import AttendanceReport

pytestmark = pytest.mark.django_db


def _form(user, **data):
    return AttendanceReportForm(data=data, user=user)


def test_check_ins_cannot_exceed_bookings_in_form(users, wonder):
    day = timezone.localdate() - datetime.timedelta(days=30)
    form = _form(users["pm1"], project=wonder.pk, date=day, bookings_total=10, checked_in_total=11)
    assert not form.is_valid()
    assert "checked_in_total" in form.errors


def test_check_ins_cannot_exceed_bookings_in_database(wonder, users):
    with pytest.raises(IntegrityError), transaction.atomic():
        AttendanceReport.objects.create(
            project=wonder,
            date=timezone.localdate() - datetime.timedelta(days=40),
            bookings_total=5,
            checked_in_total=6,
            submitted_by=users["pm1"],
        )


def test_future_date_rejected(users, wonder):
    tomorrow = timezone.localdate() + datetime.timedelta(days=1)
    form = _form(users["pm1"], project=wonder.pk, date=tomorrow, bookings_total=1, checked_in_total=1)
    assert not form.is_valid() and "date" in form.errors


def test_duplicate_daily_report_rejected(users, wonder):
    today = timezone.localdate()
    assert AttendanceReport.objects.filter(project=wonder, date=today, show=None).exists()
    form = _form(users["pm1"], project=wonder.pk, date=today, bookings_total=1, checked_in_total=1)
    assert not form.is_valid()


def test_project_with_shows_requires_a_show(users, boulevard):
    today = timezone.localdate()
    form = _form(users["pm2"], project=boulevard.pk, date=today, bookings_total=1, checked_in_total=1)
    assert not form.is_valid() and "show" in form.errors


def test_each_show_gets_its_own_report(users, boulevard):
    today = timezone.localdate()
    missing = boulevard.shows.filter(date=today).exclude(attendance_reports__isnull=False).first()
    assert missing, "seed leaves one show without numbers today"
    form = _form(
        users["pm2"],
        project=boulevard.pk,
        date=today,
        show=missing.pk,
        bookings_total=900,
        checked_in_total=850,
    )
    assert form.is_valid(), form.errors


def test_cannot_submit_for_project_you_are_not_member_of(users, boulevard):
    day = timezone.localdate() - datetime.timedelta(days=30)
    form = _form(users["pm1"], project=boulevard.pk, date=day, bookings_total=1, checked_in_total=1)
    assert not form.is_valid() and "project" in form.errors


def test_attendance_rate():
    r = AttendanceReport(bookings_total=200, checked_in_total=150)
    assert r.attendance_rate == 75
    assert r.no_show == 50
    assert AttendanceReport(bookings_total=0, checked_in_total=0).attendance_rate is None


def test_project_manager_cannot_edit_submitted_numbers(users, client_for, wonder):
    report = AttendanceReport.objects.filter(project=wonder).first()
    c = client_for(users["pm1"])
    url = reverse("operations:report_update", args=[report.pk])
    assert c.get(url).status_code == 403
    assert c.post(url, {"bookings_total": 1, "checked_in_total": 1}).status_code == 403


def test_operations_manager_can_edit_and_approve(users, client_for, wonder):
    report = AttendanceReport.objects.filter(project=wonder, status="submitted").first()
    c = client_for(users["ops"])
    assert c.get(reverse("operations:report_update", args=[report.pk])).status_code == 200
    c.post(reverse("operations:report_approve", args=[report.pk]))
    report.refresh_from_db()
    assert report.status == AttendanceReport.Status.APPROVED
    assert report.approved_by == users["ops"]


def test_project_manager_cannot_approve(users, client_for, wonder):
    report = AttendanceReport.objects.filter(project=wonder, status="submitted").first()
    c = client_for(users["pm1"])
    assert c.post(reverse("operations:report_approve", args=[report.pk])).status_code == 403


def test_create_report_via_view(users, client_for, wonder):
    day = timezone.localdate() - datetime.timedelta(days=15)
    c = client_for(users["pm1"])
    resp = c.post(
        reverse("operations:report_create"),
        {"project": wonder.pk, "date": day.isoformat(), "bookings_total": 1000, "checked_in_total": 800},
    )
    assert resp.status_code == 302
    r = AttendanceReport.objects.get(project=wonder, date=day, show=None)
    assert r.submitted_by == users["pm1"] and r.status == AttendanceReport.Status.SUBMITTED
