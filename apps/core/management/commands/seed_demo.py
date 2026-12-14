"""Demo data for trying the system locally.

    python manage.py seed_demo            # refuses when DEBUG is False
    python manage.py seed_demo --force    # e.g. on a staging copy

Creates one season, three projects (one with venues & shows), demo users for each
role, 3 weeks of attendance reports and a set of issues with occurrences.
"""

import datetime
import random

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group
from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from apps.catalog.models import Category, Project, ProjectMember, Season, Show, Venue
from apps.issues.models import Issue, IssueCategory, IssueOccurrence
from apps.operations.models import AttendanceReport

DEMO_PASSWORD = "Demo@2026!"


class Command(BaseCommand):
    help = "Load demo data (season, projects, users, reports, issues)."

    def add_arguments(self, parser):
        parser.add_argument("--force", action="store_true")
        parser.add_argument("--days", type=int, default=21)

    @transaction.atomic
    def handle(self, *args, force=False, days=21, **options):
        if not settings.DEBUG and not force:
            raise CommandError(
                "Refusing to load demo data with DEBUG=False. Use --force on a non-production copy."
            )
        call_command("setup_initial_data")
        rnd = random.Random(42)
        today = timezone.localdate()
        User = get_user_model()

        def user(username, first, last, role, title, superuser=False):
            u, created = User.objects.get_or_create(
                username=username,
                defaults=dict(
                    first_name=first, last_name=last, job_title=title, email=f"{username}@example.com"
                ),
            )
            if created:
                u.set_password(DEMO_PASSWORD)
                u.is_superuser = u.is_staff = superuser
                u.save()
            if role:
                u.groups.add(Group.objects.get(name=role))
            return u

        user("admin", "مدير", "النظام", "مدير النظام", "System admin", superuser=True)
        ops = user("ops", "سارة", "العتيبي", "مدير التشغيل", "Operations manager")
        pm1 = user("pm1", "أحمد", "الحربي", "مدير مشروع", "Project manager")
        pm2 = user("pm2", "نورة", "القحطاني", "مدير مشروع", "Project manager")
        sup = user("sup1", "خالد", "الشمري", "مشرف", "Gate supervisor")
        user("viewer", "ريم", "الدوسري", "مشاهد", "Management")

        season, _ = Season.objects.get_or_create(
            name_en="Riyadh Season 2026",
            defaults=dict(
                name_ar="موسم الرياض 2026",
                start_date=today - datetime.timedelta(days=60),
                end_date=today + datetime.timedelta(days=90),
            ),
        )
        cat = {c.code: c for c in Category.objects.all()}

        def project(name_ar, name_en, category, sup_n, org_n, scan_n, open_t, close_t, location):
            p, _ = Project.objects.get_or_create(
                season=season,
                name_en=name_en,
                defaults=dict(
                    name_ar=name_ar,
                    category=cat[category],
                    start_date=season.start_date,
                    end_date=season.end_date,
                    status=Project.Status.ACTIVE,
                    supervisors_count=sup_n,
                    organizers_count=org_n,
                    scanners_count=scan_n,
                    gates_open_time=datetime.time(*open_t),
                    gates_close_time=datetime.time(*close_t),
                    staff_in_time=datetime.time(open_t[0] - 2, 0),
                    staff_out_time=datetime.time(min(close_t[0] + 1, 23), 0),
                    location_ar=location[0],
                    location_en=location[1],
                ),
            )
            return p

        wonder = project(
            "وندر جاردن", "Wonder Garden", "zones", 5, 30, 12, (16, 0), (23, 59), ("الرياض", "Riyadh")
        )
        boulevard = project(
            "بوليفارد سيتي", "Boulevard City", "zones", 8, 45, 20, (17, 0), (23, 59), ("الرياض", "Riyadh")
        )
        popup = project(
            "سوق بوب أب", "Pop-up Market", "popup", 2, 10, 4, (16, 0), (23, 0), ("الرياض", "Riyadh")
        )

        for p, u, role in [
            (wonder, pm1, "manager"),
            (wonder, sup, "supervisor"),
            (boulevard, pm2, "manager"),
            (popup, pm1, "manager"),
        ]:
            ProjectMember.objects.get_or_create(project=p, user=u, defaults={"role": role})

        venues = []
        for ar, en, cap in [
            ("مسرح محمد عبده", "Mohammed Abdu Arena", 5000),
            ("مسرح أبو بكر سالم", "Abu Bakr Salem Theater", 3000),
            ("مسرح بكر الشدي", "Bakr Al-Shedi Theater", 1200),
        ]:
            v, _ = Venue.objects.get_or_create(
                project=boulevard, name_en=en, defaults=dict(name_ar=ar, capacity=cap)
            )
            venues.append(v)

        start = today - datetime.timedelta(days=days - 1)
        for i in range(days):
            day = start + datetime.timedelta(days=i)
            weekend = day.weekday() in (3, 4)  # Thu/Fri busier
            for p, base in ((wonder, 1500), (popup, 400)):
                if day == today and p == popup:
                    continue  # leave one "missing today"
                bookings = int(base * (1.35 if weekend else 1) * rnd.uniform(0.8, 1.2))
                AttendanceReport.objects.get_or_create(
                    project=p,
                    date=day,
                    show=None,
                    defaults=dict(
                        bookings_total=bookings,
                        checked_in_total=int(bookings * rnd.uniform(0.72, 0.92)),
                        submitted_by=pm1,
                        status=AttendanceReport.Status.APPROVED
                        if day < today
                        else AttendanceReport.Status.SUBMITTED,
                        approved_by=ops if day < today else None,
                        approved_at=timezone.now() if day < today else None,
                    ),
                )
            for v, (cat_code, title_ar, title_en, hour, cap) in zip(
                venues,
                [
                    ("concerts", "حفلة غنائية", "Live concert", 21, 4800),
                    ("plays", "مسرحية كوميدية", "Comedy play", 20, 2800),
                    ("plays", "عرض مسرحي", "Theatre show", 22, 1100),
                ],
                strict=True,
            ):
                if rnd.random() < 0.25 and day != today:
                    continue
                show, _ = Show.objects.get_or_create(
                    project=boulevard,
                    venue=v,
                    date=day,
                    start_time=datetime.time(hour, 0),
                    defaults=dict(category=cat[cat_code], title_ar=title_ar, title_en=title_en),
                )
                if day == today and v == venues[2]:
                    continue  # missing today
                bookings = int(cap * rnd.uniform(0.6, 1.0))
                AttendanceReport.objects.get_or_create(
                    project=boulevard,
                    show=show,
                    date=day,
                    defaults=dict(
                        bookings_total=bookings,
                        checked_in_total=int(bookings * rnd.uniform(0.8, 0.97)),
                        submitted_by=pm2,
                    ),
                )

        if not Issue.objects.exists():
            categories = list(IssueCategory.objects.select_related("issue_type"))
            weights = [8 if "Apple" in c.name_en or "Ticket does not" in c.name_en else 2 for c in categories]
            tz = timezone.get_current_timezone()
            for _n in range(45):
                c = rnd.choices(categories, weights)[0]
                p = rnd.choice([wonder, wonder, boulevard, popup])
                day = start + datetime.timedelta(days=rnd.randrange(days))
                when = datetime.datetime.combine(
                    day,
                    datetime.time(rnd.choice([17, 18, 19, 20, 20, 21, 21, 22, 23]), rnd.randrange(60)),
                    tz,
                )
                if when > timezone.now():
                    when = timezone.now() - datetime.timedelta(minutes=rnd.randrange(30, 300))
                status = rnd.choice(
                    [Issue.Status.RESOLVED] * 3 + [Issue.Status.OPEN, Issue.Status.IN_PROGRESS]
                )
                issue = Issue.objects.create(
                    project=p,
                    category=c,
                    severity=c.default_severity,
                    status=status,
                    occurred_at=when,
                    reported_by=rnd.choice([pm1, pm2, sup]),
                    resolution="تم الحل في الموقع" if status == Issue.Status.RESOLVED else "",
                    resolved_at=when + datetime.timedelta(minutes=rnd.randrange(5, 90))
                    if status == Issue.Status.RESOLVED
                    else None,
                    resolved_by=ops if status == Issue.Status.RESOLVED else None,
                )
                count = (
                    rnd.choice([1, 1, 2, 3, 5, 8, 12, 40])
                    if "Apple" in c.name_en
                    else rnd.choice([1, 1, 2, 3])
                )
                IssueOccurrence.objects.bulk_create(
                    [
                        IssueOccurrence(
                            issue=issue,
                            occurred_at=when + datetime.timedelta(minutes=k * rnd.randrange(1, 6)),
                            recorded_by=issue.reported_by,
                            visitor_name="زائر تجريبي" if k == 0 else "",
                            visitor_phone="+966500000000" if k == 0 else "",
                            booking_reference=f"WB-{rnd.randrange(100000, 999999)}" if k == 0 else "",
                        )
                        for k in range(count)
                    ]
                )

        self.stdout.write(
            self.style.SUCCESS(
                f"Demo data loaded. Users: admin, ops, pm1, pm2, sup1, viewer — password: {DEMO_PASSWORD}"
            )
        )
