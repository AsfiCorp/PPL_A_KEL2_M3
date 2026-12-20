"""Login halaman admin M3 lewat M1 (T25). M3 tidak punya form login sendiri.

Admin login di portal M1, lalu membuka /m3/... di domain yang sama. m1_session.js
membaca `auth_session` milik M1 dan mengirim tokennya ke `admin-login/m1/`. Kalau
sesi M1 tidak ada, admin diarahkan ke halaman login M1.

Token disimpan di session M3 (cookie httpOnly) dan dicek ke `/me` setiap halaman
dibuka, dengan cache 5 menit yang sama seperti API.
"""
from functools import wraps

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_POST, require_safe

from . import m1_client
from .authentication import (
    M3_PERMISSIONS,
    MSG_FORBIDDEN,
    MSG_M1_UNAVAILABLE,
    MSG_UNAUTHENTICATED,
    user_from_token,
)

SESSION_TOKEN = "m1_token"
SESSION_SECONDS = 8 * 60 * 60  # sama dengan masa berlaku token M1

MSG_BUKAN_ADMIN = "Akun ini tidak memiliki akses administrator."


def current_admin(request):
    """Pengguna M1 dari session, atau None. Bisa melempar M1Unavailable."""
    token = request.session.get(SESSION_TOKEN)
    return user_from_token(token) if token else None


def _is_m3_admin(user):
    return user is not None and bool(user.permissions & M3_PERMISSIONS)


def _start_session(request, token):
    """Simpan token kalau pemiliknya admin M3. Kembalikan pesan error atau None."""
    user = user_from_token(token)
    if user is None:
        return MSG_UNAUTHENTICATED
    if not _is_m3_admin(user):
        return MSG_BUKAN_ADMIN
    request.session.flush()
    request.session[SESSION_TOKEN] = token
    request.session.set_expiry(SESSION_SECONDS)
    return None


def _next_url(request):
    url = request.POST.get("next") or ""
    if url_has_allowed_host_and_scheme(url, {request.get_host()}, request.is_secure()):
        return url
    return reverse("partner_ui:admin-dashboard")


def _m1_url(path):
    return f"{settings.M1_PORTAL_URL}{path}"


def _login_page(request, mode="masuk", error=""):
    """Halaman perantara ke M1. `mode` dibaca m1_session.js: masuk, keluar, atau error."""
    return render(request, "partners/admin_login.html", {
        "mode": mode,
        "error_message": error,
        "m1_login_url": _m1_url("/login"),
        "next": request.POST.get("next") or request.GET.get("next") or "",
    })


@never_cache
@require_safe
def admin_login(request):
    try:
        if _is_m3_admin(current_admin(request)):
            return redirect("partner_ui:admin-dashboard")
    except m1_client.M1Unavailable:
        return _login_page(request, "error", MSG_M1_UNAVAILABLE)
    return _login_page(request)


@sensitive_post_parameters("token")
@never_cache
@require_POST
def admin_login_m1(request):
    """Masuk memakai token portal M1 yang dikirim m1_session.js."""
    try:
        error = _start_session(request, request.POST.get("token", "").strip())
    except m1_client.M1Unavailable:
        error = MSG_M1_UNAVAILABLE
    if error:
        # Tidak diarahkan otomatis: token yang sama akan ditolak lagi dan berputar terus.
        return _login_page(request, "error", error)
    return redirect(_next_url(request))


@never_cache
@require_POST
def admin_logout(request):
    """Keluar dari M3 dan M1, sesuai panduan M1: `auth_session` ikut dihapus di browser."""
    token = request.session.get(SESSION_TOKEN)
    if token:
        m1_client.logout(token)
    request.session.flush()
    return _login_page(request, "keluar")


def error_page(request, status, message):
    return render(request, "partners/admin_error.html", {
        "page_title": "Halaman tidak bisa dibuka", "error_message": message,
        "admin_name": getattr(getattr(request, "m1_user", None), "name", "") or "Administrator",
    }, status=status)


def session_expired(request):
    request.session.flush()
    if request.method == "GET":
        return redirect_to_login(request.get_full_path(), reverse("partner_ui:admin-login"))
    # URL aksi hanya menerima POST, jadi tidak dipakai sebagai tujuan setelah login.
    messages.error(request, MSG_UNAUTHENTICATED)
    return redirect("partner_ui:admin-login")


def admin_page(slug=None):
    """Wajib login M1. Dengan `slug`, hak akses itu wajib ada (tanpa slug, API yang memeriksa)."""
    def decorator(view):
        @wraps(view)
        @never_cache
        def wrapper(request, *args, **kwargs):
            request.m1_dashboard_url = _m1_url("/profile")
            try:
                user = current_admin(request)
            except m1_client.M1Unavailable:
                return error_page(request, 503, MSG_M1_UNAVAILABLE)
            if user is None:
                return session_expired(request)
            request.m1_user = user
            if user.is_super_admin:
                request.m1_dashboard_url = _m1_url("/admin")
            if slug and not user.has_m3_permission(slug):
                return error_page(request, 403, MSG_FORBIDDEN)
            return view(request, *args, **kwargs)
        return wrapper
    return decorator
