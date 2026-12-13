"""Error JSON untuk semua alamat /api/.

Tanpa ini, alamat API yang tidak ada membalas halaman HTML 404, dan error
tak terduga membalas halaman debug berisi traceback. Frontend butuh JSON
dengan amplop yang sama: {success: false, error: {code, message}}.
"""
import logging

from django.core.exceptions import BadRequest, PermissionDenied, SuspiciousOperation
from django.http import Http404, JsonResponse

from .authentication import (
    _CODE_BY_STATUS,
    MSG_BAD_REQUEST,
    MSG_FORBIDDEN,
    MSG_INTERNAL_ERROR,
    MSG_METHOD_NOT_ALLOWED,
    MSG_NOT_FOUND,
)

logger = logging.getLogger(__name__)

API_PREFIX = "/api/"

_MESSAGE_BY_STATUS = {
    400: MSG_BAD_REQUEST,
    403: MSG_FORBIDDEN,
    404: MSG_NOT_FOUND,
    405: MSG_METHOD_NOT_ALLOWED,
    500: MSG_INTERNAL_ERROR,
}

# Error ini sudah punya status sendiri (404/403/400); biarkan Django yang mengubahnya.
_HANDLED_BY_DJANGO = (Http404, PermissionDenied, BadRequest, SuspiciousOperation)


def api_error_response(http_status, code, message):
    return JsonResponse(
        {"success": False, "error": {"code": code, "message": message}},
        status=http_status,
    )


def _is_api(request):
    return request.path_info.startswith(API_PREFIX)


class ApiErrorMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if (
            _is_api(request)
            and response.status_code >= 400
            and not response.get("Content-Type", "").startswith("application/json")
        ):
            status_code = response.status_code
            new_response = api_error_response(
                status_code,
                _CODE_BY_STATUS.get(status_code, "ERROR"),
                _MESSAGE_BY_STATUS.get(status_code, MSG_INTERNAL_ERROR),
            )
            if status_code == 405 and response.has_header("Allow"):
                new_response["Allow"] = response["Allow"]
            return new_response
        return response

    def process_exception(self, request, exception):
        if not _is_api(request) or isinstance(exception, _HANDLED_BY_DJANGO):
            return None
        logger.exception("Error tak terduga di %s %s", request.method, request.path)
        return api_error_response(500, "INTERNAL_ERROR", MSG_INTERNAL_ERROR)
