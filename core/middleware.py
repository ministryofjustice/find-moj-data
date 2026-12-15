import logging

from django.conf import settings
from django.contrib.auth import get_user_model, login
from django.core.exceptions import BadRequest
from django.http import Http404
from django.shortcuts import render

from datahub_client.exceptions import ConnectivityError

logger = logging.getLogger(__name__)


class DevAutoLoginMiddleware:
    """
    Logs in a local user on every request. Only added to MIDDLEWARE when
    DEBUG is on and Azure auth is disabled (see settings.py).
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        # pytest-django forces DEBUG off, so this also keeps tests anonymous
        if settings.DEBUG and not request.user.is_authenticated:
            user, _ = get_user_model().objects.get_or_create(
                email=settings.DEV_USER_EMAIL,
                defaults={"first_name": "Local", "last_name": "Developer"},
            )
            login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        return self.get_response(request)


class CustomErrorMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        return self.get_response(request)

    def process_exception(self, request, exception):
        logger.exception(exception)
        if settings.DEBUG:
            return
        if isinstance(exception, ConnectivityError):
            return render(
                request,
                "500_datahub_unavailable.html",
                context={"h1_value": "Catalogue service unavailable"},
                status=500,
            )
        elif isinstance(exception, BadRequest):
            return render(
                request,
                "400.html",
                context={"h1_value": "Bad request"},
                status=400,
            )
        elif isinstance(exception, Http404):
            return render(
                request,
                "404.html",
                context={"h1_value": "Asset does not exist"},
                status=404,
            )
        elif isinstance(exception, Exception):
            return render(
                request,
                "500.html",
                context={"h1_value": "There is a problem with this service"},
                status=500,
            )
