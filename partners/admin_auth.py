"""Login halaman admin M3 memakai akun M1 (T25).

Token M1 disimpan di session M3 (cookie httpOnly) dan dicek ke `/me` setiap
halaman dibuka, dengan cache 5 menit yang sama seperti API. Ada dua cara masuk:

1. Dari portal M1 (/m3/...): browser sudah punya `auth_session` milik M1, jadi
   m1_session.js mengirim tokennya ke `admin-login/m1/`.
2. Langsung di domain M3: email dan password diteruskan server M3 ke
   `POST /auth/login` M1. Password tidak disimpan dan tidak dicatat di log.
"""
from functools import wraps

from django import forms
from django.contrib import messages
from django.contrib.auth.views import redirect_to_login
from django.shortcuts import redirect, render
from django.urls import reverse
from django.utils.http import url_has_allowed_host_and_scheme
from django.views.decorators.cache import never_cache
from django.views.decorators.debug import sensitive_post_parameters
from django.views.decorators.http import require_POST

from . import m1_client
from .authentication import (
    M3_PERMISSIONS,
    MSG_FORBIDDEN,
    MSG_M1_UNAVAILABLE,
    MSG_UNAUTHENTICATED,
    user_from_token,
)

SESSION_TOKEN = "m1_token"
SESSION_FROM_M3_LOGIN = "m1_login_di_m3"
SESSION_SECONDS = 8 * 60 * 60  # sama dengan masa berlaku token M1

MSG_LOGIN_SALAH = "Email atau kata sandi salah."
MSG_BUKAN_ADMIN = "Akun ini tidak memiliki akses administrator."


class AdminLoginForm(forms.Form):
    username = forms.CharField(label="Email", max_length=255, widget=forms.TextInput(attrs={
        "autocomplete": "username", "placeholder": "nama@perusahaan.com", "autofocus": True,
    }))
    password = forms.CharField(label="Kata sandi", strip=False, widget=forms.PasswordInput(attrs={
        "autocomplete": "current-password", "placeholder": "Masukkan kata sandi",
    }))


def current_admin(request):
    """Pengguna M1 dari session, atau None. Bisa melempar M1Unavailable."""
    token = request.session.get(SESSION_TOKEN)
    return user_from_token(token) if token else None


def _is_m3_admin(user):
    return user is not None and bool(user.permissions & M3_PERMISSIONS)


def _start_session(request, token, from_m3_login):
    """Simpan token kalau pemiliknya admin M3. Kembalikan pesan error atau None."""
    user = user_from_token(token)
    if user is None:
        return MSG_UNAUTHENTICATED
    if not _is_m3_admin(user):
        return MSG_BUKAN_ADMIN
    request.session.flush()
    request.session[SESSION_TOKEN] = token
    request.session[SESSION_FROM_M3_LOGIN] = from_m3_login
    remember = not from_m3_login or request.POST.get("remember_me") == "on"
    request.session.set_expiry(SESSION_SECONDS if remember else 0)
    return None


def _next_url(request):
    url = request.POST.get("next") or request.GET.get("next") or ""
    if url_has_allowed_host_and_scheme(url, {request.get_host()}, request.is_secure()):
        return url
    return reverse("partner_ui:admin-dashboard")


def _login_page(request, form=None, auto_login=False):
    return render(request, "partners/admin_login.html", {
        "form": form or AdminLoginForm(),
        "next": request.POST.get("next") or request.GET.get("next") or "",
        "auto_login": auto_login,
    })


def _login_error(request, message, form=None):
    if form is None:
        form = AdminLoginForm(data={})
        form.full_clean()
        form.errors.clear()
    form.add_error(None, message)
    return _login_page(request, form)


@sensitive_post_parameters("password")
@never_cache
def admin_login(request):
    if request.method != "POST":
        try:
            if _is_m3_admin(current_admin(request)):
                return redirect("partner_ui:admin-dashboard")
        except m1_client.M1Unavailable:
            return _login_error(request, MSG_M1_UNAVAILABLE)
        # Setelah Keluar, jangan langsung masuk lagi memakai sesi portal M1.
        return _login_page(request, auto_login="keluar" not in request.GET)

    form = AdminLoginForm(request.POST)
    if not form.is_valid():
        return _login_page(request, form)
    try:
        token = m1_client.login(form.cleaned_data["username"].strip(), form.cleaned_data["password"])
        error = _start_session(request, token, True) if token else MSG_LOGIN_SALAH
    except m1_client.M1Unavailable:
        error = MSG_M1_UNAVAILABLE
    if error:
        return _login_error(request, error, form)
    return redirect(_next_url(request))


@sensitive_post_parameters("token")
@never_cache
@require_POST
def admin_login_m1(request):
    """Masuk memakai token portal M1 yang dikirim m1_session.js."""
    try:
        error = _start_session(request, request.POST.get("token", "").strip(), False)
    except m1_client.M1Unavailable:
        error = MSG_M1_UNAVAILABLE
    if error:
        return _login_error(request, error)
    return redirect(_next_url(request))


@never_cache
@require_POST
def admin_logout(request):
    token = request.session.get(SESSION_TOKEN)
    # Token dari portal M1 dipakai bersama modul lain, jadi tidak dicabut dari sini.
    if token and request.session.get(SESSION_FROM_M3_LOGIN):
        m1_client.logout(token)
    request.session.flush()
    return redirect(f"{reverse('partner_ui:admin-login')}?keluar=1")


def error_page(request, status, message):
    return render(request, "partners/admin_error.html", {
        "page_title": "Halaman tidak bisa dibuka", "error_message": message,
        "admin_name": getattr(getattr(request, "m1_user", None), "name", "") or "Administrator",
    }, status=status)


def session_expired(request):
    request.session.flush()
    messages.error(request, MSG_UNAUTHENTICATED)
    # URL aksi hanya menerima POST, jadi tidak dipakai sebagai tujuan setelah login.
    if request.method == "GET":
        return redirect_to_login(request.get_full_path(), reverse("partner_ui:admin-login"))
    return redirect("partner_ui:admin-login")


def admin_page(slug=None):
    """Wajib login M1. Dengan `slug`, hak akses itu wajib ada (tanpa slug, API yang memeriksa)."""
    def decorator(view):
        @wraps(view)
        @never_cache
        def wrapper(request, *args, **kwargs):
            try:
                user = current_admin(request)
            except m1_client.M1Unavailable:
                return error_page(request, 503, MSG_M1_UNAVAILABLE)
            if user is None:
                return session_expired(request)
            request.m1_user = user
            if slug and not user.has_m3_permission(slug):
                return error_page(request, 403, MSG_FORBIDDEN)
            return view(request, *args, **kwargs)
        return wrapper
    return decorator
