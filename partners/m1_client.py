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
