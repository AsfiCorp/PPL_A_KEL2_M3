"""Password akun partner sampai akun M1 dibuat (T22).

`POST /api/m1/v1/users` meminta password asli, lalu M1 menyimpannya sebagai
bcrypt. Karena itu M3 menyimpan password **terenkripsi** (bisa dibuka kembali
hanya dengan kunci di env `M3_PASSWORD_KEY`), lalu menghapusnya setelah akun M1
dibuat atau pendaftaran ditolak. Jangan pernah menampilkan, mencatat di log,
atau mengirim nilai ini di respons API.
"""
import base64
import hashlib
import re

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings

MSG_PASSWORD_RULE = "Password minimal 8 karakter dan mengandung kombinasi huruf serta angka."
MSG_PASSWORD_PANJANG = "Password terlalu panjang, maksimal 72 karakter."
MSG_PASSWORD_EMAIL = "Password tidak boleh sama dengan email."


class PasswordDecryptError(Exception):
    """Password tidak bisa dibuka (kunci berubah atau data rusak)."""


def password_rule_error(password, emails=()):
    """Aturan password M1. Kembalikan pesan error, atau None kalau lolos."""
    if password is None:
        return None
    value = str(password)
    if (
        len(value) < 8
        or not re.search(r"[A-Za-z]", value)
        or not re.search(r"\d", value)
    ):
        return MSG_PASSWORD_RULE
    if len(value.encode("utf-8")) > 72:  # batas bcrypt di M1
        return MSG_PASSWORD_PANJANG
    if any(e and value.lower() == str(e).strip().lower() for e in emails):
        return MSG_PASSWORD_EMAIL
    return None


def _fernet():
    key = getattr(settings, "M3_PASSWORD_KEY", "")
    if not key:
        # Cadangan untuk lokal dan test: kunci diturunkan dari SECRET_KEY.
        # Di Vercel wajib mengisi M3_PASSWORD_KEY (Fernet.generate_key()).
        key = base64.urlsafe_b64encode(hashlib.sha256(settings.SECRET_KEY.encode()).digest())
    return Fernet(key)


def encrypt_password(raw):
    return _fernet().encrypt(str(raw).encode("utf-8")).decode("ascii")


def decrypt_password(token):
    try:
        return _fernet().decrypt(str(token).encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError) as exc:
        raise PasswordDecryptError("Password tersimpan tidak bisa dibuka") from exc
