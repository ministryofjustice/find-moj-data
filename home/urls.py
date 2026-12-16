from django.urls import path

from . import views

app_name = "home"

urlpatterns = [
    path("", views.home_view, name="home"),
    path("search", views.search_view, name="search"),
    path(
        "metadata_specification",
        views.metadata_specification_view,
        name="metadata_specification",
    ),
    path(
        "details/<str:result_type>/<str:urn>.csv",
        views.details_view_csv,
        name="details_csv",
    ),
    path(
        "details/<str:result_type>/<str:urn>",
        views.details_view,
        name="details",
    ),
    path("pagination/<str:page>", views.search_view, name="pagination"),
    path("cookies", views.cookies_view, name="cookies"),
    path(
        "accessibility_statement",
        views.accessibility_statement_view,
        name="accessibility_statement",
    ),
    path("selection/widget", views.selection_widget, name="selection_widget"),
    path("selection/add", views.selection_add_item, name="selection_add_item"),
    path("selection/", views.selection_view, name="selection_view"),
    path("selection/remove/<int:item_id>", views.selection_remove_item, name="selection_remove_item"),
    path("selection/assign-project", views.selection_assign_project, name="selection_assign_project"),
    path("selection/process", views.selection_process, name="selection_process"),
]
