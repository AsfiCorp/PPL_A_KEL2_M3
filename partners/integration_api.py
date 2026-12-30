"""API untuk modul lain (T24).

    GET /api/m3/v1/partners/me/status   status partner yang login, untuk guard.js di halaman M4
    GET /api/m3/v1/dashboard-summary    K-03: jumlah partner per status, untuk dashboard M2
    GET|POST /api/m3/v1/internal/events/retry   kirim ulang event M5 yang tertunda (jadwal, CRON_SECRET)

Keduanya tidak mengirim NIK, berkas, atau data pribadi lain.
"""
import hmac
from datetime import date

from django.conf import settings
from django.db.models import Count
from rest_framework import status as http
from rest_framework.permissions import AllowAny
from rest_framework.views import APIView

from . import events

from .admin_api import MSG_NOT_FOUND, error_response, normalize_status
from .authentication import M1AuthAPIView, m3_exception_handler, success
from .models import Partner, PartnerAppeal
from .suspension import current_suspension_log

TERVERIFIKASI = Partner.StatusPendaftaran.TERVERIFIKASI
DITANGGUHKAN = Partner.StatusPendaftaran.DITANGGUHKAN

# guard.js hanya berjalan di portal M1, jadi path banding selalu lewat /m3.
APPEAL_PATH = "/m3/banding"

MSG_BUKAN_PARTNER = "Akun ini bukan akun partner."
MSG_TANGGAL_INVALID = "Format tanggal harus YYYY-MM-DD."
MSG_RENTANG_INVALID = "Tanggal awal tidak boleh setelah tanggal akhir."
MSG_UNIT_INVALID = "unit_usaha_id harus berupa angka."
MSG_CRON_DITOLAK = "Kunci jadwal tidak valid."


# ---------------------------------------------------------------------------
# GET /partners/me/status
# ---------------------------------------------------------------------------

def _status_banding(partner):
    """belum_ada, menunggu, atau ditolak untuk penangguhan yang sedang berjalan."""
    log = current_suspension_log(partner)
    appeals = partner.appeals.all()
    if log is not None:
        appeals = appeals.filter(penangguhan_log=log)
    last = appeals.order_by("-created_at", "-id").first()
    if last is None or last.status == PartnerAppeal.Status.DITERIMA:
        return "belum_ada"
    return last.status


class PartnerMeStatusView(M1AuthAPIView):
    """Status partner yang sedang login. Partner dikenali dari `partner_id` di /me."""

    def get(self, request):
        partner_id = request.user.partner_id
        if partner_id is None:
            return error_response(http.HTTP_403_FORBIDDEN, "FORBIDDEN", MSG_BUKAN_PARTNER)
        partner = Partner.objects.filter(pk=partner_id).first()
        if partner is None:
            return error_response(http.HTTP_404_NOT_FOUND, "NOT_FOUND", MSG_NOT_FOUND)

        status = normalize_status(partner.status)
        ditangguhkan = status == DITANGGUHKAN
        return success({
            "partner_id": partner.pk,
            "nama_usaha": partner.nama_usaha,
            "status": status,
            "boleh_beraktivitas": status == TERVERIFIKASI,
            "alasan_penangguhan": partner.alasan_penangguhan if ditangguhkan else None,
            "status_banding": _status_banding(partner) if ditangguhkan else None,
            "appeal_url": APPEAL_PATH,
        })


# ---------------------------------------------------------------------------
# GET /dashboard-summary (K-03)
# ---------------------------------------------------------------------------

def _date_param(params, name, fields):
    raw = params.get(name)
    if raw in (None, ""):
        return None
    try:
        return date.fromisoformat(raw)
    except ValueError:
        fields[name] = MSG_TANGGAL_INVALID
        return None


class DashboardSummaryView(M1AuthAPIView):
    """Jumlah partner per status. Format mengikuti GET /api/m4/v1/dashboard-summary.

    Wajib login M1 (pengguna mana pun). Hanya berisi angka, tanpa data pribadi.
    """

    def get(self, request):
        params = request.query_params
        fields = {}
        dari = _date_param(params, "from", fields)
        sampai = _date_param(params, "to", fields)
        if dari and sampai and dari > sampai:
            fields["from"] = MSG_RENTANG_INVALID

        unit = params.get("unit_usaha_id")
        if unit not in (None, ""):
            try:
                unit = int(unit)
            except ValueError:
                fields["unit_usaha_id"] = MSG_UNIT_INVALID
        else:
            unit = None

        if fields:
            return error_response(422, "VALIDATION_ERROR", next(iter(fields.values())), fields=fields)

        qs = Partner.objects.all()
        if dari:
            qs = qs.filter(created_at__date__gte=dari)
        if sampai:
            qs = qs.filter(created_at__date__lte=sampai)
        if unit is not None:
            qs = qs.filter(unit_usaha_id=unit)

        counts = {value: 0 for value in Partner.StatusPendaftaran.values}
        for row in qs.order_by().values("status").annotate(n=Count("id")):
            key = normalize_status(row["status"])
            if key in counts:
                counts[key] += row["n"]

        return success({
            "total_partners": sum(counts.values()),
            "total_pending": counts[Partner.StatusPendaftaran.PENDING],
            "total_terverifikasi": counts[TERVERIFIKASI],
            "total_ditolak": counts[Partner.StatusPendaftaran.DITOLAK],
            "total_ditangguhkan": counts[DITANGGUHKAN],
        })


class EventRetryView(APIView):
    """GET|POST /api/m3/v1/internal/events/retry: kirim ulang event M5 yang jadwalnya lewat.

    Dipanggil penjadwal (Vercel Cron atau layanan cron lain) dengan header
    `Authorization: Bearer <CRON_SECRET>`. Kalau CRON_SECRET kosong, endpoint selalu menolak.
    """

    authentication_classes = []
    permission_classes = [AllowAny]

    def get_exception_handler(self):
        return m3_exception_handler

    def _authorized(self, request):
        secret = settings.CRON_SECRET
        given = request.headers.get("Authorization", "")
        return bool(secret) and hmac.compare_digest(given.encode(), f"Bearer {secret}".encode())

    def get(self, request):
        if not self._authorized(request):
            return error_response(http.HTTP_401_UNAUTHORIZED, "UNAUTHENTICATED", MSG_CRON_DITOLAK)
        return success(events.retry_due())

    post = get
