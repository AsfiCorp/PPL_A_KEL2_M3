"""API publik M3-US4 (T23): banding partner dan laporan pembeli.

    GET  /api/m3/v1/appeals/form          data halaman /m3/banding
    POST /api/m3/v1/appeals               ajukan banding
    POST /api/m3/v1/partners/{id}/reports laporan pembeli dari halaman lapor M3 (link footer M5)

Banding: partner dikenali dari token link email (tanpa login) atau Bearer token M1
(dari layar penangguhan di M4). Laporan: tanpa login; IP tidak disimpan, hanya HMAC.
"""
import hashlib
import hmac
from datetime import timedelta

from django.conf import settings
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import URLValidator
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import permissions
from rest_framework import status as http
from rest_framework.views import APIView

from . import emails
from .admin_api import (
    MSG_NOT_FOUND,
    error_response,
    normalize_status,
    serialize_appeal,
)
from .authentication import MSG_FORBIDDEN, MSG_UNAUTHENTICATED, M1AuthAPIView, success
from .models import Partner, PartnerAppeal, PartnerReport
from .suspension import current_suspension_log, read_appeal_token

MSG_LINK_INVALID = "Link banding tidak valid. Gunakan link dari email penangguhan."
MSG_LINK_EXPIRED = "Link banding sudah tidak berlaku. Gunakan link dari email penangguhan terbaru."
MSG_NOT_SUSPENDED = "Usaha Anda tidak sedang ditangguhkan."
MSG_APPEAL_PENDING = "Banding sebelumnya masih diproses."
MSG_ISI_BANDING_WAJIB = "Isi banding wajib diisi."
MSG_LINK_BUKTI_INVALID = "Link bukti harus berupa alamat web yang valid (diawali http:// atau https://)."
MSG_APPEAL_SENT = "Banding terkirim. Mohon tunggu keputusan admin."

MSG_KATEGORI_WAJIB = "Pilih kategori laporan."
MSG_KETERANGAN_WAJIB = "Keterangan wajib diisi untuk kategori Lainnya."
MSG_KETERANGAN_PANJANG = "Keterangan maksimal 500 karakter."
MSG_REPORT_DUPLICATE = "Anda sudah melaporkan toko ini hari ini."
MSG_TOO_MANY_REPORTS = "Terlalu banyak laporan. Coba lagi nanti."
MSG_REPORT_SENT = "Terima kasih, laporan Anda sudah kami terima."

KETERANGAN_MAX = 500
LINK_BUKTI_MAX = 500


def _body(request):
    return request.data if hasattr(request.data, "get") else {}


# ---------------------------------------------------------------------------
# Banding
# ---------------------------------------------------------------------------

def _resolve_partner(request, token):
    """Cari partner dari token link email atau Bearer M1. Kembalikan (partner, error_response)."""
    if token:
        parsed = read_appeal_token(token)
        if parsed is None:
            return None, error_response(http.HTTP_401_UNAUTHORIZED, "UNAUTHENTICATED", MSG_LINK_INVALID)
        partner_id, log_id = parsed
        partner = Partner.objects.filter(pk=partner_id).first()
        if partner is None:
            return None, error_response(http.HTTP_404_NOT_FOUND, "NOT_FOUND", MSG_NOT_FOUND)
        log = current_suspension_log(partner)
        if log is not None and log.pk != log_id:
            # Partner ditangguhkan lagi: link dari penangguhan lama tidak berlaku.
            return None, error_response(http.HTTP_401_UNAUTHORIZED, "UNAUTHENTICATED", MSG_LINK_EXPIRED)
        return partner, None

    user = request.user
    if not getattr(user, "is_authenticated", False):
        return None, error_response(http.HTTP_401_UNAUTHORIZED, "UNAUTHENTICATED", MSG_UNAUTHENTICATED)
    if getattr(user, "partner_id", None) is None:
        return None, error_response(http.HTTP_403_FORBIDDEN, "FORBIDDEN", MSG_FORBIDDEN)
    partner = Partner.objects.filter(pk=user.partner_id).first()
    if partner is None:
        return None, error_response(http.HTTP_404_NOT_FOUND, "NOT_FOUND", MSG_NOT_FOUND)
    return partner, None


class _AppealBaseView(M1AuthAPIView):
    """Login opsional: tanpa Bearer tetap boleh, asal membawa token link email."""

    permission_classes = [permissions.AllowAny]


class AppealFormView(_AppealBaseView):
    """GET /api/m3/v1/appeals/form?token=...

    Kalau partner sudah tidak ditangguhkan, `status` menunjukkan status terbaru
    sehingga halaman bisa menampilkan pesan bahwa usaha sudah aktif.
    """

    def get(self, request):
        partner, error = _resolve_partner(request, request.query_params.get("token"))
        if error is not None:
            return error
        last = partner.appeals.select_related("partner").order_by("-created_at", "-id").first()
        status = normalize_status(partner.status)
        return success({
            "partner_id": partner.pk,
            "nama_usaha": partner.nama_usaha,
            "status": status,
            "alasan_penangguhan": partner.alasan_penangguhan if status == "ditangguhkan" else None,
            "banding_terakhir": serialize_appeal(last) if last else None,
        })


