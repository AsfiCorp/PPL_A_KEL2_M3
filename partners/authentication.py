"""Login M1 di backend M3 dan hak akses admin M3 (T21).

Cara pakai di view:
    class AdminPartnerListView(M3AdminAPIView):       # login + wajib punya slug ini
        required_permission = PERM_VENDOR_VIEW
    class AppealView(M1AuthAPIView):                   # login opsional (banding publik)
        permission_classes = [AllowAny]

Jangan memakai SessionAuthentication di endpoint ini: token dikirim lewat
header Authorization, bukan cookie, jadi tidak perlu CSRF.
"""
from rest_framework import authentication, exceptions, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView, exception_handler

from .m1_client import M1Unavailable, get_me

# Hak akses admin M3 (Kontrak Slug RBAC M1 v1.1). Dibuat dan dipasang ke role di M1.
PERM_VENDOR_VIEW = "partner.vendor.view"
PERM_VENDOR_APPROVE = "partner.vendor.approve"
PERM_VENDOR_REJECT = "partner.vendor.reject"
PERM_VENDOR_SUSPEND = "partner.vendor.suspend"
PERM_VENDOR_ACTIVATE = "partner.vendor.activate"
PERM_PARTNERSHIP_MANAGE = "partner.partnership.manage"
M3_PERMISSIONS = frozenset({
    PERM_VENDOR_VIEW, PERM_VENDOR_APPROVE, PERM_VENDOR_REJECT,
    PERM_VENDOR_SUSPEND, PERM_VENDOR_ACTIVATE, PERM_PARTNERSHIP_MANAGE,
})

MSG_UNAUTHENTICATED = "Sesi tidak valid atau telah berakhir, silakan login kembali"
MSG_FORBIDDEN = "Anda tidak memiliki akses untuk melakukan aksi ini"
MSG_M1_UNAVAILABLE = "Layanan login sedang tidak dapat dihubungi. Coba lagi beberapa saat."


