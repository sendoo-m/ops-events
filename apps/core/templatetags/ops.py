import datetime

from django import template
from django.forms import CheckboxInput, CheckboxSelectMultiple, ClearableFileInput, FileInput, RadioSelect
from django.template.defaultfilters import date as date_filter
from django.urls import NoReverseMatch, reverse
from django.utils.formats import number_format
from django.utils.html import format_html
from django.utils.translation import gettext as _

register = template.Library()


@register.inclusion_tag("components/field.html")
def field(bound_field, col="col-12", help=True, **attrs):
    """Render one form field with label, errors and help text the Bootstrap way."""
    widget = bound_field.field.widget
    if attrs:
        widget.attrs.update(attrs)
    if bound_field.errors:
        widget.attrs["class"] = f"{widget.attrs.get('class', '')} is-invalid".strip()
    kind = "default"
    if isinstance(widget, CheckboxInput):
        kind = "checkbox"
    elif isinstance(widget, (CheckboxSelectMultiple, RadioSelect)):
        kind = "choices"
    elif isinstance(widget, (ClearableFileInput, FileInput)):
        kind = "file"
    return {"f": bound_field, "col": col, "kind": kind, "show_help": help}


@register.inclusion_tag("components/form_fields.html")
def form_fields(form, col="col-12 col-md-6"):
    return {"form": form, "col": col}


@register.inclusion_tag("components/pagination.html", takes_context=True)
def pagination(context, page_obj, target="#crud-table", hx=True):
    return {
        "hx": hx,
        "page_obj": page_obj,
        "request": context["request"],
        "target": target,
        "paginate_choices": context.get("paginate_choices", [10, 20, 50, 100]),
        "page_range": page_obj.paginator.get_elided_page_range(page_obj.number, on_each_side=1, on_ends=1)
        if page_obj
        else [],
    }


@register.simple_tag
def crud_url(prefix, action, obj=None):
    try:
        return (
            reverse(f"{prefix}_{action}", args=[obj.pk]) if obj is not None else reverse(f"{prefix}_{action}")
        )
    except NoReverseMatch:
        return ""


@register.simple_tag
def cell(obj, column):
    value = column.value(obj)
    if value is None or value == "":
        return format_html('<span class="text-body-tertiary">—</span>')
    if column.kind == "bool":
        if value:
            return format_html('<span class="badge rounded-pill text-bg-success-soft">{}</span>', _("Yes"))
        return format_html('<span class="badge rounded-pill text-bg-secondary-soft">{}</span>', _("No"))
    if column.kind == "date" and isinstance(value, datetime.date):
        return date_filter(value, "SHORT_DATE_FORMAT")
    if column.kind == "datetime" and isinstance(value, datetime.datetime):
        return date_filter(value, "SHORT_DATETIME_FORMAT")
    if column.kind == "number":
        return number_format(value, force_grouping=True)
    if column.kind == "badge":
        return format_html('<span class="badge rounded-pill text-bg-primary-soft">{}</span>', value)
    if column.kind == "color":
        return format_html('<span class="color-dot" style="--dot:{}"></span>', value)
    if hasattr(value, "all"):  # related manager
        return ", ".join(str(v) for v in value.all()) or "—"
    return str(value)


@register.filter
def percent(value, digits=1):
    if value is None:
        return "—"
    return f"{number_format(round(float(value), int(digits)), int(digits))}%"


@register.filter
def intcomma_l10n(value):
    if value is None:
        return "—"
    return number_format(value, force_grouping=True)


@register.filter
def has_perm(user, perm):
    return user.has_perm(perm)


@register.filter
def get_item(mapping, key):
    try:
        return mapping.get(key)
    except AttributeError:
        return None


@register.simple_tag
def status_badge(value, label=None, palette=None):
    """Render a soft badge whose colour depends on a status value."""
    palette = palette or {}
    colour = palette.get(value, "secondary")
    return format_html('<span class="badge rounded-pill text-bg-{}-soft">{}</span>', colour, label or value)


@register.filter
def hex_rgb(value, default="109, 74, 255"):
    """``#6d4aff`` → ``109, 74, 255`` for use in rgba() CSS variables."""
    try:
        value = str(value).lstrip("#")
        return ", ".join(str(int(value[i : i + 2], 16)) for i in (0, 2, 4))
    except (ValueError, IndexError):
        return default


@register.filter
def jsnum(value):
    """Safe numeric literal for inline JS/Alpine: an int, or ``null``."""
    try:
        return int(value)
    except (TypeError, ValueError):
        return "null"
