"""Sidebar navigation. Items are shown only when the user holds the listed permission."""

from django.urls import NoReverseMatch, reverse
from django.utils.translation import gettext_lazy as _

NAVIGATION = [
    {
        "title": _("Overview"),
        "items": [
            {"label": _("Dashboard"), "icon": "speedometer2", "url": "dashboard:home", "perm": None},
        ],
    },
    {
        "title": _("Operations"),
        "items": [
            {
                "label": _("Attendance reports"),
                "icon": "clipboard-data",
                "url": "operations:report_list",
                "perm": "operations.view_attendancereport",
            },
            {
                "label": _("Issues"),
                "icon": "exclamation-octagon",
                "url": "issues:issue_list",
                "perm": "issues.view_issue",
            },
            {
                "label": _("Reports & exports"),
                "icon": "file-earmark-bar-graph",
                "url": "reports:index",
                "perm": "reports.export_reports",
            },
        ],
    },
    {
        "title": _("Setup"),
        "items": [
            {
                "label": _("Seasons"),
                "icon": "calendar3",
                "url": "catalog:season_list",
                "perm": "catalog.view_season",
            },
            {
                "label": _("Categories"),
                "icon": "grid-3x3-gap",
                "url": "catalog:category_list",
                "perm": "catalog.view_category",
            },
            {
                "label": _("Projects"),
                "icon": "building",
                "url": "catalog:project_list",
                "perm": "catalog.view_project",
            },
            {
                "label": _("Issue categories"),
                "icon": "tags",
                "url": "issues:category_list",
                "perm": "issues.view_issuecategory",
            },
        ],
    },
    {
        "title": _("Administration"),
        "items": [
            {
                "label": _("Users"),
                "icon": "people",
                "url": "accounts:user_list",
                "perm": "accounts.view_user",
            },
            {
                "label": _("Roles & permissions"),
                "icon": "shield-lock",
                "url": "accounts:role_list",
                "perm": "auth.view_group",
            },
            {
                "label": _("Audit log"),
                "icon": "journal-text",
                "url": "accounts:audit_log",
                "perm": "auditlog.view_logentry",
            },
            {
                "label": _("System settings"),
                "icon": "gear",
                "url": "core:settings",
                "perm": "core.change_sitesettings",
            },
        ],
    },
]


def build_navigation(request):
    user = getattr(request, "user", None)
    if user is None or not user.is_authenticated:
        return []
    current = request.path
    sections = []
    for section in NAVIGATION:
        items = []
        for item in section["items"]:
            if item["perm"] and not user.has_perm(item["perm"]):
                continue
            try:
                url = reverse(item["url"])
            except NoReverseMatch:  # module not installed yet
                continue
            active = current == url or (url != "/" and current.startswith(url))
            items.append({**item, "href": url, "active": active})
        if items:
            sections.append({"title": section["title"], "items": items})
    return sections
