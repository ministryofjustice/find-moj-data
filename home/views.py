import csv
import logging
from functools import wraps
from urllib.parse import urlparse

from django.conf import settings
from django.contrib import messages
from django.http import (
    Http404,
    HttpResponse,
    HttpResponseBadRequest,
)
from django.shortcuts import redirect, render
from django.template.defaultfilters import pluralize
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_http_methods

from datahub_client.entities import (
    ChartEntityMapping,
    DashboardEntityMapping,
    DatabaseEntityMapping,
    PublicationCollectionEntityMapping,
    PublicationDatasetEntityMapping,
    SchemaEntityMapping,
    TableEntityMapping,
)
from datahub_client.exceptions import EntityDoesNotExist
from datahub_client.search.search_types import SubjectAreaOption
from home.forms.basket import ProjectAssignmentForm, get_existing_projects
from home.forms.search import SearchForm
from home.models import Basket, BasketItem
from home.service.details import (
    ChartDetailsService,
    DashboardDetailsService,
    DatabaseDetailsService,
    DatasetDetailsService,
    PublicationCollectionDetailsService,
    PublicationDatasetDetailsService,
    SchemaDetailsService,
)
from home.service.details_csv import (
    DashboardDetailsCsvFormatter,
    DatabaseDetailsCsvFormatter,
    DatasetDetailsCsvFormatter,
)
from home.service.metadata_specification import MetadataSpecificationService
from home.service.search import SearchService
from home.service.subject_area_fetcher import SubjectAreaFetcher

type_details_map = {
    TableEntityMapping.url_formatted: DatasetDetailsService,
    DatabaseEntityMapping.url_formatted: DatabaseDetailsService,
    SchemaEntityMapping.url_formatted: SchemaDetailsService,
    ChartEntityMapping.url_formatted: ChartDetailsService,
    DashboardEntityMapping.url_formatted: DashboardDetailsService,
    PublicationCollectionEntityMapping.url_formatted: PublicationCollectionDetailsService,
    PublicationDatasetEntityMapping.url_formatted: PublicationDatasetDetailsService,
}


@cache_control(max_age=300, private=True)
def home_view(request):
    """
    Displys only subject areas that have entities tagged for display in the catalog.
    """
    subject_areas: list[SubjectAreaOption] = SubjectAreaFetcher(sort_total_descending=True).fetch()
    context = {"subject_areas": subject_areas, "h1_value": "Home"}
    return render(request, "home.html", context)


@cache_control(max_age=300, private=True)
def details_view(request, result_type, urn):
    try:
        service = type_details_map[result_type](urn)
    except KeyError as missing_result_type:
        logging.exception(f"Missing service_details_map for {missing_result_type}")
        raise Http404("Invalid result type") from missing_result_type
    except EntityDoesNotExist as e:
        raise Http404(f"{result_type} '{urn}' does not exist") from e

    return render(request, service.template, service.context)


@cache_control(max_age=300, private=True)
def details_view_csv(request, result_type, urn) -> HttpResponse:
    match result_type:
        case TableEntityMapping.url_formatted:
            csv_formatter = DatasetDetailsCsvFormatter(DatasetDetailsService(urn))
        case DatabaseEntityMapping.url_formatted:
            csv_formatter = DatabaseDetailsCsvFormatter(DatabaseDetailsService(urn))
        case SchemaEntityMapping.url_formatted:
            csv_formatter = DatabaseDetailsCsvFormatter(SchemaDetailsService(urn))
        case DashboardEntityMapping.url_formatted:
            csv_formatter = DashboardDetailsCsvFormatter(DashboardDetailsService(urn))
        case _:
            logging.error("Invalid result type for csv details view %s", result_type)
            raise Http404()

    # In case there are any quotes in the filename, remove them in order to
    # not to break the header.
    unsavoury_characters = str.maketrans({'"': ""})
    filename = csv_formatter.filename().translate(unsavoury_characters)

    response = HttpResponse(
        content_type="text/csv",
        headers={"Content-Disposition": f'attachment; filename="{filename}"'},
    )
    writer = csv.writer(response)
    writer.writerow(csv_formatter.headers())
    writer.writerows(csv_formatter.data())

    return response


@cache_control(max_age=60, private=True)
def search_view(request, page: str = "1"):
    new_search = request.GET.get("new", "")
    request.session["last_search"] = ""
    if new_search:
        form = SearchForm()
    else:
        # Populated search scenario
        form = SearchForm(request.GET)
        if not form.is_valid():
            return HttpResponseBadRequest(form.errors)

        request.session["last_search"] = request.GET.urlencode()

    search_service = SearchService(form=form, page=page)
    return render(request, "search.html", search_service.context)


def metadata_specification_view(request):
    metadata_specification = MetadataSpecificationService()
    return render(request, "metadata_specification.html", metadata_specification.context)


def cookies_view(request):
    valid_subject_areas = [urlparse(origin).netloc for origin in settings.CSRF_TRUSTED_ORIGINS]
    referer = request.META.get("HTTP_REFERER")

    if referer:
        referer_domain = urlparse(referer).netloc

        # Validate this referer domain against declared valid domains
        if referer_domain not in valid_subject_areas:
            referer = "/"  # Set to home page if invalid

    context = {
        "previous_page": referer or "/",  # Provide a default fallback if none found
    }
    return render(request, "cookies.html", context)


