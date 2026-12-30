"""API admin M3: verifikasi pendaftaran (T22), penangguhan, banding, dan laporan (T23).

Semua endpoint di sini hanya untuk admin M3 (login M1 + hak akses `required_permission`, lihat T21).

    GET  /api/m3/v1/admin/partners                       daftar partner (filter, paginasi)
    POST /api/m3/v1/admin/partners/{id}/approve          pending -> terverifikasi + akun M1
    POST /api/m3/v1/admin/partners/{id}/reject           pending -> ditolak (alasan wajib)
    POST /api/m3/v1/admin/partners/{id}/m1-account       Coba Lagi membuat akun M1
    POST /api/m3/v1/admin/partners/{id}/suspend          terverifikasi -> ditangguhkan (alasan wajib)
    POST /api/m3/v1/admin/partners/{id}/activate         ditangguhkan -> terverifikasi (wajib ada banding)
    POST /api/m3/v1/admin/partners/{id}/emails           kirim ulang email penangguhan
    POST /api/m3/v1/admin/partners/{id}/reports/reject   abaikan laporan baru
    GET  /api/m3/v1/admin/appeals                        daftar banding
    POST /api/m3/v1/admin/appeals/{id}/reject            tolak banding (alasan wajib)
    GET  /api/m3/v1/admin/reports                        daftar laporan pembeli

Setelah approve, suspend, dan activate, M3 mengirim event `partner.approved`,
`partner.suspended`, atau `partner.activated` ke M5 (lihat events.py).

Saat approve, akun partner dibuat di M1 lewat `POST /api/m1/v1/users` memakai
X-Service-Key milik M3 (lihat m1_client.create_user). Kalau M1 gagal, status tetap `terverifikasi`
dan `m1_user_id` kosong ("menunggu akun M1"); admin menekan Coba Lagi.
"""
import logging
import math

from django.conf import settings
from django.db import transaction
from django.db.models import Count, Exists, OuterRef, Q
from rest_framework import status as http
from rest_framework.response import Response

from . import emails, events, m1_client
from .authentication import (
    PERM_PARTNERSHIP_MANAGE,
    PERM_VENDOR_ACTIVATE,
    PERM_VENDOR_APPROVE,
    PERM_VENDOR_REJECT,
    PERM_VENDOR_SUSPEND,
    PERM_VENDOR_VIEW,
    M3AdminAPIView,
    success,
)
from . import m2_client
from .models import Partner, PartnerAppeal, PartnerReport, PartnerStatusLog
from .passwords import PasswordDecryptError, decrypt_password
from .suspension import appeal_url, current_suspension_log
from .validators import alasan_error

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
MSG_ALASAN_PENANGGUHAN_WAJIB = "Alasan penangguhan wajib diisi."
MSG_SUSPENDED = "Partner ditangguhkan."
MSG_BELUM_BANDING = "Partner belum mengajukan banding."
MSG_ACTIVATED = "Partner diaktifkan kembali."
MSG_EMAIL_RESENT = "Email penangguhan dikirim ulang."
MSG_EMAIL_FAILED = "Email gagal dikirim. Coba lagi beberapa saat."
MSG_APPEAL_NOT_FOUND = "Data banding tidak ditemukan."
MSG_APPEAL_NOT_PENDING = "Banding ini sudah diproses."
MSG_ALASAN_BANDING_WAJIB = "Alasan penolakan banding wajib diisi."
MSG_APPEAL_REJECTED = "Banding ditolak."