class M1ServiceUnavailable(exceptions.APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_code = "M1_UNAVAILABLE"
    default_detail = MSG_M1_UNAVAILABLE


class M1User:
    """Pengguna hasil `/me` M1. Tidak disimpan di database M3."""

    is_authenticated = True
    is_anonymous = False

    def __init__(self, me):
        self.me = me
        self.user_id = me["user_id"]
        self.pk = self.id = self.user_id
        self.name = me.get("name")
        self.role = me.get("role")
        self.partner_id = me.get("partner_id")
        self.unit_usaha_id = me.get("unit_usaha_id")
        self.is_super_admin = bool(me.get("is_super_admin"))
        slugs = me.get("permissions")
        self.permissions = frozenset(
            s for s in slugs if isinstance(s, str)
        ) if isinstance(slugs, list) else frozenset()

    def has_m3_permission(self, slug):
        return bool(slug) and slug in self.permissions

    @property
    def is_partner(self):
        return self.partner_id is not None

    def __str__(self):
        return f"M1User({self.user_id})"


def user_from_token(token):
    """M1User pemilik token, atau None kalau token ditolak M1. Bisa melempar M1Unavailable."""
    me = get_me(token)
    return None if me is None else M1User(me)


class M1TokenAuthentication(authentication.BaseAuthentication):
    keyword = "Bearer"

    def authenticate(self, request):
        header = request.headers.get("Authorization", "")
        if not header:
            return None  # tanpa token: permission yang memutuskan (401 kalau wajib login)
        parts = header.split()
        if len(parts) != 2 or parts[0] != self.keyword:
            raise exceptions.AuthenticationFailed(MSG_UNAUTHENTICATED)
        token = parts[1]
        try:
            user = user_from_token(token)
        except M1Unavailable:
            raise M1ServiceUnavailable()
        if user is None:
            raise exceptions.AuthenticationFailed(MSG_UNAUTHENTICATED)
        return (user, token)

    def authenticate_header(self, request):
        return self.keyword  # supaya DRF membalas 401, bukan 403


class HasM3Permission(permissions.BasePermission):
    """Slug `required_permission` milik view harus ada di `permissions` dari `/me` M1.

    View tanpa `required_permission` selalu ditolak, supaya tidak ada API admin
    yang terbuka karena lupa diisi.
    """

    message = MSG_FORBIDDEN

    def has_permission(self, request, view):
        user = request.user
        if not getattr(user, "is_authenticated", False):
            raise exceptions.NotAuthenticated(MSG_UNAUTHENTICATED)
        check = getattr(user, "has_m3_permission", None)
        return bool(check and check(getattr(view, "required_permission", None)))


_CODE_BY_STATUS = {
    400: "BAD_REQUEST",
    401: "UNAUTHENTICATED",
    403: "FORBIDDEN",
    404: "NOT_FOUND",
    405: "METHOD_NOT_ALLOWED",
    409: "CONFLICT",
    415: "UNSUPPORTED_MEDIA_TYPE",
    422: "VALIDATION_ERROR",
    429: "TOO_MANY_REQUESTS",
    500: "INTERNAL_ERROR",
    503: "M1_UNAVAILABLE",
}

MSG_BAD_REQUEST = "Format data yang dikirim tidak valid."
MSG_METHOD_NOT_ALLOWED = "Metode tidak diizinkan untuk alamat ini."
MSG_UNSUPPORTED_MEDIA_TYPE = "Jenis data yang dikirim tidak didukung. Gunakan JSON atau form-data."
MSG_NOT_FOUND = "Alamat API tidak ditemukan."
MSG_INTERNAL_ERROR = "Terjadi kesalahan di server. Coba lagi beberapa saat."

# Pesan bawaan framework diganti agar seragam dan mudah dipahami pengguna.
_MESSAGE_BY_EXCEPTION = (
    (exceptions.ParseError, MSG_BAD_REQUEST),
    (exceptions.MethodNotAllowed, MSG_METHOD_NOT_ALLOWED),
    (exceptions.UnsupportedMediaType, MSG_UNSUPPORTED_MEDIA_TYPE),
)


def _first_message(value):
    if isinstance(value, (list, tuple)):
        return _first_message(value[0]) if value else ""
    if isinstance(value, dict):
        return _first_message(next(iter(value.values()), ""))
    return str(value)


def m3_exception_handler(exc, context):
    """Ubah error DRF ke amplop M1/M3: {success: false, error: {code, message[, fields]}}."""
    if isinstance(exc, exceptions.NotAuthenticated):
        auth_header = getattr(exc, "auth_header", None)
        exc = exceptions.NotAuthenticated(MSG_UNAUTHENTICATED)
        if auth_header:
            exc.auth_header = auth_header

    response = exception_handler(exc, context)
    if response is None:
        return None

    if isinstance(exc, exceptions.ValidationError):
        response.status_code = 422
        fields = response.data if isinstance(response.data, dict) else {"non_field_errors": response.data}
        error = {
            "code": "VALIDATION_ERROR",
            "message": "Data yang dikirim tidak valid",
            "fields": {k: _first_message(v) for k, v in fields.items()},
        }
    else:
        code = _CODE_BY_STATUS.get(response.status_code) or str(
            getattr(exc, "default_code", "ERROR")
        ).upper()
        message = next((msg for cls, msg in _MESSAGE_BY_EXCEPTION if isinstance(exc, cls)), None)
        error = {
            "code": code,
            "message": message or _first_message(getattr(exc, "detail", "")) or str(exc),
        }

    response.data = {"success": False, "error": error}
    return response


class M1AuthAPIView(APIView):
    """Dasar view yang membaca login M1. Error memakai amplop M3."""

    authentication_classes = [M1TokenAuthentication]
    permission_classes = [permissions.IsAuthenticated]

    def get_exception_handler(self):
        return m3_exception_handler

    def permission_denied(self, request, message=None, code=None):
        if request.authenticators and not request.successful_authenticator:
            raise exceptions.NotAuthenticated(MSG_UNAUTHENTICATED)
        raise exceptions.PermissionDenied(detail=message or MSG_FORBIDDEN, code=code)


class M3AdminAPIView(M1AuthAPIView):
    """Dasar view admin M3: wajib login M1 dan punya hak akses `required_permission`."""

    permission_classes = [HasM3Permission]
    required_permission = None


def success(data=None, message=None, status_code=status.HTTP_200_OK, **extra):
    body = {"success": True}
    if message:
        body["message"] = message
    if data is not None:
        body["data"] = data
    body.update(extra)
    return Response(body, status=status_code)
