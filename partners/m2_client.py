"""Klien Modul 2 (Unit Usaha) untuk M3, kontrak K-02.

M3 mengambil daftar unit usaha dari `GET {M2_BASE_URL}/api/v1/unit-usaha`.
Endpoint itu publik (tanpa token) dan mengembalikan semua unit sekaligus.
Hanya unit dengan status `aktif` yang dipakai.

Daftar di-cache 10 menit. Kalau M2 gagal dihubungi, kegagalan itu di-cache
1 menit, supaya halaman yang menampilkan banyak partner tidak menunggu
timeout M2 berkali-kali.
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
FAILED_CACHE_SECONDS = 60
TIMEOUT_SECONDS = 8  # M2 di Railway biasanya menjawab 2–4 detik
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
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise M2Unavailable("M2 /unit-usaha tidak bisa dihubungi") from exc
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


def list_unit_usaha():
    """Daftar unit usaha aktif dari M2, diurutkan menurut nama.

    Melempar M2Unavailable kalau M2 mati atau baru saja gagal (1 menit terakhir).
    """
    cached = cache.get(CACHE_KEY)
    if cached == FAILED:
        raise M2Unavailable("M2 baru saja gagal dihubungi")
    if cached is not None:
        return cached

    try:
        units = sorted(_fetch(), key=lambda u: (u["nama"] or "").lower())
    except M2Unavailable as exc:
        if settings.M2_BASE_URL:  # kosong = sengaja dimatikan (misalnya saat test)
            logger.warning("K-02 gagal: %s", exc)
        cache.set(CACHE_KEY, FAILED, FAILED_CACHE_SECONDS)
        raise
    cache.set(CACHE_KEY, units, LIST_CACHE_SECONDS)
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