MSG_M1_CREATED = "Akun login partner berhasil dibuat."
MSG_M1_LINKED = "Akun login partner sudah ada dan berhasil ditautkan."
MSG_M1_EXISTS = "Akun login partner sudah ada."
MSG_M1_NO_PASSWORD = (
    "Password pendaftaran tidak tersedia, sehingga akun login partner tidak bisa dibuat otomatis."
)
MSG_M1_FORBIDDEN = "Akun login partner belum bisa dibuat karena akses ke sistem akun ditolak. Hubungi pengelola sistem."
MSG_M1_DUPLICATE = "Email akun partner ini sudah terdaftar sebagai akun login, kemungkinan akunnya sudah dibuat sebelumnya. Minta pengelola sistem memeriksanya."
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
        "unit_usaha_nama": m2_client.unit_usaha_name(p.unit_usaha_id),
        "m1_user_id": p.m1_user_id,
        "nama_usaha": p.nama_usaha,
        "kategori_usaha": p.kategori_usaha,
        "deskripsi_usaha": p.deskripsi_usaha,
        "alamat_usaha": p.alamat_usaha,
        "nomor_telepon_usaha": p.nomor_telepon_usaha,
        "email_usaha": p.email_usaha,
        "email_akun": p.email_akun,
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
        "banding_menunggu": _banding_menunggu(p),
        "laporan_baru": _laporan_baru(p),
        "created_at": p.created_at.isoformat() if p.created_at else None,
        "updated_at": p.updated_at.isoformat() if p.updated_at else None,
    }


def _banding_menunggu(p):
    value = getattr(p, "banding_menunggu", None)  # dari annotate di daftar
    if value is None:
        value = p.appeals.filter(status=PartnerAppeal.Status.MENUNGGU).exists()
    return bool(value)


def _laporan_baru(p):
    value = getattr(p, "laporan_baru", None)  # dari annotate di daftar
    if value is None:
        value = p.reports.filter(status=PartnerReport.Status.BARU).count()
    return value


def _iso(dt):
    return dt.isoformat() if dt else None


def serialize_appeal(a):
    return {
        "id": a.id,
        "partner_id": a.partner_id,
        "nama_usaha": a.partner.nama_usaha,
        "isi_banding": a.isi_banding,
        "link_bukti": a.link_bukti,
        "status": a.status,
        "alasan_penolakan": a.alasan_penolakan,
        "admin_id": a.admin_id,
        "created_at": _iso(a.created_at),
        "updated_at": _iso(a.updated_at),
    }


def serialize_report(r):
    return {
        "id": r.id,
        "partner_id": r.partner_id,
        "nama_usaha": r.partner.nama_usaha,
        "kategori": r.kategori,
        "keterangan": r.keterangan,
        "status": r.status,
        "admin_id": r.admin_id,
        "created_at": _iso(r.created_at),
    }


def _paginate(request, qs, serialize):
    params = request.query_params
    per_page = min(_int_param(params.get("per_page"), DEFAULT_PER_PAGE), MAX_PER_PAGE)
    page = _int_param(params.get("page"), 1)
    total = qs.count()
    start = (page - 1) * per_page
    items = [serialize(obj) for obj in qs[start:start + per_page]]
    meta = {
        "page": page,
        "per_page": per_page,
        "total": total,
        "total_pages": math.ceil(total / per_page) if total else 0,
    }
    return success(items, meta=meta)


def _required_text(request, field, message):
    """Ambil alasan wajib dari body JSON. Kembalikan (teks, error_response).

    Kosong memakai pesan AC (`message`). Isi yang tidak jelas, misalnya simbol saja
    seperti "@#", kurang dari 10 karakter, atau lebih dari 500 karakter, memakai
    MSG_ALASAN_TIDAK_VALID (BUG-006 QA Sprint 2).
    """
    body = request.data if hasattr(request.data, "get") else {}
    value = body.get(field)
    value = value.strip() if isinstance(value, str) else ""
    if not value:
        return None, error_response(422, "VALIDATION_ERROR", message, fields={field: message})
    invalid = alasan_error(value)
    if invalid:
        return None, error_response(422, "VALIDATION_ERROR", invalid, fields={field: invalid})
    return value, None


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
        "email": partner.email_login,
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
    """GET /api/m3/v1/admin/partners (permission partner.vendor.view)."""

    required_permission = PERM_VENDOR_VIEW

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
                | Q(email_akun__icontains=q)
                | Q(penanggung_jawab_nama__icontains=q)
                | Q(nama_lengkap__icontains=q)
            )

        qs = qs.annotate(
            banding_menunggu=Exists(PartnerAppeal.objects.filter(
                partner=OuterRef("pk"), status=PartnerAppeal.Status.MENUNGGU,
            )),
            laporan_baru=Count("reports", filter=Q(reports__status=PartnerReport.Status.BARU)),
        )
        return _paginate(request, qs, serialize_admin_partner)


