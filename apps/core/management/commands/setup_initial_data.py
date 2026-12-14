"""Idempotent seed: project categories, issue types/categories and default roles.

python manage.py setup_initial_data
"""

from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.accounts.models import RoleProfile
from apps.catalog.models import Category
from apps.core.models import SiteSettings
from apps.issues.models import IssueCategory, IssueType

CATEGORIES = [
    # code, ar, en, icon, color, has_shows
    ("zones", "زونات", "Zones", "map", "#6d4aff", False),
    ("popup", "بوب أب", "Pop up", "shop", "#f59f00", False),
    ("concerts", "حفلات", "Concerts", "music-note-beamed", "#e64980", True),
    ("plays", "مسرحيات", "Plays", "mask", "#12b886", True),
    ("experiences", "تجارب", "Experiences", "stars", "#228be6", False),
]

ISSUE_TYPES = [
    ("app_user", "مشاكل التطبيق والمستخدمين", "App & user issues", "phone", "#228be6", 1),
    ("event", "مشاكل الفعالية والتشغيل", "Event & operations issues", "cone-striped", "#f76707", 2),
]

ISSUE_CATEGORIES = {
    "app_user": [
        (
            "لا توجد تذاكر / نفاد التذاكر",
            "No tickets available / sold out",
            "medium",
            "تأكد من حالة البيع في webook Admin، وبلّغ مدير التشغيل لو في فئات لسه متاحة ومش ظاهرة.",
            "Check the sale status in webook Admin and tell the operations manager if categories are hidden.",
        ),
        (
            "التطبيق معلّق أو بطيء",
            "App is frozen or slow",
            "medium",
            "اطلب من الزائر قفل التطبيق وفتحه، والتأكد من الإنترنت وتحديث التطبيق لآخر إصدار.",
            "Ask the visitor to restart the app, check their connection and update to the latest version.",
        ),
        (
            "التذكرة لا تظهر في التطبيق",
            "Ticket does not appear in the app",
            "high",
            "تأكد إن الزائر داخل بنفس الحساب اللي حجز بيه، واسحب الشاشة لتحديث قائمة التذاكر. لو لسه، ابحث بالإيميل أو رقم الحجز.",
            "Make sure the visitor is signed in with the booking account and pull to refresh. Otherwise search by email or booking number.",
        ),
        (
            "وقت الفعالية انتهى في التطبيق",
            "Event time shows as ended in the app",
            "high",
            "راجع مواعيد الفعالية في النظام، وبلّغ الدعم الفني فوراً لتصحيح الموعد.",
            "Check the event schedule in the system and escalate to tech support to fix the time.",
        ),
        (
            "العميل نسي كلمة المرور / لا يستطيع الدخول",
            "Visitor forgot password / cannot sign in",
            "low",
            "استخدم خيار (نسيت كلمة المرور)، وتأكد من استلام رسالة التحقق، وراجع مجلد الرسائل غير المرغوب فيها.",
            "Use “Forgot password”, confirm the verification message arrives and check the spam folder.",
        ),
        (
            "العميل لا يعرف إرسال/تحويل التذكرة",
            "Visitor cannot send / transfer a ticket",
            "low",
            "اشرح خطوات (إرسال التذكرة) من صفحة التذكرة، وتأكد إن المستلم عنده حساب.",
            "Walk the visitor through “Send ticket” on the ticket page and confirm the recipient has an account.",
        ),
        (
            "حساب Apple ID بإيميل مخفي ولا يصل كود التحقق",
            "Apple ID with hidden email — verification code not received",
            "medium",
            "الحساب متسجل بإيميل Apple المخفي (Hide My Email). فعّل إعادة التوجيه من إعدادات Apple ID، أو ادخل بنفس طريقة Apple وأرسل التذكرة من هناك.",
            "The account uses Apple's Hide My Email. Enable forwarding in Apple ID settings or sign in with Apple and send the ticket from there.",
        ),
        (
            "مشكلة في الدفع",
            "Payment problem",
            "medium",
            "تأكد من خصم المبلغ وحالة الحجز، ووجّه الزائر لخدمة العملاء مع رقم العملية.",
            "Check whether the amount was charged and the booking status, then refer the visitor to customer care with the transaction number.",
        ),
    ],
    "event": [
        (
            "الـ Setup غير مكتمل",
            "Setup is incomplete",
            "high",
            "سجّل الناقص بالتحديد مع صورة، وبلّغ مدير المشروع والمورد المسؤول.",
            "Record exactly what is missing with a photo and notify the project manager and the vendor.",
        ),
        (
            "عطل في أجهزة الاسكانر",
            "Scanner device failure",
            "critical",
            "بدّل الجهاز بجهاز احتياطي، وتأكد من الشحن والاتصال بالشبكة، وسجّل رقم الجهاز.",
            "Swap in a spare device, check charge and network, and note the device number.",
        ),
        (
            "انقطاع أو ضعف الشبكة",
            "Network outage or weak connection",
            "critical",
            "حوّل الأجهزة لنقطة اتصال بديلة، وبلّغ فريق الـ IT فوراً.",
            "Switch devices to a backup hotspot and notify IT immediately.",
        ),
        (
            "زحام عند البوابات",
            "Crowding at the gates",
            "high",
            "افتح مسارات إضافية ووزّع المنظمين، ونسّق مع الأمن.",
            "Open extra lanes, redeploy organizers and coordinate with security.",
        ),
        (
            "نقص في أعداد الفريق",
            "Staff shortage",
            "medium",
            "سجّل العدد الناقص والمواقع المتأثرة، وبلّغ مدير التشغيل.",
            "Record how many are missing and where, and inform the operations manager.",
        ),
        (
            "تأخر فتح البوابات",
            "Gates opened late",
            "high",
            "سجّل وقت الفتح الفعلي والسبب.",
            "Record the actual opening time and the reason.",
        ),
    ],
}

