from django.urls import path

from . import views

app_name = "operations"

urlpatterns = [
    path("reports/", views.ReportListView.as_view(), name="report_list"),
    path("reports/new/", views.ReportCreateView.as_view(), name="report_create"),
    path("reports/missing/", views.missing_view, name="report_missing"),
    path("reports/show-select/", views.show_select, name="show_select"),
    path("reports/approve/", views.report_bulk_approve, name="report_bulk_approve"),
    path("reports/<int:pk>/", views.ReportDetailView.as_view(), name="report_detail"),
    path("reports/<int:pk>/edit/", views.ReportUpdateView.as_view(), name="report_update"),
    path("reports/<int:pk>/approve/", views.report_approve, name="report_approve"),
]