class _AdminPartnerActionView(M3AdminAPIView):
    """Dasar aksi admin: kunci baris, cek status asal, simpan, catat admin di log."""

    from_status = "pending"
    to_status = None
    success_message = None

    def validate(self, request):
        """Kembalikan (data_bersih, error_response)."""
        return {}, None

    def check(self, partner):
        """Syarat tambahan selain status asal. Kembalikan error_response atau None."""
        return None

    def apply(self, partner, data):
        pass

    def in_transaction(self, request, partner, data):
        """Dipanggil setelah status tersimpan, masih di dalam transaksi."""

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
            error = self.check(partner)
            if error is not None:
                return error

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
            self.in_transaction(request, partner, data)

        extra = self.after_commit(request, partner)
        partner.refresh_from_db()
        return success(serialize_admin_partner(partner), message=self.success_message, **extra)


class AdminPartnerApproveView(_AdminPartnerActionView):
    """POST .../{id}/approve (partner.vendor.approve).

    Status diubah dulu, lalu akun partner dibuat di M1 di luar transaksi. Kegagalan
    M1 tidak membatalkan approve: respons tetap 200 dengan `m1_account.created` false.
    """

    required_permission = PERM_VENDOR_APPROVE

    to_status = "terverifikasi"
    success_message = MSG_APPROVED

    def after_commit(self, request, partner):
        m1_account = ensure_m1_account(partner, request.auth)
        events.publish(events.PARTNER_APPROVED, partner)  # setelah akun M1, supaya user_id terisi
        return {"m1_account": m1_account}


class AdminPartnerRejectView(_AdminPartnerActionView):
    """POST .../{id}/reject (partner.vendor.reject), body {"alasan_penolakan": "..."}."""

    required_permission = PERM_VENDOR_REJECT

    to_status = "ditolak"
    success_message = MSG_REJECTED

    def validate(self, request):
        alasan, error = _required_text(request, "alasan_penolakan", MSG_ALASAN_PENOLAKAN_WAJIB)
        return {"alasan_penolakan": alasan}, error

    def apply(self, partner, data):
        partner.alasan_penolakan = data["alasan_penolakan"]
        partner.password_encrypted = None  # password tidak disimpan untuk pendaftaran yang ditolak


class AdminPartnerM1AccountView(M3AdminAPIView):
    """POST .../{id}/m1-account (partner.vendor.approve): tombol Coba Lagi untuk partner "menunggu akun M1".

    200 kalau akun berhasil dibuat atau ditautkan, 409 kalau partner belum
    terverifikasi atau akunnya sudah ada, 502 `M1_ACCOUNT_FAILED` kalau M1 gagal.
    """

    required_permission = PERM_VENDOR_APPROVE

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


# ---------------------------------------------------------------------------
# Penangguhan dan pengaktifan kembali (T23)
# ---------------------------------------------------------------------------

