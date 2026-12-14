from django.urls import path

from . import views

app_name = "issues"

urlpatterns = [
    path("", views.IssueListView.as_view(), name="issue_list"),
    path("new/", views.IssueCreateView.as_view(), name="issue_create"),
    path("category-hint/", views.category_hint, name="category_hint"),
    path("show-select/", views.show_select, name="show_select"),
    path("<int:pk>/", views.issue_detail, name="issue_detail"),
    path("<int:pk>/edit/", views.IssueUpdateView.as_view(), name="issue_update"),
    path("<int:pk>/delete/", views.IssueDeleteView.as_view(), name="issue_delete"),
    path("<int:pk>/status/", views.issue_update_status, name="issue_status"),
    path("<int:pk>/occurrences/add/", views.occurrence_add, name="occurrence_add"),
    path("<int:pk>/occurrences/plus-one/", views.occurrence_quick_add, name="occurrence_quick_add"),
    path("<int:pk>/occurrences/<int:occ_pk>/delete/", views.occurrence_delete, name="occurrence_delete"),
    path("setup/types/", views.IssueTypeListView.as_view(), name="type_list"),
    path("setup/types/add/", views.IssueTypeCreateView.as_view(), name="type_create"),
    path("setup/types/<int:pk>/edit/", views.IssueTypeUpdateView.as_view(), name="type_update"),
    path("setup/types/<int:pk>/delete/", views.IssueTypeDeleteView.as_view(), name="type_delete"),
    path("setup/categories/", views.IssueCategoryListView.as_view(), name="category_list"),
    path("setup/categories/add/", views.IssueCategoryCreateView.as_view(), name="category_create"),
    path("setup/categories/<int:pk>/edit/", views.IssueCategoryUpdateView.as_view(), name="category_update"),
    path(
        "setup/categories/<int:pk>/delete/", views.IssueCategoryDeleteView.as_view(), name="category_delete"
    ),
]