ROLES = {
    "مدير التشغيل": {
        "en": "Operations Manager",
        "color": "#6d4aff",
        "description": "يشوف كل المشاريع، يعتمد ويعدّل التقارير، يتابع المشاكل ويستخرج التقارير.",
        "perms": [
            "catalog.view_all_projects",
            "catalog.*",
            "operations.*",
            "issues.*",
            "reports.export_reports",
            "accounts.view_user",
        ],
    },
    "مدير مشروع": {
        "en": "Project Manager",
        "color": "#12b886",
        "description": "يسجل أرقام اليوم والمشاكل لمشاريعه فقط. لا يعدّل الأرقام بعد إرسالها.",
        "perms": [
            "catalog.view_season",
            "catalog.view_category",
            "catalog.view_project",
            "catalog.view_projectmember",
            "catalog.view_venue",
            "catalog.view_show",
            "catalog.add_show",
            "catalog.change_show",
            "operations.view_attendancereport",
            "operations.add_attendancereport",
            "issues.view_issuetype",
            "issues.view_issuecategory",
            "issues.view_issue",
            "issues.add_issue",
            "issues.change_issue",
            "issues.view_issueoccurrence",
            "issues.add_issueoccurrence",
            "issues.view_visitor_pii",
            "reports.export_reports",
        ],
    },
    "مشرف": {
        "en": "Supervisor",
        "color": "#f59f00",
        "description": "يسجل المشاكل وتكراراتها لمشروعه.",
        "perms": [
            "catalog.view_project",
            "catalog.view_show",
            "issues.view_issuecategory",
            "issues.view_issue",
            "issues.add_issue",
            "issues.view_issueoccurrence",
            "issues.add_issueoccurrence",
        ],
    },
    "مشاهد": {
        "en": "Viewer",
        "color": "#868e96",
        "description": "يشوف لوحة الإحصائيات والتقارير لكل المشاريع بدون تعديل.",
        "perms": [
            "catalog.view_all_projects",
            "catalog.view_season",
            "catalog.view_category",
            "catalog.view_project",
            "catalog.view_show",
            "operations.view_attendancereport",
            "issues.view_issue",
            "issues.view_issuecategory",
            "reports.export_reports",
        ],
    },
    "مدير النظام": {
        "en": "System Administrator",
        "color": "#e03131",
        "description": "إدارة المستخدمين والأدوار والصلاحيات والإعدادات، والدخول بحساب مستخدم آخر.",
        "perms": [
            "accounts.*",
            "auth.*",
            "core.change_sitesettings",
            "core.view_sitesettings",
            "auditlog.view_logentry",
            "catalog.view_all_projects",
            "catalog.*",
            "issues.view_issuetype",
            "issues.add_issuetype",
            "issues.change_issuetype",
            "issues.view_issuecategory",
            "issues.add_issuecategory",
            "issues.change_issuecategory",
        ],
    },
}


def resolve_perms(specs):
    perms = Permission.objects.none()
    for spec in specs:
        app_label, codename = spec.split(".")
        qs = Permission.objects.filter(content_type__app_label=app_label)
        perms |= qs if codename == "*" else qs.filter(codename=codename)
    return perms.distinct()


class Command(BaseCommand):
    help = "Create default categories, issue types/categories and roles (safe to run again)."

    def add_arguments(self, parser):
        parser.add_argument(
            "--reset-role-perms", action="store_true", help="Overwrite permissions of default roles."
        )

    @transaction.atomic
    def handle(self, *args, reset_role_perms=False, **options):
        SiteSettings.load()
        for order, (code, ar, en, icon, color, has_shows) in enumerate(CATEGORIES):
            Category.objects.get_or_create(
                code=code,
                defaults=dict(
                    name_ar=ar, name_en=en, icon=icon, color=color, has_shows=has_shows, order=order
                ),
            )
        for code, ar, en, icon, color, order in ISSUE_TYPES:
            issue_type, _ = IssueType.objects.get_or_create(
                code=code, defaults=dict(name_ar=ar, name_en=en, icon=icon, color=color, order=order)
            )
            for i, (cat_ar, cat_en, severity, sol_ar, sol_en) in enumerate(ISSUE_CATEGORIES[code]):
                IssueCategory.objects.get_or_create(
                    issue_type=issue_type,
                    name_en=cat_en,
                    defaults=dict(
                        name_ar=cat_ar,
                        default_severity=severity,
                        suggested_solution_ar=sol_ar,
                        suggested_solution_en=sol_en,
                        order=i,
                    ),
                )
        for name, spec in ROLES.items():
            group, created = Group.objects.get_or_create(name=name)
            RoleProfile.objects.update_or_create(
                group=group,
                defaults=dict(name_en=spec["en"], color=spec["color"], description=spec["description"]),
            )
            if created or reset_role_perms:
                group.permissions.set(resolve_perms(spec["perms"]))
        self.stdout.write(self.style.SUCCESS("Initial data is ready."))
