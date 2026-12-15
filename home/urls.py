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
    path("basket/add", views.basket_add_item, name="basket_add_item"),
    path("basket/", views.basket_view, name="basket_view"),
    path("basket/remove/<int:item_id>", views.basket_remove_item, name="basket_remove_item"),
    path("basket/assign-project", views.basket_assign_project, name="basket_assign_project"),
    path("basket/process", views.basket_process, name="basket_process"),
]
