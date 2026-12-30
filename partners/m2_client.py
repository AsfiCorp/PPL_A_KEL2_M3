"""Klien Modul 2 (Unit Usaha) untuk M3, kontrak K-02.

M3 mengambil daftar unit usaha dari `GET {M2_BASE_URL}/api/v1/unit-usaha`.
Endpoint itu publik (tanpa token) dan mengembalikan semua unit sekaligus.
Hanya unit dengan status `aktif` yang dipakai.

Daftar di-cache 10 menit. Kalau M2 gagal, M3 mencoba sekali lagi. Kalau
masih gagal, M3 memakai daftar terakhir yang berhasil (disimpan 7 hari) dan
kegagalan itu di-cache 15 detik, supaya halaman tidak menunggu timeout M2
berkali-kali.
"""
import json
import logging
import urllib.error
import urllib.request

from django.conf import settings
from django.core.cache import cache

logger = logging.getLogger(__name__)

CACHE_KEY = "m2:unit-usaha"
LIST_CACHE_SECONDS = 600
LAST_GOOD_KEY = "m2:unit-usaha:last-good"
LAST_GOOD_SECONDS = 7 * 24 * 60 * 60
FAILED_CACHE_SECONDS = 15
TIMEOUT_SECONDS = 6  # M2 di Railway biasanya menjawab 2–4 detik
ATTEMPTS = 2  # coba ulang sekali kalau gagal
FAILED = "failed"


class M2Unavailable(Exception):
    """M2 tidak bisa dihubungi atau menjawab di luar format yang disepakati."""


def _nama(value):
    """`kategori` dan `divisi` di M2 berupa objek {id, nama}."""
    if isinstance(value, dict):
        return value.get("nama")
    return None


def _clean(item):
    return {
        "id": item["id"],
        "kode": item.get("kode_unik"),
        "nama": item.get("nama"),
        "kategori": _nama(item.get("kategori")),
        "divisi": _nama(item.get("divisi")),
    }


def _fetch():
    if not settings.M2_BASE_URL:
        raise M2Unavailable("M2_BASE_URL kosong")
    req = urllib.request.Request(
        f"{settings.M2_BASE_URL.rstrip('/')}/api/v1/unit-usaha",
        headers={"Accept": "application/json"},
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as res:
            body = json.loads(res.read())
    except urllib.error.HTTPError as exc:
        raise M2Unavailable(f"M2 /unit-usaha membalas HTTP {exc.code}") from exc
    except urllib.error.URLError as exc:
        raise M2Unavailable(f"M2 /unit-usaha tidak bisa dihubungi ({exc.reason!r})") from exc
    except (TimeoutError, OSError) as exc:
        raise M2Unavailable(f"M2 /unit-usaha tidak bisa dihubungi ({exc!r})") from exc
    except ValueError as exc:  # JSON rusak
        raise M2Unavailable("Respons M2 /unit-usaha bukan JSON") from exc

    data = body.get("data") if isinstance(body, dict) else None
    if not isinstance(data, list):
        raise M2Unavailable("Respons M2 /unit-usaha tidak berisi daftar")
    return [
        _clean(item)
        for item in data
        if isinstance(item, dict) and isinstance(item.get("id"), int) and item.get("status") == "aktif"
    ]


def _fetch_with_retry():
    for attempt in range(1, ATTEMPTS + 1):
        try:
            return _fetch()
        except M2Unavailable as exc:
            if not settings.M2_BASE_URL or attempt == ATTEMPTS:
                raise
            logger.info("K-02 percobaan %s gagal, dicoba lagi: %s", attempt, exc)


def _fallback(exc):
    """Daftar terakhir yang berhasil, atau lempar M2Unavailable kalau belum ada."""
    last_good = cache.get(LAST_GOOD_KEY)
    if last_good is not None:
        return last_good
    raise exc


def list_unit_usaha():
    """Daftar unit usaha aktif dari M2, diurutkan menurut nama.

    Kalau M2 gagal, memakai daftar terakhir yang berhasil. Melempar
    M2Unavailable hanya kalau M2 gagal dan belum pernah ada daftar yang berhasil.
    """
    cached = cache.get(CACHE_KEY)
    if cached == FAILED:
        return _fallback(M2Unavailable("M2 baru saja gagal dihubungi"))
    if cached is not None:
        return cached

    try:
        units = sorted(_fetch_with_retry(), key=lambda u: (u["nama"] or "").lower())
    except M2Unavailable as exc:
        if settings.M2_BASE_URL:  # kosong = sengaja dimatikan (misalnya saat test)
            has_last_good = cache.get(LAST_GOOD_KEY) is not None
            logger.warning(
                "K-02 gagal setelah %s percobaan: %s%s", ATTEMPTS, exc,
                " (memakai daftar terakhir)" if has_last_good else "",
            )
        cache.set(CACHE_KEY, FAILED, FAILED_CACHE_SECONDS)
        return _fallback(exc)
    cache.set(CACHE_KEY, units, LIST_CACHE_SECONDS)
    cache.set(LAST_GOOD_KEY, units, LAST_GOOD_SECONDS)
    return units


def get_unit_usaha(unit_id):
    """Satu unit usaha aktif menurut id, atau None kalau tidak ada / tidak aktif.

    Melempar M2Unavailable kalau M2 tidak bisa dihubungi.
    """
    for unit in list_unit_usaha():
        if unit["id"] == unit_id:
            return unit
    return None


def unit_usaha_name(unit_id):
    """Nama unit usaha untuk tampilan. None kalau kosong, tidak dikenal, atau M2 mati."""
    if not unit_id:
        return None
    try:
        unit = get_unit_usaha(unit_id)
    except M2Unavailable:
        return None
    return unit["nama"] if unit else None