class AdminPartnerSuspendView(_AdminPartnerActionView):
    """POST .../{id}/suspend (partner.vendor.suspend), body {"alasan_penangguhan": "..."}.

    Akun M1 tidak diubah. Laporan pembeli `baru` ditandai `ditindaklanjuti` dan ditautkan
    ke penangguhan ini. Email penangguhan dikirim setelah tersimpan; gagal kirim tidak
    membatalkan penangguhan (`email_terkirim: false`, admin bisa Kirim Ulang Email).
    """

    required_permission = PERM_VENDOR_SUSPEND

    from_status = "terverifikasi"
    to_status = "ditangguhkan"
    success_message = MSG_SUSPENDED

    def validate(self, request):
        alasan, error = _required_text(request, "alasan_penangguhan", MSG_ALASAN_PENANGGUHAN_WAJIB)
        return {"alasan_penangguhan": alasan}, error

    def apply(self, partner, data):
        partner.alasan_penangguhan = data["alasan_penangguhan"]

    def in_transaction(self, request, partner, data):
        log = current_suspension_log(partner)
        PartnerReport.objects.filter(partner=partner, status=PartnerReport.Status.BARU).update(
            status=PartnerReport.Status.DITINDAKLANJUTI,
            penangguhan_log=log,
            admin_id=request.user.user_id,
        )

    def after_commit(self, request, partner):
        log = current_suspension_log(partner)
        sent = emails.send_suspension_email(partner, appeal_url(request, partner, log))
        events.publish(events.PARTNER_SUSPENDED, partner)
        return {"email_terkirim": sent}


class AdminPartnerActivateView(_AdminPartnerActionView):
    """POST .../{id}/activate (partner.vendor.activate).

    Hanya kalau ada banding `menunggu`; banding itu ditandai `diterima`.
    """

    required_permission = PERM_VENDOR_ACTIVATE

    from_status = "ditangguhkan"
    to_status = "terverifikasi"
    success_message = MSG_ACTIVATED

    def check(self, partner):
        self.appeal = (
            PartnerAppeal.objects.select_for_update()
            .filter(partner=partner, status=PartnerAppeal.Status.MENUNGGU).first()
        )
        if self.appeal is None:
            return error_response(http.HTTP_409_CONFLICT, "INVALID_STATUS_TRANSITION", MSG_BELUM_BANDING)
        return None

    def apply(self, partner, data):
        partner.alasan_penangguhan = None

    def in_transaction(self, request, partner, data):
        self.appeal.status = PartnerAppeal.Status.DITERIMA
        self.appeal.admin_id = request.user.user_id
        self.appeal.save(update_fields=["status", "admin_id", "updated_at"])

    def after_commit(self, request, partner):
        sent = emails.send_activated_email(partner)
        events.publish(events.PARTNER_ACTIVATED, partner)
        return {"email_terkirim": sent}


class AdminPartnerEmailView(M3AdminAPIView):
    """POST .../{id}/emails (partner.vendor.suspend): Kirim Ulang Email penangguhan. Status tidak berubah.

    Link banding sama selama penangguhan yang sama masih berjalan.
    502 `EMAIL_FAILED` kalau server email menolak atau tidak bisa dihubungi.
    """

    required_permission = PERM_VENDOR_SUSPEND

    def post(self, request, pk):
        partner = Partner.objects.filter(pk=pk).first()
        if partner is None:
            return error_response(http.HTTP_404_NOT_FOUND, "NOT_FOUND", MSG_NOT_FOUND)
        log = current_suspension_log(partner)
        if log is None:
            return error_response(
                http.HTTP_409_CONFLICT, "INVALID_STATUS_TRANSITION", MSG_INVALID_TRANSITION,
            )
        if not emails.send_suspension_email(partner, appeal_url(request, partner, log)):
            return error_response(http.HTTP_502_BAD_GATEWAY, "EMAIL_FAILED", MSG_EMAIL_FAILED)
        return success(message=MSG_EMAIL_RESENT)


# ---------------------------------------------------------------------------
# Banding (T23)
# ---------------------------------------------------------------------------

APPEAL_STATUSES = {s.value for s in PartnerAppeal.Status}
REPORT_STATUSES = {s.value for s in PartnerReport.Status}


def _filter_choice(qs, params, name, allowed, field=None):
    """Filter opsional dengan nilai dari daftar. Kembalikan (qs, error_response)."""
    value = (params.get(name) or "").strip()
    if not value:
        return qs, None
    if value not in allowed:
        return None, error_response(
            http.HTTP_400_BAD_REQUEST, "BAD_REQUEST",
            f"{name} harus salah satu dari: {', '.join(sorted(allowed))}.",
        )
    return qs.filter(**{field or name: value}), None


