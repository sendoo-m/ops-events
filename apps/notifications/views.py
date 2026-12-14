from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import HttpResponseRedirect
from django.shortcuts import get_object_or_404, render
from django.utils.http import url_has_allowed_host_and_scheme
from django.utils.translation import gettext as _
from django.views.decorators.http import require_POST


@login_required
def bell(request):
    """HTMX-polled badge + dropdown content."""
    qs = request.user.notifications.all()
    return render(
        request,
        "notifications/_bell.html",
        {"unread_count": qs.filter(is_read=False).count(), "latest": qs[:8]},
    )


@login_required
def notification_list(request):
    qs = request.user.notifications.all()
    if request.GET.get("unread"):
        qs = qs.filter(is_read=False)
    page = Paginator(qs, 20).get_page(request.GET.get("page"))
    return render(
        request,
        "notifications/list.html",
        {"page_obj": page, "page_title": _("Notifications"), "unread_only": bool(request.GET.get("unread"))},
    )


@login_required
def notification_open(request, pk):
    note = get_object_or_404(request.user.notifications, pk=pk)
    if not note.is_read:
        note.is_read = True
        note.save(update_fields=["is_read"])
    target = note.url if url_has_allowed_host_and_scheme(note.url, {request.get_host()}) else ""
    return HttpResponseRedirect(target or "/notifications/")


@require_POST
@login_required
def mark_all_read(request):
    request.user.notifications.filter(is_read=False).update(is_read=True)
    if request.htmx:
        return bell(request)
    return HttpResponseRedirect(request.POST.get("next") or "/notifications/")
