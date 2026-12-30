"""Event M3 ke Modul 5 (T24).

M3 mengirim `partner.approved`, `partner.suspended`, dan `partner.activated` ke
`POST {M5_BASE_URL}/api/m5/v1/events` dengan header `X-Service-Key` berisi M3_EVENT_SERVICE_KEY,
kunci khusus event ke M5 (dibuat M3, nilainya diberikan ke M5 lewat jalur pribadi).
Kalau M3_EVENT_SERVICE_KEY kosong, M3_SERVICE_KEY dipakai sebagai cadangan.
Envelope mengikuti Panduan API Bersama bab 5.

Alur:
1. Event disimpan dulu di tabel `partner_event_outbox`, lalu langsung dikirim (timeout 5 detik).
2. Kalau M5 tidak menjawab 2xx, event dicoba lagi 3 kali dengan jeda 1, 5, dan 30 menit
   memakai `event_id` yang sama. Setelah itu status `failed` dan dicatat di log.
3. Pengiriman ulang dijalankan `retry_due()`, dipanggil endpoint internal
   `/api/m3/v1/internal/events/retry` (dilindungi CRON_SECRET), dan juga setiap kali
   M5 berhasil menerima event baru.

Kegagalan kirim tidak pernah membatalkan perubahan status partner.
Payload tidak berisi NIK, link banding, atau data pribadi lain.
"""
import json
import logging
import urllib.error
import urllib.request
from datetime import timedelta

from django.conf import settings
from django.utils import timezone

from .models import PartnerEventOutbox

logger = logging.getLogger(__name__)

TARGET_M5 = "M5"
TIMEOUT_SECONDS = 5
RETRY_DELAYS = (timedelta(minutes=1), timedelta(minutes=5), timedelta(minutes=30))
FLUSH_LIMIT_AFTER_SUCCESS = 5

PARTNER_APPROVED = "partner.approved"
PARTNER_SUSPENDED = "partner.suspended"
PARTNER_ACTIVATED = "partner.activated"


def _service_key():
    """Kunci X-Service-Key untuk M5. Kunci khusus M5 dipakai supaya kunci M3 ke M1 tidak dibagikan."""
    return settings.M3_EVENT_SERVICE_KEY or settings.M3_SERVICE_KEY


def _configured():
    return bool(settings.M5_BASE_URL and _service_key())


def build_envelope(event_id, event_type, partner):
    from .admin_api import normalize_status  # hindari impor melingkar

    return {
        "event_id": str(event_id),
        "event_type": event_type,
        "source_module": "M3",
        "occurred_at": timezone.localtime().isoformat(timespec="seconds"),
        "recipient_role": None,
        "payload": {
            "partner_id": partner.id,
            "user_id": partner.m1_user_id,
            "unit_usaha_id": partner.unit_usaha_id,
            "name": partner.nama_usaha,
            "category": partner.kategori_usaha,
            "status": normalize_status(partner.status),
        },
    }


def _post(envelope):
    """Kirim satu event ke M5. Kembalikan None kalau diterima, atau teks galat."""
    req = urllib.request.Request(
        f"{settings.M5_BASE_URL.rstrip('/')}/api/m5/v1/events",
        data=json.dumps(envelope).encode(),
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "X-Service-Key": _service_key(),
        },
    )
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_SECONDS) as res:
            if 200 <= res.status < 300:
                return None
            return f"HTTP {res.status}"
    except urllib.error.HTTPError as exc:
        return f"HTTP {exc.code}"
    except (urllib.error.URLError, TimeoutError, OSError):
        return "M5 tidak bisa dihubungi"


def deliver(row):
    """Coba kirim satu baris outbox. Kembalikan True kalau M5 menerimanya.

    Jadwal percobaan berikutnya disimpan SEBELUM mengirim (klaim optimistis lewat
    `attempts`), supaya dua proses tidak mengirim baris yang sama bersamaan dan
    event tetap terjadwal ulang kalau proses mati di tengah jalan.
    """
    if not _configured():
        logger.info("Event %s belum dikirim: M5_BASE_URL atau M3_EVENT_SERVICE_KEY kosong", row.event_id)
        return False

    now = timezone.now()
    tried = row.attempts
    claim = {"attempts": tried + 1}
    if tried < len(RETRY_DELAYS):
        claim["next_retry_at"] = now + RETRY_DELAYS[tried]
    else:
        claim.update(next_retry_at=None, status=PartnerEventOutbox.Status.FAILED)
    claimed = PartnerEventOutbox.objects.filter(
        pk=row.pk, status=PartnerEventOutbox.Status.PENDING, attempts=tried,
    ).update(**claim)
    if not claimed:
        return False

    error = _post(row.payload)
    if error is None:
        PartnerEventOutbox.objects.filter(pk=row.pk).update(
            status=PartnerEventOutbox.Status.SENT, sent_at=timezone.now(),
            next_retry_at=None, last_error=None,
        )
        return True

    PartnerEventOutbox.objects.filter(pk=row.pk).update(last_error=error[:500])
    if "status" in claim:
        logger.error("Event %s %s ke M5 gagal setelah %s percobaan: %s",
                     row.event_type, row.event_id, tried + 1, error)
    else:
        logger.warning("Event %s %s ke M5 gagal (%s), dicoba lagi %s",
                       row.event_type, row.event_id, error, claim["next_retry_at"].isoformat())
    return False


def retry_due(limit=20):
    """Kirim ulang event yang jadwalnya sudah lewat. Kembalikan ringkasan jumlah."""
    if not _configured():
        return {"dicoba": 0, "terkirim": 0}
    rows = list(
        PartnerEventOutbox.objects.filter(
            status=PartnerEventOutbox.Status.PENDING, next_retry_at__lte=timezone.now(),
        ).order_by("next_retry_at", "id")[:limit]
    )
    sent = sum(1 for row in rows if deliver(row))
    return {"dicoba": len(rows), "terkirim": sent}


def publish(event_type, partner):
    """Simpan event ke outbox lalu langsung kirim ke M5. Tidak pernah melempar error.

    Dipanggil setelah transaksi perubahan status selesai. Kalau M5 menerima,
    sisa event yang tertunda ikut dikirim (paling banyak FLUSH_LIMIT_AFTER_SUCCESS).
    """
    try:
        row = PartnerEventOutbox(event_type=event_type, target=TARGET_M5, payload={})
        row.payload = build_envelope(row.event_id, event_type, partner)
        row.next_retry_at = timezone.now()
        row.save()
    except Exception:  # noqa: BLE001 - event tidak boleh menggagalkan aksi admin
        logger.exception("Event %s partner %s gagal disimpan ke outbox", event_type, partner.pk)
        return None

    try:
        if deliver(row):
            retry_due(limit=FLUSH_LIMIT_AFTER_SUCCESS)
    except Exception:  # noqa: BLE001
        logger.exception("Event %s gagal diproses, tetap di outbox", row.event_id)
    return row
