"""API verifikasi pendaftaran untuk admin M3 (T22).

Semua endpoint di sini hanya untuk admin M3 (login M1 + role admin M3, lihat T21).

    GET  /api/m3/v1/admin/partners                  daftar partner (filter, paginasi)
    POST /api/m3/v1/admin/partners/{id}/approve     pending -> terverifikasi + akun M1
    POST /api/m3/v1/admin/partners/{id}/reject      pending -> ditolak (alasan wajib)
    POST /api/m3/v1/admin/partners/{id}/m1-account  Coba Lagi membuat akun M1

Saat approve, akun partner dibuat di M1 lewat `POST /api/m1/v1/users` memakai
X-Service-Key milik M3 (lihat m1_client.create_user). Kalau M1 gagal, status tetap `terverifikasi`
dan `m1_user_id` kosong ("menunggu akun M1"); admin menekan Coba Lagi.

`banding_menunggu` diisi setelah tabel banding ada (T23); sementara selalu false.
"""
import logging
import math

from django.conf import settings
from django.db import transaction
from django.db.models import Q
from rest_framework import status as http
from rest_framework.response import Response

from . import m1_client
from .authentication import M3AdminAPIView, success
from .models import Partner, PartnerStatusLog
from .passwords import PasswordDecryptError, decrypt_password

logger = logging.getLogger(__name__)

# Status lama di database (Sprint 1) tetap dibaca sampai T18 menormalkan datanya.
STATUS_DB_VALUES = {
    "pending": ["pending"],
    "terverifikasi": ["terverifikasi", "approve", "active"],
    "ditolak": ["ditolak", "reject"],
    "ditangguhkan": ["ditangguhkan", "suspend"],
}
_STATUS_FROM_DB = {db: new for new, olds in STATUS_DB_VALUES.items() for db in olds}

DEFAULT_PER_PAGE = 20
MAX_PER_PAGE = 100

MSG_NOT_FOUND = "Data partner tidak ditemukan."
MSG_INVALID_TRANSITION = "Status partner tidak sesuai untuk aksi ini."
MSG_ALASAN_PENOLAKAN_WAJIB = "Alasan penolakan wajib diisi."
MSG_APPROVED = "Pendaftaran partner disetujui."
MSG_REJECTED = "Pendaftaran partner ditolak."

MSG_M1_CREATED = "Akun login partner berhasil dibuat."
MSG_M1_LINKED = "Akun login partner sudah ada dan berhasil ditautkan."
MSG_M1_EXISTS = "Akun login partner sudah ada."
MSG_M1_NO_PASSWORD = (
    "Password pendaftaran tidak tersedia, sehingga akun login partner tidak bisa dibuat otomatis."
)
MSG_M1_FORBIDDEN = "Akun login partner belum bisa dibuat karena akses ke sistem akun ditolak. Hubungi pengelola sistem."
MSG_M1_DUPLICATE = "Email usaha ini sudah terdaftar sebagai akun login, kemungkinan akunnya sudah dibuat sebelumnya. Minta pengelola sistem memeriksanya."
MSG_M1_REJECTED = "Data akun partner ditolak oleh sistem akun."
MSG_M1_DOWN = "Sistem akun sedang tidak dapat dihubungi. Coba lagi beberapa saat."


def normalize_status(value):
    return _STATUS_FROM_DB.get(value, value)


def error_response(status_code, code, message, fields=None):
    error = {"code": code, "message": message}
    if fields:
        error["fields"] = fields
    return Response({"success": False, "error": error}, status=status_code)


def _file_url(field):
    """Signed URL berumur pendek kalau bucket privat sudah dikonfigurasi (T36).

    Tanpa `SUPABASE_SERVICE_ROLE_KEY` (lokal, test) memakai URL berkas biasa.
    """
    if not field:
        return None
    signer = getattr(field.storage, "signed_url", None)
    if signer is not None and getattr(settings, "SUPABASE_SERVICE_ROLE_KEY", ""):
        return signer(field.name)
    try:
        return field.url
    except Exception:  # storage belum dikonfigurasi atau berkas hilang
        return None


def serialize_admin_partner(p):
    return {
        "id": p.id,
        "unit_usaha_id": p.unit_usaha_id,
        "m1_user_id": p.m1_user_id,
        "nama_usaha": p.nama_usaha,
        "kategori_usaha": p.kategori_usaha,
        "deskripsi_usaha": p.deskripsi_usaha,
        "alamat_usaha": p.alamat_usaha,
        "nomor_telepon_usaha": p.nomor_telepon_usaha,
        "email_usaha": p.email_usaha,
        "penanggung_jawab_nama": p.penanggung_jawab_nama or p.nama_lengkap or None,
        "penanggung_jawab_nik": p.penanggung_jawab_nik or p.nik or None,
        "tempat_lahir": p.tempat_lahir,
        "tanggal_lahir": p.tanggal_lahir.isoformat() if p.tanggal_lahir else None,
        "foto_ktp_url": _file_url(p.foto_ktp) or _file_url(p.ktp),
        "foto_memegang_ktp_url": _file_url(p.foto_memegang_ktp) or _file_url(p.foto_pemegang_ktp),
        "profil_usaha_url": _file_url(p.profil_usaha),
        "status": normalize_status(p.status),
        "alasan_penolakan": p.alasan_penolakan,
        "alasan_penangguhan": p.alasan_penangguhan,
        "banding_menunggu": False,  # tabel banding dari T23
        "created_at": p.created_at.isoformat() if p.created_at else None,
        "updated_at": p.updated_at.isoformat() if p.updated_at else None,
    }


