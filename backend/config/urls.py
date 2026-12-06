from django.contrib import admin
from django.http import Http404
from django.urls import include, path, re_path

from .frontend_views import react_app


def unknown_api(request):
    raise Http404("API endpoint not found.")


urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auth/", include("accounts.urls")),
    path("api/learning/", include("learning.urls")),

    # Unknown API routes must not return the React application.
    re_path(r"^api(?:/.*)?$", unknown_api),

    # React Router handles the frontend paths.
    re_path(r"^(?!admin/|static/|assets/|pyodide/).*$", react_app),
]