def accessibility_statement_view(request):
    valid_subject_areas = [urlparse(origin).netloc for origin in settings.CSRF_TRUSTED_ORIGINS]
    referer = request.META.get("HTTP_REFERER")

    if referer:
        referer_domain = urlparse(referer).netloc

        # Validate this referer domain against declared valid domains
        if referer_domain not in valid_subject_areas:
            referer = "/"  # Set to home page if invalid

    context = {
        "previous_page": referer or "/",  # Provide a default fallback if none found
        "h1_value": "Accessibility statement",
    }
    return render(request, "accessibility_statement.html", context)


def basket_login_required(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        if not request.user.is_authenticated:
            return HttpResponseBadRequest("You must be logged in to use the basket")
        return view_func(request, *args, **kwargs)

    return wrapper


@require_http_methods(["POST"])
@basket_login_required
def basket_add_item(request):
    """HTMX endpoint to add a dataset to the user's basket."""

    dataset_urn = request.POST.get("dataset_urn")
    dataset_name = request.POST.get("dataset_name")
    dataset_type = request.POST.get("dataset_type", "table")

    if not dataset_urn or not dataset_name:
        return HttpResponseBadRequest("Missing dataset_urn or dataset_name")

    basket, _ = Basket.objects.get_or_create(user=request.user)
    _, created = BasketItem.objects.get_or_create(
        basket=basket,
        dataset_urn=dataset_urn,
        defaults={"dataset_name": dataset_name, "dataset_type": dataset_type},
    )

    item_count = basket.items.count()
    request.session["basket_item_count"] = item_count
    request.session.modified = True

    return render(
        request,
        "partial/basket_add_response.html",
        {
            "item_count": item_count,
            "dataset_name": dataset_name,
            "created": created,
        },
    )


def _basket_context(basket, *, form=None, errors=None, selected_ids=None):
    """Context shared by the full basket page and the htmx re-render of the basket content."""
    existing_projects = get_existing_projects()
    return {
        "items": basket.items.all() if basket else [],
        "form": ProjectAssignmentForm(existing_projects=existing_projects) if form is None else form,
        "existing_projects": existing_projects,
        "errors": errors or [],
        "selected_ids": selected_ids or set(),
    }


def _selected_items(request, basket):
    """Basket items ticked in the form, ignoring ids that don't belong to this basket."""
    ids = {int(i) for i in request.POST.getlist("selected") if i.isdecimal()}
    return basket.items.filter(id__in=ids), ids


@basket_login_required
def basket_view(request):
    """Display the user's basket with all selected datasets."""

    basket = Basket.objects.filter(user=request.user).first()
    return render(request, "basket/view.html", _basket_context(basket))


@require_http_methods(["POST"])
@basket_login_required
def basket_assign_project(request):
    """Store the chosen project name against the ticked basket items. The project itself is created on processing."""

    basket = Basket.objects.filter(user=request.user).first()
    if basket is None:
        return redirect("home:basket_view")

    items, ids = _selected_items(request, basket)
    form = ProjectAssignmentForm(request.POST, existing_projects=get_existing_projects())
    errors = []
    if not items:
        errors.append({"href": "#select-error", "message": "Select at least one dataset"})
    if not form.is_valid():
        for field, field_errors in form.errors.items():
            href = {
                "project_choice": "#project_choice-existing",
                "existing_project": "#existing_project",
                "new_project_name": "#new_project_name",
            }.get(field, "#project-choice")
            errors.extend({"href": href, "message": message} for message in field_errors)

    if errors:
        return render(request, "basket/view.html", _basket_context(basket, form=form, errors=errors, selected_ids=ids))

    count = items.update(project_name=form.cleaned_data["project_name"])
    messages.success(
        request,
        f"{count} dataset{pluralize(count)} will be added to project “{form.cleaned_data['project_name']}”.",
    )
    return redirect("home:basket_view")


@require_http_methods(["POST"])
@basket_login_required
def basket_process(request):
    """Process the ticked basket items. Spike: validates the selection but does not yet create projects."""

    basket = Basket.objects.filter(user=request.user).first()
    if basket is None:
        return redirect("home:basket_view")

    items, ids = _selected_items(request, basket)
    errors = []
    if not items:
        errors.append({"href": "#select-error", "message": "Select at least one dataset"})
    else:
        for item in items.filter(project_name=""):
            errors.append(
                {"href": f"#select-{item.id}", "message": f"Add “{item.dataset_name}” to a project before processing"}
            )

    if errors:
        return render(request, "basket/view.html", _basket_context(basket, errors=errors, selected_ids=ids))

    # TODO: create the projects and link the datasets once the project integration exists.
    names = sorted({item.project_name for item in items})
    count = items.count()
    messages.success(
        request,
        f"{count} dataset{pluralize(count)} submitted for processing in: {', '.join(names)}.",
    )
    return redirect("home:basket_view")


@require_http_methods(["POST"])
@basket_login_required
def basket_remove_item(request, item_id):
    """HTMX endpoint to remove a dataset from the basket."""

    try:
        item = BasketItem.objects.get(id=item_id, basket__user=request.user)
    except BasketItem.DoesNotExist:
        return HttpResponseBadRequest("Item not found")

    basket = item.basket
    item.delete()

    item_count = basket.items.count()
    request.session["basket_item_count"] = item_count
    request.session.modified = True

    if request.headers.get("HX-Request"):
        return render(request, "partial/basket_items.html", {**_basket_context(basket), "oob": True})

    return redirect("home:basket_view")
