from django.urls import path

from . import views

app_name = "reports"

urlpatterns = [
    path("", views.index, name="index"),
    path("attendance.xlsx", views.attendance_xlsx, name="attendance_xlsx"),
    path("issues.xlsx", views.issues_xlsx, name="issues_xlsx"),
    path("summary.pdf", views.summary_pdf, name="summary_pdf"),
    path("summary/print/", views.summary_print, name="summary_print"),
    path("daily-text/", views.daily_text, name="daily_text"),
]
