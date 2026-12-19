"""Klien Modul 1 (Auth & Akun) untuk M3 (T21).

M3 tidak memverifikasi JWT M1 sendiri. Token dicek dengan menanyakannya ke
`GET /api/m1/v1/me`, karena hanya M1 yang tahu token yang sudah logout
(denylist) dan M3 tidak perlu menyimpan JWT_SECRET milik M1.

Hasil `/me` di-cache 5 menit per token, dan token yang ditolak M1 di-cache
1 menit, supaya M1 tidak ditanya di setiap request (Panduan API Bersama bab 2).
"""
import hashlib
import json
import urllib.error
import urllib.request

from django.conf import settings
from django.core.cache import cache

ME_CACHE_SECONDS = 300
INVALID_CACHE_SECONDS = 60
TIMEOUT_SECONDS = 5


class M1Unavailable(Exception):
    """M1 tidak bisa dihubungi atau menjawab di luar format yang disepakati."""


def _cache_key(token):
    # Token tidak pernah disimpan apa adanya, hanya hash-nya.
    return "m1me:" + hashlib.sha256(token.encode()).hexdigest()


def get_me(token):
    """Kembalikan isi `data` dari `/me`, atau None kalau token tidak sah.

    Melempar M1Unavailable kalau M1 mati, timeout, atau membalas selain 200/401.
    """
    if not token:
        return None

    key = _cache_key(token)
    cached = cache.get(key)
    if cached is not None:
        return cached or None  # False = token pernah ditolak M1

    req = urllib.request.Request(
        f"{settings.M1_BASE_URL.rstrip('/')}/api/m1/v1/me",
        headers={"Authorization": f"Bearer {token}", "Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as res:
            body = json.loads(res.read())
    except urllib.error.HTTPError as exc:
        if exc.code == 401:
            cache.set(key, False, INVALID_CACHE_SECONDS)
            return None
        raise M1Unavailable(f"M1 /me membalas HTTP {exc.code}") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise M1Unavailable("M1 /me tidak bisa dihubungi") from exc
    except ValueError as exc:  # JSON rusak
        raise M1Unavailable("Respons M1 /me bukan JSON") from exc

    data = body.get("data") if isinstance(body, dict) else None
    if not isinstance(data, dict) or "user_id" not in data:
        raise M1Unavailable("Respons M1 /me tidak berisi data pengguna")

    cache.set(key, data, ME_CACHE_SECONDS)
    return data


# ---------------------------------------------------------------------------
# Akun partner di M1 (T22): dibuat saat admin M3 menyetujui pendaftaran.
# POST /users memakai X-Service-Key milik M3 (env M3_SERVICE_KEY), karena M1
# hanya menerima kunci itu atau token Super Admin. Selama kunci belum diisi,
# token admin yang sedang login diteruskan (hanya berhasil untuk Super Admin).
# ---------------------------------------------------------------------------

class M1RequestError(Exception):
    """M1 menjawab dengan error. `status` = kode HTTP, `code` = error.code M1."""

    def __init__(self, status, code=None, message=None):
        super().__init__(f"M1 membalas HTTP {status} {code or ''}".strip())
        self.status = status
        self.code = code
        self.message = message


def _m1_json(method, path, token=None, payload=None, service_key=None):
    url = f"{settings.M1_BASE_URL.rstrip('/')}/api/m1/v1{path}"
    data = json.dumps(payload).encode() if payload is not None else None
    headers = {"Accept": "application/json"}
    if service_key:
        # Kunci antar-server. Jangan dicatat di log dan jangan dikirim ke browser.
        headers["X-Service-Key"] = service_key
    elif token:
        headers["Authorization"] = f"Bearer {token}"
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as res:
            return json.loads(res.read() or b"{}")
    except urllib.error.HTTPError as exc:
        code = message = None
        try:
            err = json.loads(exc.read() or b"{}").get("error") or {}
            code, message = err.get("code"), err.get("message")
        except (ValueError, AttributeError):
            pass
        raise M1RequestError(exc.code, code, message) from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise M1Unavailable(f"M1 {path} tidak bisa dihubungi") from exc
    except ValueError as exc:
        raise M1Unavailable(f"Respons M1 {path} bukan JSON") from exc


def login(email, password):
    """`POST /auth/login`. Kembalikan access_token, atau None kalau email/password salah."""
    try:
        body = _m1_json("POST", "/auth/login", payload={"email": email, "password": password})
    except M1RequestError as exc:
        if exc.status in (400, 401, 422):
            return None
        raise M1Unavailable(f"M1 /auth/login membalas HTTP {exc.status}") from exc
    data = body.get("data") if isinstance(body, dict) else None
    token = data.get("access_token") if isinstance(data, dict) else None
    if not token:
        raise M1Unavailable("Respons M1 /auth/login tidak berisi token")
    return token


def logout(token):
    """Cabut token di M1. Kegagalan diabaikan: session M3 tetap dihapus."""
    cache.set(_cache_key(token), False, ME_CACHE_SECONDS)
    try:
        _m1_json("POST", "/auth/sessions/logout", token)
    except (M1RequestError, M1Unavailable):
        pass


def create_user(token, payload):
    """`POST /api/m1/v1/users`. Kembalikan `data` akun baru (berisi `id`).

    Memakai X-Service-Key kalau `M3_SERVICE_KEY` diisi, kalau tidak memakai `token`.
    """
    service_key = getattr(settings, "M3_SERVICE_KEY", "")
    body = _m1_json("POST", "/users", token, payload, service_key=service_key)
    data = body.get("data") if isinstance(body, dict) else None
    if not isinstance(data, dict) or "id" not in data:
        raise M1Unavailable("Respons M1 /users tidak berisi id akun")
    return data


def find_user_by_partner(token, partner_id):
    """`GET /api/m1/v1/users?partner_id=`. Kembalikan akun pertama, atau None."""
    body = _m1_json("GET", f"/users?partner_id={int(partner_id)}", token)
    data = body.get("data") if isinstance(body, dict) else None
    if isinstance(data, list) and data and isinstance(data[0], dict) and "id" in data[0]:
        return data[0]
    return None
