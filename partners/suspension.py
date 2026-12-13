"""Penangguhan dan link banding (T23).

Link banding di email berisi token yang ditandatangani (django.core.signing) dan
terikat ke penangguhan yang sedang berjalan, yaitu baris log saat partner
ditangguhkan. Kalau partner ditangguhkan lagi, link dari penangguhan lama ditolak.
"""
from django.conf import settings
from django.core import signing

from .models import Partner, PartnerStatusLog

_SALT = "m3.banding"
DITANGGUHKAN = Partner.StatusPendaftaran.DITANGGUHKAN


def current_suspension_log(partner):
    """Log penangguhan yang sedang berjalan, atau None kalau partner tidak ditangguhkan."""
    if partner.status != DITANGGUHKAN:
        return None
    return (
        PartnerStatusLog.objects.filter(partner=partner, status_sesudah=DITANGGUHKAN)
        .order_by("-id").first()
    )


def make_appeal_token(partner, suspension_log):
    return signing.dumps({"p": partner.pk, "s": suspension_log.pk}, salt=_SALT)


def read_appeal_token(token):
    """Kembalikan (partner_id, suspension_log_id), atau None kalau token tidak sah."""
    if not isinstance(token, str) or not token:
        return None
    try:
        data = signing.loads(token, salt=_SALT)
        return int(data["p"]), int(data["s"])
    except (signing.BadSignature, KeyError, TypeError, ValueError):
        return None


def appeal_url(request, partner, suspension_log):
    """Link halaman banding untuk email. Mengikuti domain yang dipakai admin (M3 atau portal M1)."""
    token = make_appeal_token(partner, suspension_log)
    return request.build_absolute_uri(f"{settings.M3_BASE_PATH}/banding/?token={token}")
