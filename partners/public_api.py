"""Endpoint publik M3 tanpa login (T37).

- K-06 `GET /api/m3/v1/partners` dan `GET /api/m3/v1/partners/{id}`: katalog
  partner untuk M5. Hanya partner terverifikasi, hanya field publik berbahasa
  Inggris. NIK, tanggal lahir, dan berkas KTP/selfie tidak pernah dikirim.
- `GET /api/m3/v1/registrations?email=`: cek status pendaftaran memakai email
  usaha (M3-US3), dipakai juga untuk cek email sudah terdaftar (T39).
- `GET /api/m3/v1/unit-usaha`: daftar unit usaha aktif dari M2 (K-02), untuk
  pilihan unit usaha di form pendaftaran.
"""
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.validators import validate_email
from django.db.models import Q
from django.conf import settings
from rest_framework import serializers, status
from rest_framework.response import Response
from rest_framework.views import APIView

from . import m2_client
from .models import Partner

# Nilai status lama dari Sprint 1 masih ada di database sampai migrasi T18.
# Setiap kelompok dipetakan ke satu status resmi.
VERIFIED_STATUSES = ("terverifikasi", "approve", "active")
STATUS_ALIASES = {
    "approve": "terverifikasi",
    "active": "terverifikasi",
    "reject": "ditolak",
    "suspend": "ditangguhkan",
}
CATEGORIES = ("Produk", "Jasa")
DEFAULT_PER_PAGE = 20
MAX_PER_PAGE = 100

MSG_PARTNER_NOT_FOUND = "Data partner tidak ditemukan."
MSG_REGISTRATION_NOT_FOUND = "Data pendaftaran tidak ditemukan."
MSG_EMAIL_REQUIRED = "Email Usaha wajib diisi."
MSG_EMAIL_INVALID = "Format email tidak valid."
MSG_M2_UNAVAILABLE = "Data unit usaha sedang tidak dapat diambil. Coba lagi beberapa saat."


def normalize_status(value):
    return STATUS_ALIASES.get(value, value)


def error_response(http_status, code, message, fields=None):
    error = {"code": code, "message": message}
    if fields:
        error["fields"] = fields
    return Response({"success": False, "error": error}, status=http_status)


class PublicPartnerSerializer(serializers.ModelSerializer):
    """Field publik K-06 sesuai Panduan API Bersama (bahasa Inggris)."""

    user_id = serializers.SerializerMethodField()
    name = serializers.CharField(source="nama_usaha")
    category = serializers.CharField(source="kategori_usaha")
    description = serializers.CharField(source="deskripsi_usaha")
    address = serializers.CharField(source="alamat_usaha")
    phone = serializers.CharField(source="nomor_telepon_usaha")
    email = serializers.EmailField(source="email_usaha")
    logo_url = serializers.SerializerMethodField()
    status = serializers.SerializerMethodField()

    class Meta:
        model = Partner
        fields = [
            "id", "user_id", "unit_usaha_id", "name", "category", "description",
            "address", "phone", "email", "logo_url", "status", "created_at", "updated_at",
        ]

    def get_user_id(self, obj):
        # ID akun di M1. Kolom m1_user_id dibuat di T18 dan diisi saat approve (T22).
        return getattr(obj, "m1_user_id", None)

    def get_logo_url(self, obj):
        if not obj.profil_usaha:
            return None
        try:
            signer = getattr(obj.profil_usaha.storage, "signed_url", None)
            if signer is not None:
                signed = signer(obj.profil_usaha.name, expires_in=settings.LOGO_URL_SECONDS)
                if signed:
                    return signed
            return obj.profil_usaha.url
        except Exception:
            return None

    def get_status(self, obj):
        return normalize_status(obj.status)


class RegistrationStatusSerializer(serializers.ModelSerializer):
    """Status pendaftaran untuk calon partner. Tanpa data pribadi."""

    status = serializers.SerializerMethodField()
    alasan_penolakan = serializers.SerializerMethodField()
    alasan_penangguhan = serializers.SerializerMethodField()

    class Meta:
        model = Partner
        fields = ["nama_usaha", "status", "created_at", "alasan_penolakan", "alasan_penangguhan"]

    def get_status(self, obj):
        return normalize_status(obj.status)

    def get_alasan_penolakan(self, obj):
        if self.get_status(obj) != "ditolak":
            return None
        return obj.alasan_penolakan or "Pendaftaran ditolak oleh administrator."

    def get_alasan_penangguhan(self, obj):
        if self.get_status(obj) != "ditangguhkan":
            return None
        return obj.alasan_penangguhan or None


