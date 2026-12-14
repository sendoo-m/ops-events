"""Excel (openpyxl) and PDF (WeasyPrint, optional) exports."""

import io

from django.conf import settings
from django.template.loader import render_to_string
from django.utils import timezone
from django.utils.translation import get_language
from django.utils.translation import gettext as _
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

from apps.dashboard import stats

HEADER_FILL = PatternFill("solid", fgColor="2B2D42")
HEADER_FONT = Font(bold=True, color="FFFFFF")
TOTAL_FONT = Font(bold=True)
THIN = Side(style="thin", color="D0D4DC")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)


def _is_rtl():
    return not (get_language() or "ar").startswith("en")


def _sheet(wb, title, headers, rows, totals=None, widths=None):
    ws = wb.create_sheet(title=title[:31])
    ws.sheet_view.rightToLeft = _is_rtl()
    ws.append(headers)
    for cell in ws[1]:
        cell.fill, cell.font, cell.border = HEADER_FILL, HEADER_FONT, BORDER
        cell.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for row in rows:
        ws.append(row)
    if totals:
        ws.append(totals)
        for cell in ws[ws.max_row]:
            cell.font = TOTAL_FONT
    for row in ws.iter_rows(min_row=2):
        for cell in row:
            cell.border = BORDER
            if isinstance(cell.value, float):
                cell.number_format = "0.0"
            elif isinstance(cell.value, int):
                cell.number_format = "#,##0"
    for i, header in enumerate(headers, start=1):
        width = (widths or {}).get(i) or max(12, min(40, len(str(header)) + 6))
        ws.column_dimensions[get_column_letter(i)].width = width
    ws.freeze_panes = "A2"
    ws.auto_filter.ref = ws.dimensions
    return ws


def _rate(checked_in, bookings):
    return round(checked_in / bookings * 100, 1) if bookings else None


def attendance_workbook(user, f: stats.Filters) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    reports = stats.reports_qs(user, f).select_related(
        "project__season", "project__category", "show__venue", "submitted_by", "approved_by"
    )

    by_project = {}
    for r in reports:
        p = by_project.setdefault(r.project_id, [r.project, 0, 0, 0])
        p[1] += r.bookings_total
        p[2] += r.checked_in_total
        p[3] += 1
    summary_rows = [
        [
            str(p.season),
            str(p.category),
            str(p),
            n,
            b,
            c,
            b - c,
            _rate(c, b),
        ]
        for p, b, c, n in sorted(by_project.values(), key=lambda x: -x[1])
    ]
    tb = sum(r[4] for r in summary_rows)
    tc = sum(r[5] for r in summary_rows)
    _sheet(
        wb,
        _("Summary by project"),
        [
            _("Season"),
            _("Category"),
            _("Project"),
            _("Reports"),
            _("Bookings"),
            _("Check-ins"),
            _("No-show"),
            _("Attendance %"),
        ],
        summary_rows,
        totals=["", "", _("Total"), sum(r[3] for r in summary_rows), tb, tc, tb - tc, _rate(tc, tb)],
        widths={1: 22, 2: 18, 3: 30},
    )

    detail_rows = [
        [
            r.date,
            str(r.project),
            str(r.project.category),
            r.show.title if r.show_id else "",
            str(r.show.venue) if r.show_id and r.show.venue_id else "",
            r.bookings_total,
            r.checked_in_total,
            r.no_show,
            _rate(r.checked_in_total, r.bookings_total),
            r.get_status_display(),
            str(r.submitted_by),
            timezone.localtime(r.created_at).replace(tzinfo=None),
            r.notes,
        ]
        for r in reports.order_by("date", "project__name_en")
    ]
    ws = _sheet(
        wb,
        _("Daily details"),
        [
            _("Date"),
            _("Project"),
            _("Category"),
            _("Show"),
            _("Venue"),
            _("Bookings"),
            _("Check-ins"),
            _("No-show"),
            _("Attendance %"),
            _("Status"),
            _("Submitted by"),
            _("Submitted at"),
            _("Notes"),
        ],
        detail_rows,
        widths={1: 12, 2: 28, 4: 26, 5: 22, 12: 18, 13: 40},
    )
    for row in ws.iter_rows(min_row=2, max_col=1):
        row[0].number_format = "yyyy-mm-dd"
    for row in ws.iter_rows(min_row=2, min_col=12, max_col=12):
        row[0].number_format = "yyyy-mm-dd hh:mm"

    return _save(wb)