def _int_param(raw, default):
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return default
    return value if value > 0 else default


# ---------------------------------------------------------------------------
# Akun partner di M1
# ---------------------------------------------------------------------------

def _m1_user_payload(partner, password):
    payload = {
        "partner_id": partner.id,
        "name": (partner.penanggung_jawab_nama or partner.nama_lengkap or partner.nama_usaha)[:150],
        "email": partner.email_usaha,
        "password": password,
        "role": settings.M3_PARTNER_ROLE,
        "unit_usaha_id": partner.unit_usaha_id,
    }
    if settings.M3_PARTNER_DIVISION:
        payload["division"] = settings.M3_PARTNER_DIVISION
    return payload


def _save_m1_account(partner, m1_user_id):
    """Simpan id akun M1 dan hapus password terenkripsi."""
    Partner.objects.filter(pk=partner.pk).update(m1_user_id=m1_user_id, password_encrypted=None)
    partner.m1_user_id = m1_user_id
    partner.password_encrypted = None


def ensure_m1_account(partner, admin_token):
    """Buat (atau tautkan) akun login partner di M1.

    Kembalikan dict `{created: bool, message: str}`. Tidak pernah melempar error,
    karena kegagalan M1 tidak membatalkan approve.
    """
    if partner.m1_user_id:
        return {"created": True, "message": MSG_M1_EXISTS}
    if not partner.password_encrypted:
        return {"created": False, "message": MSG_M1_NO_PASSWORD}
    try:
        password = decrypt_password(partner.password_encrypted)
    except PasswordDecryptError:
        logger.warning("Password partner %s tidak bisa didekripsi", partner.pk)
        return {"created": False, "message": MSG_M1_NO_PASSWORD}

    try:
        user = m1_client.create_user(admin_token, _m1_user_payload(partner, password))
        _save_m1_account(partner, user["id"])
        return {"created": True, "message": MSG_M1_CREATED}
    except m1_client.M1RequestError as exc:
        logger.warning("M1 POST /users partner %s: HTTP %s %s", partner.pk, exc.status, exc.code)
        if exc.status == 409:
            return _link_existing_m1_account(partner, admin_token)
        if exc.status in (401, 403):
            return {"created": False, "message": MSG_M1_FORBIDDEN}
        if exc.status == 422 or exc.status == 400:
            detail = f" {exc.message}" if exc.message else ""
            return {"created": False, "message": MSG_M1_REJECTED + detail}
        return {"created": False, "message": MSG_M1_DOWN}
    except m1_client.M1Unavailable:
        logger.warning("M1 POST /users partner %s: M1 tidak bisa dihubungi", partner.pk)
        return {"created": False, "message": MSG_M1_DOWN}


def _link_existing_m1_account(partner, admin_token):
    """409 EMAIL_DUPLICATE: akun mungkin sudah dibuat sebelumnya, cari lewat partner_id."""
    try:
        user = m1_client.find_user_by_partner(admin_token, partner.id)
    except (m1_client.M1RequestError, m1_client.M1Unavailable):
        return {"created": False, "message": MSG_M1_DUPLICATE}
    if user is None:
        return {"created": False, "message": MSG_M1_DUPLICATE}
    _save_m1_account(partner, user["id"])
    return {"created": True, "message": MSG_M1_LINKED}


# ---------------------------------------------------------------------------
# Endpoint
# ---------------------------------------------------------------------------

class AdminPartnerListView(M3AdminAPIView):
    """GET /api/m3/v1/admin/partners (permission m3.partners.view)."""

    def get(self, request):
        params = request.query_params
        qs = Partner.objects.all().order_by("-created_at", "-id")

        status_param = (params.get("status") or "").strip()
        if status_param:
            if status_param not in STATUS_DB_VALUES:
                return error_response(
                    http.HTTP_400_BAD_REQUEST, "BAD_REQUEST",
                    "Status harus salah satu dari: pending, terverifikasi, ditolak, ditangguhkan.",
                )
            qs = qs.filter(status__in=STATUS_DB_VALUES[status_param])

        unit = (params.get("unit_usaha_id") or "").strip()
        if unit:
            if not unit.isdigit():
                return error_response(
                    http.HTTP_400_BAD_REQUEST, "BAD_REQUEST", "unit_usaha_id harus berupa angka.",
                )
            qs = qs.filter(unit_usaha_id=int(unit))

        q = (params.get("q") or "").strip()
        if q:
            qs = qs.filter(
                Q(nama_usaha__icontains=q)
                | Q(email_usaha__icontains=q)
                | Q(penanggung_jawab_nama__icontains=q)
                | Q(nama_lengkap__icontains=q)
            )

        per_page = min(_int_param(params.get("per_page"), DEFAULT_PER_PAGE), MAX_PER_PAGE)
        page = _int_param(params.get("page"), 1)
        total = qs.count()
        start = (page - 1) * per_page
        items = [serialize_admin_partner(p) for p in qs[start:start + per_page]]
        meta = {
            "page": page,
            "per_page": per_page,
            "total": total,
            "total_pages": math.ceil(total / per_page) if total else 0,
        }
        return success(items, meta=meta)