def _positive_int(raw, default, maximum=None):
    try:
        value = max(1, int(raw))
    except (TypeError, ValueError):
        return default
    return min(value, maximum) if maximum else value


def catalog_list(request):
    """K-06: daftar partner terverifikasi untuk M5."""
    status_filter = request.GET.get("status", "").strip()
    if status_filter and status_filter != "terverifikasi":
        return error_response(
            status.HTTP_400_BAD_REQUEST,
            "BAD_REQUEST",
            "Parameter status hanya boleh bernilai terverifikasi.",
        )

    queryset = Partner.objects.filter(status__in=VERIFIED_STATUSES)

    search = request.GET.get("q", "").strip()
    if search:
        queryset = queryset.filter(
            Q(nama_usaha__icontains=search)
            | Q(deskripsi_usaha__icontains=search)
            | Q(alamat_usaha__icontains=search)
        )

    unit_usaha_id = request.GET.get("unit_usaha_id", "").strip()
    if unit_usaha_id:
        if not unit_usaha_id.isdigit():
            return error_response(
                status.HTTP_400_BAD_REQUEST, "BAD_REQUEST", "Parameter unit_usaha_id harus berupa angka."
            )
        queryset = queryset.filter(unit_usaha_id=int(unit_usaha_id))

    category = request.GET.get("category", "").strip()
    if category:
        if category not in CATEGORIES:
            return error_response(
                status.HTTP_400_BAD_REQUEST, "BAD_REQUEST", "Parameter category hanya boleh Produk atau Jasa."
            )
        queryset = queryset.filter(kategori_usaha=category)

    page = _positive_int(request.GET.get("page"), 1)
    per_page = _positive_int(request.GET.get("per_page"), DEFAULT_PER_PAGE, MAX_PER_PAGE)
    total = queryset.count()
    start = (page - 1) * per_page
    records = queryset.order_by("-created_at", "-id")[start:start + per_page]

    return Response(
        {
            "success": True,
            "data": PublicPartnerSerializer(records, many=True).data,
            "meta": {
                "page": page,
                "per_page": per_page,
                "total": total,
                "total_pages": (total + per_page - 1) // per_page if total else 1,
            },
        },
        status=status.HTTP_200_OK,
    )


class PartnerPublicDetailView(APIView):
    """K-06: detail partner terverifikasi, dicari lewat id (integer) saja.

    Partner yang belum atau tidak lagi terverifikasi dijawab 404, sama dengan
    partner yang tidak ada, supaya status pendaftar lain tidak bocor.
    """

    def get(self, request, pk=None, identifier=None):
        partner = None
        if pk is not None:
            partner = Partner.objects.filter(pk=pk, status__in=VERIFIED_STATUSES).first()
        if partner is None:
            return error_response(status.HTTP_404_NOT_FOUND, "NOT_FOUND", MSG_PARTNER_NOT_FOUND)
        return Response({"success": True, "data": PublicPartnerSerializer(partner).data})


class RegistrationStatusView(APIView):
    """M3-US3: cek status pendaftaran memakai email usaha."""

    def get(self, request):
        email = request.GET.get("email", "").strip()
        if not email:
            return error_response(
                status.HTTP_422_UNPROCESSABLE_ENTITY, "VALIDATION_ERROR", MSG_EMAIL_REQUIRED,
                {"email": MSG_EMAIL_REQUIRED},
            )
        try:
            validate_email(email)
        except DjangoValidationError:
            return error_response(
                status.HTTP_422_UNPROCESSABLE_ENTITY, "VALIDATION_ERROR", MSG_EMAIL_INVALID,
                {"email": MSG_EMAIL_INVALID},
            )

        partner = Partner.objects.filter(email_usaha__iexact=email).order_by("-created_at").first()
        if partner is None:
            return error_response(status.HTTP_404_NOT_FOUND, "NOT_FOUND", MSG_REGISTRATION_NOT_FOUND)
        return Response({"success": True, "data": RegistrationStatusSerializer(partner).data})


class UnitUsahaListView(APIView):
    """K-02: daftar unit usaha aktif dari M2, untuk form pendaftaran."""

    def get(self, request):
        try:
            units = m2_client.list_unit_usaha()
        except m2_client.M2Unavailable:
            return error_response(status.HTTP_503_SERVICE_UNAVAILABLE, "M2_UNAVAILABLE", MSG_M2_UNAVAILABLE)
        return Response({"success": True, "data": units, "meta": {"total": len(units)}})