def issues_workbook(user, f: stats.Filters) -> bytes:
    wb = Workbook()
    wb.remove(wb.active)
    issues = (
        stats.issues_in_period(user, f)
        .with_counts()
        .select_related("project", "category__issue_type", "show", "reported_by", "assigned_to")
        .order_by("occurred_at")
    )
    rows = [
        [
            i.pk,
            timezone.localtime(i.occurred_at).replace(tzinfo=None),
            str(i.project),
            str(i.category.issue_type),
            str(i.category),
            i.display_title,
            i.get_severity_display(),
            i.get_status_display(),
            i.occurrence_count,
            str(i.reported_by),
            str(i.assigned_to or ""),
            i.resolution_minutes,
            i.resolution,
        ]
        for i in issues
    ]
    ws = _sheet(
        wb,
        _("Issues"),
        [
            _("No."),
            _("Time"),
            _("Project"),
            _("Issue type"),
            _("Category"),
            _("Title"),
            _("Priority"),
            _("Status"),
            _("Occurrences"),
            _("Reported by"),
            _("Assigned to"),
            _("Minutes to resolve"),
            _("Resolution"),
        ],
        rows,
        totals=["", "", "", "", "", _("Total"), "", "", sum(r[8] for r in rows), "", "", "", ""],
        widths={2: 18, 3: 26, 4: 22, 5: 30, 6: 34, 13: 40},
    )
    for row in ws.iter_rows(min_row=2, min_col=2, max_col=2):
        row[0].number_format = "yyyy-mm-dd hh:mm"

    by_cat = [
        [stats_name(r, "issue__category__name"), r["n"]] for r in stats.issues_by_category(user, f, limit=100)
    ]
    _sheet(wb, _("By category"), [_("Category"), _("Occurrences")], by_cat, widths={1: 40})

    if user.has_perm("issues.view_visitor_pii"):
        occ = stats.occurrences_qs(user, f).select_related("issue__project", "issue__category", "recorded_by")
        _sheet(
            wb,
            _("Visitors"),
            [
                _("Issue no."),
                _("Time"),
                _("Project"),
                _("Category"),
                _("Visitor name"),
                _("Email"),
                _("Mobile"),
                _("Booking no."),
                _("Notes"),
                _("Recorded by"),
            ],
            [
                [
                    o.issue_id,
                    timezone.localtime(o.occurred_at).replace(tzinfo=None),
                    str(o.issue.project),
                    str(o.issue.category),
                    o.visitor_name,
                    o.visitor_email,
                    o.visitor_phone,
                    o.booking_reference,
                    o.notes,
                    str(o.recorded_by),
                ]
                for o in occ.exclude(
                    visitor_name="", visitor_email="", visitor_phone="", booking_reference=""
                )
            ],
            widths={2: 18, 3: 24, 4: 30, 5: 22, 6: 28},
        )
    return _save(wb)


def stats_name(row, prefix):
    en = (get_language() or "ar").startswith("en")
    return (row.get(f"{prefix}_en") if en else row.get(f"{prefix}_ar")) or row.get(f"{prefix}_ar") or ""


def _save(wb) -> bytes:
    buffer = io.BytesIO()
    wb.save(buffer)
    return buffer.getvalue()


def pdf_available() -> bool:
    try:
        import weasyprint  # noqa: F401
    except (ImportError, OSError):
        return False
    return True


def render_pdf(template, context, request) -> bytes:
    import weasyprint

    html = render_to_string(template, context, request=request)
    base = str(settings.BASE_DIR / "static")
    return weasyprint.HTML(string=html, base_url=base).write_pdf()