class _AdminPartnerActionView(M3AdminAPIView):
    """Dasar aksi admin: kunci baris, cek status asal, simpan, catat admin di log."""

    from_status = "pending"
    to_status = None
    success_message = None

    def validate(self, request):
        """Kembalikan (data_bersih, error_response)."""
        return {}, None

    def apply(self, partner, data):
        pass

    def after_commit(self, request, partner):
        """Kembalikan dict tambahan untuk respons (dipanggil di luar transaksi)."""
        return {}

    def post(self, request, pk):
        data, error = self.validate(request)
        if error is not None:
            return error

        with transaction.atomic():
            partner = Partner.objects.select_for_update().filter(pk=pk).first()
            if partner is None:
                return error_response(http.HTTP_404_NOT_FOUND, "NOT_FOUND", MSG_NOT_FOUND)
            if normalize_status(partner.status) != self.from_status:
                return error_response(
                    http.HTTP_409_CONFLICT, "INVALID_STATUS_TRANSITION", MSG_INVALID_TRANSITION,
                )

            last_log_id = (
                PartnerStatusLog.objects.filter(partner=partner)
                .order_by("-id").values_list("id", flat=True).first()
            ) or 0
            partner.status = self.to_status
            self.apply(partner, data)
            partner.save()  # Partner.save() membuat log perubahan status
            # Log dibuat oleh model tanpa admin; isi admin_id dari user M1 yang login.
            PartnerStatusLog.objects.filter(partner=partner, id__gt=last_log_id).update(
                admin_id=request.user.user_id
            )

        extra = self.after_commit(request, partner)
        partner.refresh_from_db()
        return success(serialize_admin_partner(partner), message=self.success_message, **extra)


class AdminPartnerApproveView(_AdminPartnerActionView):
    """POST .../{id}/approve (m3.partners.approve).

    Status diubah dulu, lalu akun partner dibuat di M1 di luar transaksi. Kegagalan
    M1 tidak membatalkan approve: respons tetap 200 dengan `m1_account.created` false.
    """

    to_status = "terverifikasi"
    success_message = MSG_APPROVED

    def after_commit(self, request, partner):
        return {"m1_account": ensure_m1_account(partner, request.auth)}


class AdminPartnerRejectView(_AdminPartnerActionView):
    """POST .../{id}/reject (m3.partners.reject), body {"alasan_penolakan": "..."}."""

    to_status = "ditolak"
    success_message = MSG_REJECTED

    def validate(self, request):
        body = request.data if hasattr(request.data, "get") else {}
        alasan = body.get("alasan_penolakan")
        alasan = alasan.strip() if isinstance(alasan, str) else ""
        if not alasan:
            return None, error_response(
                422, "VALIDATION_ERROR", MSG_ALASAN_PENOLAKAN_WAJIB,
                fields={"alasan_penolakan": MSG_ALASAN_PENOLAKAN_WAJIB},
            )
        return {"alasan_penolakan": alasan}, None

    def apply(self, partner, data):
        partner.alasan_penolakan = data["alasan_penolakan"]
        partner.password_encrypted = None  # password tidak disimpan untuk pendaftaran yang ditolak


class AdminPartnerM1AccountView(M3AdminAPIView):
    """POST .../{id}/m1-account: tombol Coba Lagi untuk partner "menunggu akun M1".

    200 kalau akun berhasil dibuat atau ditautkan, 409 kalau partner belum
    terverifikasi atau akunnya sudah ada, 502 `M1_ACCOUNT_FAILED` kalau M1 gagal.
    """

    def post(self, request, pk):
        partner = Partner.objects.filter(pk=pk).first()
        if partner is None:
            return error_response(http.HTTP_404_NOT_FOUND, "NOT_FOUND", MSG_NOT_FOUND)
        if normalize_status(partner.status) not in ("terverifikasi", "ditangguhkan") or partner.m1_user_id:
            return error_response(
                http.HTTP_409_CONFLICT, "INVALID_STATUS_TRANSITION", MSG_INVALID_TRANSITION,
            )
        result = ensure_m1_account(partner, request.auth)
        if not result["created"]:
            return error_response(http.HTTP_502_BAD_GATEWAY, "M1_ACCOUNT_FAILED", result["message"])
        partner.refresh_from_db()
        return success(serialize_admin_partner(partner), message=result["message"])
