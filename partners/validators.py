import re
from pathlib import Path
from rest_framework import serializers


MSG_EMAIL_TIDAK_VALID = "Format email tidak valid."
MSG_EMAIL_TANPA_AT = "Format email tidak valid, harus ada tanda @. Contoh: nama@email.com"


def email_format_message(value):
    """Pesan untuk email yang formatnya salah."""
    return MSG_EMAIL_TIDAK_VALID if "@" in str(value) else MSG_EMAIL_TANPA_AT


def validate_nik(value):
    """
    Validasi NIK penanggung jawab:
    Wajib tepat 16 digit angka.
    """
    if value is None:
        return value

    cleaned = str(value).strip()
    if not cleaned:
        raise serializers.ValidationError("NIK penanggung jawab wajib diisi.")

    if not re.match(r'^\d{16}$', cleaned):
        raise serializers.ValidationError("NIK penanggung jawab harus tepat 16 digit angka.")

    return cleaned


MSG_TELEPON_TIDAK_VALID = "Nomor telepon harus 9–15 digit angka, contoh: 081234567890."


def validate_phone(value):
    """Nomor telepon usaha: 9–15 digit, boleh diawali + dan memakai spasi atau tanda hubung."""
    cleaned = re.sub(r"[\s-]", "", str(value))
    if not re.fullmatch(r"\+?[0-9]{9,15}", cleaned):
        raise serializers.ValidationError(MSG_TELEPON_TIDAK_VALID)
    return value


def validate_image_document(file_obj, field_label="foto", max_size_mb=5):
    """
    Validasi berkas dokumen unggahan (foto KTP, foto memegang KTP, profil usaha):
    - Format berkas: JPG, JPEG, PNG.
    - Ukuran berkas: Maksimal 5 MB.
    """
    if not file_obj:
        return file_obj

    max_bytes = max_size_mb * 1024 * 1024
    if file_obj.size > max_bytes:
        raise serializers.ValidationError(f"Ukuran berkas {field_label} maksimal {max_size_mb} MB.")

    allowed_extensions = {'.jpg', '.jpeg', '.png'}
    ext = Path(file_obj.name).suffix.lower()
    content_type = getattr(file_obj, 'content_type', '').lower()

    if ext not in allowed_extensions:
        raise serializers.ValidationError(f"Format berkas {field_label} harus berupa gambar JPG atau PNG.")

    if content_type and not (
        content_type in {'image/jpeg', 'image/png', 'image/jpg'}
        or content_type.startswith('image/')
    ):
        raise serializers.ValidationError(f"Format berkas {field_label} harus berupa gambar JPG atau PNG.")

    return file_obj


def validate_strong_password(value):
    """
    Validasi keamanan password akun mitra:
    - Minimal 8 karakter.
    - Mengandung kombinasi huruf (alfabet) dan angka (numerik).
    """
    if value is None:
        return value

    password_str = str(value)
    if len(password_str) < 8 or not re.search(r'[A-Za-z]', password_str) or not re.search(r'\d', password_str):
        raise serializers.ValidationError(
            "Password minimal 8 karakter dan mengandung kombinasi huruf serta angka."
        )

    return value


# ---------------------------------------------------------------------------
# Alasan admin (BUG-006 QA Sprint 2): alasan penolakan, penangguhan, dan
# penolakan banding dikirim ke partner lewat email dan halaman status, jadi
# isinya harus berupa keterangan yang jelas, bukan simbol saja seperti "@#".
# Dipakai bersama oleh API admin dan halaman admin.
# ---------------------------------------------------------------------------
ALASAN_MIN_LENGTH = 10
ALASAN_MAX_LENGTH = 500
MSG_ALASAN_TIDAK_VALID = (
    "Alasan wajib diisi dengan keterangan yang jelas "
    "(minimal 10 karakter dan mengandung huruf/angka, maksimal 500 karakter)."
)


def alasan_error(value):
    """Kembalikan None kalau alasan (sudah di-strip) valid, atau pesan galat."""
    if not isinstance(value, str):
        return MSG_ALASAN_TIDAK_VALID
    alasan = value.strip()
    if not ALASAN_MIN_LENGTH <= len(alasan) <= ALASAN_MAX_LENGTH:
        return MSG_ALASAN_TIDAK_VALID
    if not any(ch.isalnum() for ch in alasan):
        return MSG_ALASAN_TIDAK_VALID
    return None


# ---------------------------------------------------------------------------
# Usia pendaftar (BUG-003 QA Sprint 2): KTP baru dimiliki mulai usia 17 tahun.
# ---------------------------------------------------------------------------
USIA_MINIMAL = 17
MSG_USIA_MINIMAL = "Usia minimal 17 tahun sesuai syarat KTP."
MSG_TANGGAL_LAHIR_MASA_DEPAN = "Tanggal lahir tidak boleh melewati hari ini."


def hitung_usia(tanggal_lahir, hari_ini):
    return hari_ini.year - tanggal_lahir.year - (
        (hari_ini.month, hari_ini.day) < (tanggal_lahir.month, tanggal_lahir.day)
    )


def validate_usia_minimal(tanggal_lahir, hari_ini=None):
    """Tolak tanggal lahir di masa depan dan pendaftar di bawah 17 tahun."""
    if tanggal_lahir is None:
        return tanggal_lahir
    if hari_ini is None:
        from django.utils import timezone
        hari_ini = timezone.localdate()
    if tanggal_lahir > hari_ini:
        raise serializers.ValidationError(MSG_TANGGAL_LAHIR_MASA_DEPAN)
    if hitung_usia(tanggal_lahir, hari_ini) < USIA_MINIMAL:
        raise serializers.ValidationError(MSG_USIA_MINIMAL)
    return tanggal_lahir
