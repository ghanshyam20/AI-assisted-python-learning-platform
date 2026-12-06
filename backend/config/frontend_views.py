"""Serve the built React frontend for presentation deployment."""

from django.conf import settings
from django.http import FileResponse, Http404


def react_app(request):
    index_path = settings.BASE_DIR / "frontend_dist" / "index.html"

    if not index_path.is_file():
        raise Http404("Frontend build is unavailable.")

    return FileResponse(
        index_path.open("rb"),
        content_type="text/html; charset=utf-8",
    )