class AppealCreateView(_AppealBaseView):
    """POST /api/m3/v1/appeals, body {token?, isi_banding, link_bukti?}."""

    def post(self, request):
        body = _body(request)
        token = body.get("token") if isinstance(body.get("token"), str) else None
        partner, error = _resolve_partner(request, token)
        if error is not None:
            return error

        isi = body.get("isi_banding")
        isi = isi.strip() if isinstance(isi, str) else ""
        if not isi:
            return error_response(422, "VALIDATION_ERROR", MSG_ISI_BANDING_WAJIB,
                                  fields={"isi_banding": MSG_ISI_BANDING_WAJIB})
        link = body.get("link_bukti")
        link = link.strip() if isinstance(link, str) else ""
        if link:
            try:
                if len(link) > LINK_BUKTI_MAX:
                    raise DjangoValidationError("terlalu panjang")
                URLValidator(schemes=["http", "https"])(link)
            except DjangoValidationError:
                return error_response(422, "VALIDATION_ERROR", MSG_LINK_BUKTI_INVALID,
                                      fields={"link_bukti": MSG_LINK_BUKTI_INVALID})

        try:
            with transaction.atomic():
                partner = Partner.objects.select_for_update().get(pk=partner.pk)
                log = current_suspension_log(partner)
                if log is None:
                    return error_response(
                        http.HTTP_409_CONFLICT, "INVALID_STATUS_TRANSITION", MSG_NOT_SUSPENDED,
                    )
                if partner.appeals.filter(status=PartnerAppeal.Status.MENUNGGU).exists():
                    return error_response(http.HTTP_409_CONFLICT, "APPEAL_PENDING", MSG_APPEAL_PENDING)
                appeal = PartnerAppeal.objects.create(
                    partner=partner, penangguhan_log=log, isi_banding=isi, link_bukti=link or None,
                )
        except IntegrityError:  # dua kiriman bersamaan: index unik satu banding menunggu
            return error_response(http.HTTP_409_CONFLICT, "APPEAL_PENDING", MSG_APPEAL_PENDING)

        emails.send_appeal_received_email(appeal)
        return success(serialize_appeal(appeal), message=MSG_APPEAL_SENT, status_code=http.HTTP_201_CREATED)


# ---------------------------------------------------------------------------
# Laporan pembeli
# ---------------------------------------------------------------------------

def _client_ip(request):
    """IP pelapor. Di Vercel diisi proxy Vercel lewat x-real-ip / x-forwarded-for."""
    real_ip = request.META.get("HTTP_X_REAL_IP", "").strip()
    if real_ip:
        return real_ip
    forwarded = request.META.get("HTTP_X_FORWARDED_FOR", "")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR", "")


def _hmac(value):
    return hmac.new(settings.SECRET_KEY.encode(), value.encode(), hashlib.sha256).hexdigest()


class PartnerReportCreateView(APIView):
    """POST /api/m3/v1/partners/{id}/reports, body {kategori, keterangan?}. Tanpa login."""

    authentication_classes = []
    permission_classes = [permissions.AllowAny]

    def post(self, request, pk):
        partner = Partner.objects.filter(pk=pk, status=Partner.StatusPendaftaran.TERVERIFIKASI).first()
        if partner is None:
            return error_response(http.HTTP_404_NOT_FOUND, "NOT_FOUND", MSG_NOT_FOUND)

        body = _body(request)
        kategori = body.get("kategori")
        if kategori not in PartnerReport.Kategori.values:
            return error_response(422, "VALIDATION_ERROR", MSG_KATEGORI_WAJIB,
                                  fields={"kategori": MSG_KATEGORI_WAJIB})
        keterangan = None
        if kategori == PartnerReport.Kategori.LAINNYA:
            keterangan = body.get("keterangan")
            keterangan = keterangan.strip() if isinstance(keterangan, str) else ""
            if not keterangan:
                return error_response(422, "VALIDATION_ERROR", MSG_KETERANGAN_WAJIB,
                                      fields={"keterangan": MSG_KETERANGAN_WAJIB})
            if len(keterangan) > KETERANGAN_MAX:
                return error_response(422, "VALIDATION_ERROR", MSG_KETERANGAN_PANJANG,
                                      fields={"keterangan": MSG_KETERANGAN_PANJANG})

        ip = _client_ip(request)
        ip_hash = _hmac(f"ip:{ip}")
        device_hash = _hmac(f"device:{ip}|{request.META.get('HTTP_USER_AGENT', '')}")
        now = timezone.now()

        recent = PartnerReport.objects.filter(ip_hash=ip_hash, created_at__gte=now - timedelta(hours=1))
        if recent.count() >= settings.M3_REPORT_LIMIT_PER_HOUR:
            return error_response(http.HTTP_429_TOO_MANY_REQUESTS, "TOO_MANY_REQUESTS", MSG_TOO_MANY_REPORTS)

        start_of_day = timezone.localtime(now).replace(hour=0, minute=0, second=0, microsecond=0)
        if PartnerReport.objects.filter(
            partner=partner, device_hash=device_hash, created_at__gte=start_of_day,
        ).exists():
            return error_response(http.HTTP_409_CONFLICT, "REPORT_DUPLICATE", MSG_REPORT_DUPLICATE)

        PartnerReport.objects.create(
            partner=partner, kategori=kategori, keterangan=keterangan,
            device_hash=device_hash, ip_hash=ip_hash,
        )
        return success(message=MSG_REPORT_SENT, status_code=http.HTTP_201_CREATED)
