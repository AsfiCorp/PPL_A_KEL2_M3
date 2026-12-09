"""API verifikasi pendaftaran untuk admin M3 (T22).

Semua endpoint di sini hanya untuk admin M3 (login M1 + role admin M3, lihat T21).

Yang sudah ada:
    GET  /api/m3/v1/admin/partners           daftar partner (filter, paginasi)
    POST /api/m3/v1/admin/partners/{id}/approve   pending -> terverifikasi
    POST /api/m3/v1/admin/partners/{id}/reject    pending -> ditolak (alasan wajib)

Yang menunggu T18 (database) dan izin `POST /users` dari M1 (T17):
    - pembuatan akun partner di M1 saat approve (`m1_user_id`, `password_encrypted`)
    - signed URL berkas dari bucket privat (T36); sementara memakai URL file biasa
    - `banding_menunggu` dari tabel `partner_appeals`; sementara selalu false
"""
import math

from django.db import transaction
from django.db.models import Q
from rest_framework import status as http
from rest_framework.response import Response

from .authentication import M3AdminAPIView, success
from .models import Partner, PartnerStatusLog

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


def normalize_status(value):
    return _STATUS_FROM_DB.get(value, value)


def error_response(status_code, code, message, fields=None):
    error = {"code": code, "message": message}
    if fields:
        error["fields"] = fields
    return Response({"success": False, "error": error}, status=status_code)


def _file_url(field):
    """URL berkas. Diganti signed URL berumur pendek setelah bucket privat (T36)."""
    if not field:
        return None
    try:
        return field.url
    except Exception:  # storage belum dikonfigurasi atau berkas hilang
        return None


def serialize_admin_partner(p):
    return {
        "id": p.id,
        "unit_usaha_id": p.unit_usaha_id,
        "m1_user_id": getattr(p, "m1_user_id", None),  # kolom dari T18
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
        "banding_menunggu": False,  # tabel partner_appeals dari T18
        "created_at": p.created_at.isoformat() if p.created_at else None,
        "updated_at": p.updated_at.isoformat() if p.updated_at else None,
    }


def _int_param(raw, default):
    try:
        value = int(raw)
    except (TypeError, ValueError):
        return default
    return value if value > 0 else default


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

        partner.refresh_from_db()
        return success(serialize_admin_partner(partner), message=self.success_message)


class AdminPartnerApproveView(_AdminPartnerActionView):
    """POST .../{id}/approve (m3.partners.approve).

    Saat ini hanya mengubah status. Pembuatan akun M1 (`POST /api/m1/v1/users`)
    ditambahkan setelah T18 (kolom m1_user_id, password_encrypted) dan M1 mengizinkan
    role admin M3. Sampai itu, m1_user_id null = "menunggu akun M1".
    """

    to_status = "terverifikasi"
    success_message = MSG_APPROVED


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
        partner.password_hash = None  # password tidak disimpan untuk pendaftaran yang ditolak