def _filter_partner_id(qs, params):
    value = (params.get("partner_id") or "").strip()
    if not value:
        return qs, None
    if not value.isdigit():
        return None, error_response(
            http.HTTP_400_BAD_REQUEST, "BAD_REQUEST", "partner_id harus berupa angka.",
        )
    return qs.filter(partner_id=int(value)), None


class AdminAppealListView(M3AdminAPIView):
    """GET /api/m3/v1/admin/appeals (partner.partnership.manage): filter status, partner_id."""

    required_permission = PERM_PARTNERSHIP_MANAGE

    def get(self, request):
        qs = PartnerAppeal.objects.select_related("partner").order_by("-created_at", "-id")
        qs, error = _filter_choice(qs, request.query_params, "status", APPEAL_STATUSES)
        if error is None:
            qs, error = _filter_partner_id(qs, request.query_params)
        if error is not None:
            return error
        return _paginate(request, qs, serialize_appeal)


class AdminAppealRejectView(M3AdminAPIView):
    """POST /api/m3/v1/admin/appeals/{id}/reject (partner.partnership.manage), body {"alasan": "..."}.

    Status partner tetap `ditangguhkan`; partner boleh mengajukan banding lagi.
    """

    required_permission = PERM_PARTNERSHIP_MANAGE

    def post(self, request, pk):
        alasan, error = _required_text(request, "alasan", MSG_ALASAN_BANDING_WAJIB)
        if error is not None:
            return error
        with transaction.atomic():
            appeal = (
                PartnerAppeal.objects.select_for_update().select_related("partner")
                .filter(pk=pk).first()
            )
            if appeal is None:
                return error_response(http.HTTP_404_NOT_FOUND, "NOT_FOUND", MSG_APPEAL_NOT_FOUND)
            if appeal.status != PartnerAppeal.Status.MENUNGGU:
                return error_response(
                    http.HTTP_409_CONFLICT, "INVALID_STATUS_TRANSITION", MSG_APPEAL_NOT_PENDING,
                )
            appeal.status = PartnerAppeal.Status.DITOLAK
            appeal.alasan_penolakan = alasan
            appeal.admin_id = request.user.user_id
            appeal.save(update_fields=["status", "alasan_penolakan", "admin_id", "updated_at"])

        partner = appeal.partner
        log = current_suspension_log(partner)
        sent = False
        if log is not None:
            sent = emails.send_appeal_rejected_email(appeal, appeal_url(request, partner, log))
        return success(serialize_appeal(appeal), message=MSG_APPEAL_REJECTED, email_terkirim=sent)


# ---------------------------------------------------------------------------
# Laporan pembeli (T23)
# ---------------------------------------------------------------------------

class AdminReportListView(M3AdminAPIView):
    """GET /api/m3/v1/admin/reports (partner.partnership.manage): filter partner_id, status."""

    required_permission = PERM_PARTNERSHIP_MANAGE

    def get(self, request):
        qs = PartnerReport.objects.select_related("partner").order_by("-created_at", "-id")
        qs, error = _filter_choice(qs, request.query_params, "status", REPORT_STATUSES)
        if error is None:
            qs, error = _filter_partner_id(qs, request.query_params)
        if error is not None:
            return error
        return _paginate(request, qs, serialize_report)


class AdminPartnerReportRejectView(M3AdminAPIView):
    """POST .../{id}/reports/reject (partner.partnership.manage): laporan `baru` -> `diabaikan`."""

    required_permission = PERM_PARTNERSHIP_MANAGE

    def post(self, request, pk):
        if not Partner.objects.filter(pk=pk).exists():
            return error_response(http.HTTP_404_NOT_FOUND, "NOT_FOUND", MSG_NOT_FOUND)
        jumlah = PartnerReport.objects.filter(partner_id=pk, status=PartnerReport.Status.BARU).update(
            status=PartnerReport.Status.DIABAIKAN, admin_id=request.user.user_id,
        )
        return success({"jumlah_diabaikan": jumlah}, message=f"{jumlah} laporan diabaikan.")
