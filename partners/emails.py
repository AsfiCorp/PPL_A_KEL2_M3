"""Email M3 untuk penangguhan, banding, dan pengaktifan kembali (T23).

Email yang gagal hanya dicatat di log dan tidak membatalkan perubahan status.
Setiap fungsi mengembalikan True kalau email berhasil diserahkan ke server email.
"""
import logging

from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger(__name__)

PENUTUP = "\n\nSalam,\nAdmin Araya Business Hub"


def _send(subject, body, to):
    if not to:
        return False
    try:
        send_mail(subject, body + PENUTUP, settings.DEFAULT_FROM_EMAIL, [to])
        return True
    except Exception:  # SMTP mati, kredensial salah, timeout
        logger.exception("Email '%s' ke %s gagal dikirim", subject, to)
        return False


def send_suspension_email(partner, url):
    body = (
        f"Halo {partner.nama_usaha},\n\n"
        "Usaha Anda di Araya Business Hub sedang ditangguhkan. Selama ditangguhkan, "
        "toko Anda tidak tampil di katalog dan Anda belum bisa berjualan.\n\n"
        f"Alasan penangguhan:\n{partner.alasan_penangguhan}\n\n"
        "Kalau Anda ingin mengajukan banding, buka link berikut:\n"
        f"{url}\n\n"
        "Link ini hanya berlaku selama penangguhan ini masih berjalan."
    )
    return _send("Usaha Anda ditangguhkan", body, partner.email_usaha)


def send_appeal_received_email(appeal):
    """Pemberitahuan ke admin M3 bahwa ada banding baru."""
    partner = appeal.partner
    body = (
        f"Ada banding baru dari {partner.nama_usaha} (partner #{partner.pk}).\n\n"
        f"Isi banding:\n{appeal.isi_banding}\n\n"
        + (f"Link bukti: {appeal.link_bukti}\n\n" if appeal.link_bukti else "")
        + "Buka halaman Kelola Partner untuk menerima atau menolak banding."
    )
    return _send(f"Banding baru dari {partner.nama_usaha}", body, settings.M3_ADMIN_EMAIL)


def send_appeal_rejected_email(appeal, url):
    partner = appeal.partner
    body = (
        f"Halo {partner.nama_usaha},\n\n"
        "Banding Anda sudah kami periksa dan belum bisa diterima. Usaha Anda masih ditangguhkan.\n\n"
        f"Alasan penolakan banding:\n{appeal.alasan_penolakan}\n\n"
        "Anda boleh mengajukan banding lagi lewat link berikut:\n"
        f"{url}"
    )
    return _send("Banding Anda belum diterima", body, partner.email_usaha)


def send_activated_email(partner):
    body = (
        f"Halo {partner.nama_usaha},\n\n"
        "Banding Anda diterima. Usaha Anda sudah aktif kembali dan toko Anda tampil lagi di katalog."
    )
    return _send("Usaha Anda aktif kembali", body, partner.email_usaha)
