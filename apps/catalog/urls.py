from django.urls import path

from . import views

app_name = "catalog"

urlpatterns = [
    path("seasons/", views.SeasonListView.as_view(), name="season_list"),
    path("seasons/add/", views.SeasonCreateView.as_view(), name="season_create"),
    path("seasons/<int:pk>/edit/", views.SeasonUpdateView.as_view(), name="season_update"),
    path("seasons/<int:pk>/delete/", views.SeasonDeleteView.as_view(), name="season_delete"),
    path("categories/", views.CategoryListView.as_view(), name="category_list"),
    path("categories/add/", views.CategoryCreateView.as_view(), name="category_create"),
    path("categories/<int:pk>/edit/", views.CategoryUpdateView.as_view(), name="category_update"),
    path("categories/<int:pk>/delete/", views.CategoryDeleteView.as_view(), name="category_delete"),
    path("projects/", views.ProjectListView.as_view(), name="project_list"),
    path("projects/add/", views.ProjectCreateView.as_view(), name="project_create"),
    path("projects/<int:pk>/", views.ProjectDetailView.as_view(), name="project_detail"),
    path("projects/<int:pk>/edit/", views.ProjectUpdateView.as_view(), name="project_update"),
    path("projects/<int:pk>/delete/", views.ProjectDeleteView.as_view(), name="project_delete"),
    path("projects/<int:pk>/members/add/", views.member_add, name="member_add"),
    path("projects/<int:pk>/members/<int:member_pk>/remove/", views.member_remove, name="member_remove"),
    path("projects/<int:pk>/venues/add/", views.venue_add, name="venue_add"),
    path("projects/<int:pk>/venues/<int:venue_pk>/", views.venue_edit, name="venue_edit"),
    path("projects/<int:project_pk>/shows/", views.ShowListView.as_view(), name="show_list"),
    path("projects/<int:project_pk>/shows/add/", views.ShowCreateView.as_view(), name="show_create"),
    path(
        "projects/<int:project_pk>/shows/<int:pk>/edit/", views.ShowUpdateView.as_view(), name="show_update"
    ),
    path(
        "projects/<int:project_pk>/shows/<int:pk>/delete/", views.ShowDeleteView.as_view(), name="show_delete"
    ),
]
