"""CORS untuk API M3 yang dipanggil dari browser modul lain.

Hanya origin di ``CORS_ALLOWED_ORIGINS`` (settings) dan hanya untuk ``/api/m3/v1/``.
Preflight ``OPTIONS`` dijawab di sini tanpa token, karena browser tidak
mengirim header Authorization saat preflight.
"""
from django.conf import settings
from django.http import HttpResponse
from django.utils.cache import patch_vary_headers

API_PREFIX = "/api/m3/v1/"
ALLOW_METHODS = "GET, POST, PATCH, PUT, DELETE, OPTIONS"
ALLOW_HEADERS = "Authorization, Content-Type"
MAX_AGE = "600"


class CorsMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        if not request.path.startswith(API_PREFIX):
            return self.get_response(request)

        origin = request.headers.get("Origin", "")
        allowed = origin in getattr(settings, "CORS_ALLOWED_ORIGINS", ())
        preflight = (
            request.method == "OPTIONS" and "Access-Control-Request-Method" in request.headers
        )

        if preflight and allowed:
            response = HttpResponse(status=200)
            response["Access-Control-Allow-Methods"] = ALLOW_METHODS
            response["Access-Control-Allow-Headers"] = ALLOW_HEADERS
            response["Access-Control-Max-Age"] = MAX_AGE
        else:
            response = self.get_response(request)

        if allowed:
            response["Access-Control-Allow-Origin"] = origin
        patch_vary_headers(response, ("Origin",))
        return response
