import datetime

from django.contrib.auth.decorators import login_required, permission_required
from django.http import HttpResponse
from django.shortcuts import render
from django.utils import timezone
from django.utils.translation import gettext as _

from apps.dashboard import stats
from apps.dashboard.views import DashboardFilterForm, _pick
from apps.operations.models import AttendanceReport

from . import exporters

XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def _filters(request):
    form = DashboardFilterForm(request.GET or None, user=request.user, initial={"period": "14"})
    return form, form.to_filters()


def _filename(prefix, f, ext):
    span = (
        f"{f.date_from:%Y%m%d}-{f.date_to:%Y%m%d}"
        if f.date_from and f.date_to
        else timezone.now().strftime("%Y%m%d")
    )
    return f"{prefix}_{span}.{ext}"


def _attachment(content, content_type, filename):
    response = HttpResponse(content, content_type=content_type)
    response["Content-Disposition"] = f'attachment; filename="{filename}"'
    return response


def _summary_context(request, f):
    user = request.user
    return {
        "filters": f,
        "kpi": stats.kpis(user, f),
        "projects": [
            {
                "name": _pick(r, "project__name"),
                "bookings": r["bookings"] or 0,
                "checked_in": r["checked_in"] or 0,
                "no_show": (r["bookings"] or 0) - (r["checked_in"] or 0),
                "rate": (r["checked_in"] / r["bookings"] * 100) if r["bookings"] else None,
            }
            for r in stats.by_project(user, f, limit=100)
        ],
        "issue_categories": [
            {"name": _pick(r, "issue__category__name"), "n": r["n"]}
            for r in stats.issues_by_category(user, f, limit=15)
        ],
        "generated_at": timezone.localtime(),
        "generated_by": user,
    }


@login_required
@permission_required("reports.export_reports", raise_exception=True)
def index(request):
    form, f = _filters(request)
    context = {
        "page_title": _("Reports & exports"),
        "form": form,
        "pdf_available": exporters.pdf_available(),
        "querystring": request.GET.urlencode(),
        **_summary_context(request, f),
    }
    return render(request, "reports/index.html", context)


@login_required
@permission_required("reports.export_reports", raise_exception=True)
def attendance_xlsx(request):
    _form, f = _filters(request)
    return _attachment(
        exporters.attendance_workbook(request.user, f), XLSX, _filename("attendance", f, "xlsx")
    )


@login_required
@permission_required("reports.export_reports", raise_exception=True)
def issues_xlsx(request):
    _form, f = _filters(request)
    return _attachment(exporters.issues_workbook(request.user, f), XLSX, _filename("issues", f, "xlsx"))


@login_required
@permission_required("reports.export_reports", raise_exception=True)
def summary_print(request):
    """Print-optimised HTML (also the PDF fallback: the browser's *Save as PDF*)."""
    _form, f = _filters(request)
    return render(request, "reports/summary_print.html", {**_summary_context(request, f), "auto_print": True})


@login_required
@permission_required("reports.export_reports", raise_exception=True)
def summary_pdf(request):
    _form, f = _filters(request)
    if not exporters.pdf_available():
        return summary_print(request)
    pdf = exporters.render_pdf(
        "reports/summary_print.html", {**_summary_context(request, f), "pdf": True}, request
    )
    return _attachment(pdf, "application/pdf", _filename("summary", f, "pdf"))


@login_required
@permission_required("operations.view_attendancereport", raise_exception=True)
def daily_text(request):
    """Plain-text daily summary ready to paste into WhatsApp."""
    try:
        day = datetime.date.fromisoformat(request.GET.get("date", ""))
    except ValueError:
        day = timezone.localdate()
    reports = (
        AttendanceReport.objects.for_user(request.user)
        .filter(date=day)
        .select_related("project", "show__venue")
        .order_by("project__name_ar", "show__start_time")
    )
    totals = reports.totals()
    lines = [f"*{_('Daily attendance')} — {day:%Y-%m-%d}*", ""]
    for r in reports:
        label = f"{r.project} / {r.show.title}" if r.show_id else str(r.project)
        rate = f"{r.attendance_rate:.0f}%" if r.attendance_rate is not None else "—"
        lines.append(
            f"• {label}: {r.bookings_total:,} {_('bookings')} | {r.checked_in_total:,} {_('check-ins')} ({rate})"
        )
    lines += [
        "",
        f"*{_('Total')}:* {totals['bookings']:,} {_('bookings')} | {totals['checked_in']:,} {_('check-ins')}"
        + (f" ({totals['rate']:.0f}%)" if totals["rate"] is not None else ""),
    ]
    return HttpResponse("\n".join(lines), content_type="text/plain; charset=utf-8")
