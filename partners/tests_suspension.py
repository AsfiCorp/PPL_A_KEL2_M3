"""Test T23: penangguhan, banding, laporan pembeli, dan aktifkan kembali. M1 selalu di-mock."""
import re
from datetime import timedelta
from unittest import mock

from django.core import mail
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from .admin_api import (
    MSG_ALASAN_BANDING_WAJIB,
    MSG_ALASAN_PENANGGUHAN_WAJIB,
    MSG_BELUM_BANDING,
    MSG_INVALID_TRANSITION,
)
from .models import Partner, PartnerAppeal, PartnerReport, PartnerStatusLog
from .suspension import current_suspension_log, read_appeal_token
from .suspension_api import (
    MSG_APPEAL_PENDING,
    MSG_ISI_BANDING_WAJIB,
    MSG_KATEGORI_WAJIB,
    MSG_KETERANGAN_WAJIB,
    MSG_LINK_EXPIRED,
    MSG_LINK_INVALID,
    MSG_NOT_SUSPENDED,
    MSG_REPORT_DUPLICATE,
)
from .tests_admin import ME_ADMIN, ME_PARTNER, AdminApiTestBase, make_partner

ADMIN = "/api/m3/v1/admin"
ALASAN = "Pesanan pembeli tidak dikirim berulang kali."


def token_from(message):
    return re.search(r"token=(\S+)", message.body).group(1)


class SuspensionTestBase(AdminApiTestBase):
    def setUp(self):
        super().setUp()
        self.public = APIClient()

    def suspend(self, partner, alasan=ALASAN):
        return self.client.post(f"{ADMIN}/partners/{partner.pk}/suspend",
                                {"alasan_penangguhan": alasan}, format="json")

    def suspended_partner(self, n=1):
        partner = make_partner(n, status="terverifikasi")
        self.assertEqual(self.suspend(partner).status_code, 200)
        partner.refresh_from_db()
        return partner

    def appeal(self, token, isi="Pesanan sudah kami kirim ulang.", **extra):
        return self.public.post("/api/m3/v1/appeals", {"token": token, "isi_banding": isi, **extra},
                                format="json")


class SuspendTest(SuspensionTestBase):
    def test_tangguhkan_dengan_alasan(self):
        partner = make_partner(1, status="terverifikasi")
        res = self.suspend(partner)
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["message"], "Partner ditangguhkan.")
        self.assertEqual(body["data"]["status"], "ditangguhkan")
        self.assertEqual(body["data"]["alasan_penangguhan"], ALASAN)
        self.assertTrue(body["email_terkirim"])
        log = PartnerStatusLog.objects.filter(partner=partner, status_sesudah="ditangguhkan").get()
        self.assertEqual(log.admin_id, ME_ADMIN["user_id"])
        self.assertEqual(log.alasan, ALASAN)

    def test_email_berisi_alasan_dan_link_banding(self):
        partner = make_partner(1, status="terverifikasi")
        self.suspend(partner)
        self.assertEqual(len(mail.outbox), 1)
        email = mail.outbox[0]
        self.assertEqual(email.to, [partner.email_usaha])
        self.assertIn(ALASAN, email.body)
        self.assertIn("/banding/?token=", email.body)

    def test_tanpa_alasan_422(self):
        partner = make_partner(1, status="terverifikasi")
        res = self.suspend(partner, alasan="   ")
        self.assertEqual(res.status_code, 422)
        self.assertEqual(res.json()["error"]["message"], MSG_ALASAN_PENANGGUHAN_WAJIB)
        self.assertEqual(res.json()["error"]["fields"], {"alasan_penangguhan": MSG_ALASAN_PENANGGUHAN_WAJIB})
        partner.refresh_from_db()
        self.assertEqual(partner.status, "terverifikasi")

    def test_bukan_terverifikasi_409_dan_tidak_ada_404(self):
        for status in ("pending", "ditolak", "ditangguhkan"):
            partner = make_partner(status, status=status)
            res = self.suspend(partner)
            self.assertEqual(res.status_code, 409, status)
            self.assertEqual(res.json()["error"]["message"], MSG_INVALID_TRANSITION)
        self.assertEqual(self.client.post(f"{ADMIN}/partners/999/suspend",
                                          {"alasan_penangguhan": "Pesanan tidak pernah dikirim."}, format="json").status_code, 404)

    def test_laporan_baru_ditindaklanjuti_dan_ditautkan(self):
        partner = make_partner(1, status="terverifikasi")
        baru = PartnerReport.objects.create(partner=partner, kategori="penipuan", device_hash="a", ip_hash="a")
        abaikan = PartnerReport.objects.create(partner=partner, kategori="penipuan", device_hash="b",
                                               ip_hash="b", status="diabaikan")
        self.suspend(partner)
        baru.refresh_from_db()
        abaikan.refresh_from_db()
        self.assertEqual(baru.status, "ditindaklanjuti")
        self.assertEqual(baru.penangguhan_log, current_suspension_log(Partner.objects.get(pk=partner.pk)))
        self.assertEqual(baru.admin_id, ME_ADMIN["user_id"])
        self.assertEqual(abaikan.status, "diabaikan")

    def test_email_gagal_tidak_membatalkan(self):
        partner = make_partner(1, status="terverifikasi")
        with mock.patch("partners.emails.send_mail", side_effect=OSError("smtp mati")), \
                self.assertLogs("partners.emails", level="ERROR"):
            res = self.suspend(partner)
        self.assertEqual(res.status_code, 200)
        self.assertFalse(res.json()["email_terkirim"])
        partner.refresh_from_db()
        self.assertEqual(partner.status, "ditangguhkan")

    def test_hanya_admin(self):
        self.get_me.return_value = ME_PARTNER
        partner = make_partner(1, status="terverifikasi")
        self.assertEqual(self.suspend(partner).status_code, 403)


class ResendEmailTest(SuspensionTestBase):
    def test_kirim_ulang_link_sama(self):
        partner = self.suspended_partner()
        res = self.client.post(f"{ADMIN}/partners/{partner.pk}/emails")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["message"], "Email penangguhan dikirim ulang.")
        self.assertEqual(len(mail.outbox), 2)
        # Token memuat waktu dalam detik, jadi yang dibandingkan isinya, bukan teksnya.
        first, second = (read_appeal_token(token_from(message)) for message in mail.outbox)
        self.assertIsNotNone(first)
        self.assertEqual(first, second)
        partner.refresh_from_db()
        self.assertEqual(partner.status, "ditangguhkan")

    def test_bukan_ditangguhkan_409(self):
        partner = make_partner(1, status="terverifikasi")
        self.assertEqual(self.client.post(f"{ADMIN}/partners/{partner.pk}/emails").status_code, 409)
        self.assertEqual(self.client.post(f"{ADMIN}/partners/999/emails").status_code, 404)

    def test_email_gagal_502(self):
        partner = self.suspended_partner()
        with mock.patch("partners.emails.send_mail", side_effect=OSError("smtp mati")), \
                self.assertLogs("partners.emails", level="ERROR"):
            res = self.client.post(f"{ADMIN}/partners/{partner.pk}/emails")
        self.assertEqual(res.status_code, 502)
        self.assertEqual(res.json()["error"]["code"], "EMAIL_FAILED")


@override_settings(M3_ADMIN_EMAIL="admin-m3@contoh.com")
class AppealTest(SuspensionTestBase):
    def test_form_dengan_token_email(self):
        partner = self.suspended_partner()
        res = self.public.get("/api/m3/v1/appeals/form", {"token": token_from(mail.outbox[0])})
        self.assertEqual(res.status_code, 200)
        data = res.json()["data"]
        self.assertEqual(data["partner_id"], partner.pk)
        self.assertEqual(data["status"], "ditangguhkan")
        self.assertEqual(data["alasan_penangguhan"], ALASAN)
        self.assertIsNone(data["banding_terakhir"])

    def test_form_token_rusak_atau_tanpa_login_401(self):
        self.suspended_partner()
        res = self.public.get("/api/m3/v1/appeals/form", {"token": "rusak"})
        self.assertEqual(res.status_code, 401)
        self.assertEqual(res.json()["error"]["message"], MSG_LINK_INVALID)
        self.assertEqual(self.public.get("/api/m3/v1/appeals/form").status_code, 401)

    def test_form_lewat_login_partner_m4(self):
        partner = self.suspended_partner()
        self.get_me.return_value = {**ME_PARTNER, "partner_id": partner.pk}
        res = self.client.get("/api/m3/v1/appeals/form")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["data"]["partner_id"], partner.pk)
        # login sah tapi bukan partner (misalnya admin) -> 403
        self.get_me.return_value = ME_ADMIN
        self.assertEqual(self.client.get("/api/m3/v1/appeals/form").status_code, 403)

    def test_ajukan_banding_dan_admin_diberi_tahu(self):
        partner = self.suspended_partner()
        token = token_from(mail.outbox[0])
        res = self.appeal(token, link_bukti="https://drive.google.com/file/d/bukti")
        self.assertEqual(res.status_code, 201)
        data = res.json()["data"]
        self.assertEqual(data["status"], "menunggu")
        self.assertEqual(data["link_bukti"], "https://drive.google.com/file/d/bukti")
        appeal = PartnerAppeal.objects.get()
        self.assertEqual(appeal.penangguhan_log, current_suspension_log(partner))
        self.assertEqual(mail.outbox[-1].to, ["admin-m3@contoh.com"])
        self.assertIn("Pesanan sudah kami kirim ulang.", mail.outbox[-1].body)

    def test_banding_lewat_login_partner(self):
        partner = self.suspended_partner()
        self.get_me.return_value = {**ME_PARTNER, "partner_id": partner.pk}
        res = self.client.post("/api/m3/v1/appeals", {"isi_banding": "Mohon ditinjau."}, format="json")
        self.assertEqual(res.status_code, 201)

    def test_hanya_satu_banding_menunggu_409(self):
        self.suspended_partner()
        token = token_from(mail.outbox[0])
        self.assertEqual(self.appeal(token).status_code, 201)
        res = self.appeal(token)
        self.assertEqual(res.status_code, 409)
        self.assertEqual(res.json()["error"], {"code": "APPEAL_PENDING", "message": MSG_APPEAL_PENDING})

    def test_isi_kosong_dan_link_bukti_salah_422(self):
        self.suspended_partner()
        token = token_from(mail.outbox[0])
        res = self.appeal(token, isi=" ")
        self.assertEqual(res.status_code, 422)
        self.assertEqual(res.json()["error"]["message"], MSG_ISI_BANDING_WAJIB)
        res = self.appeal(token, link_bukti="bukan link")
        self.assertEqual(res.status_code, 422)
        self.assertIn("link_bukti", res.json()["error"]["fields"])

    def test_partner_tidak_ditangguhkan_409(self):
        partner = make_partner(1, status="terverifikasi")
        self.get_me.return_value = {**ME_PARTNER, "partner_id": partner.pk}
        res = self.client.post("/api/m3/v1/appeals", {"isi_banding": "x"}, format="json")
        self.assertEqual(res.status_code, 409)
        self.assertEqual(res.json()["error"]["message"], MSG_NOT_SUSPENDED)

    def test_link_penangguhan_lama_ditolak(self):
        partner = self.suspended_partner()
        token_lama = token_from(mail.outbox[0])
        self.appeal(token_lama)
        self.client.post(f"{ADMIN}/partners/{partner.pk}/activate")
        # setelah aktif, link lama masih bisa dibuka dan menunjukkan usaha sudah aktif
        res = self.public.get("/api/m3/v1/appeals/form", {"token": token_lama})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["data"]["status"], "terverifikasi")
        self.assertIsNone(res.json()["data"]["alasan_penangguhan"])
        # ditangguhkan lagi: link lama tidak berlaku
        self.suspend(partner, alasan="Penangguhan kedua.")
        res = self.public.get("/api/m3/v1/appeals/form", {"token": token_lama})
        self.assertEqual(res.status_code, 401)
        self.assertEqual(res.json()["error"]["message"], MSG_LINK_EXPIRED)
        self.assertEqual(self.appeal(token_lama).status_code, 401)


@override_settings(M3_ADMIN_EMAIL="admin-m3@contoh.com")
class AdminAppealTest(SuspensionTestBase):
    def setUp(self):
        super().setUp()
        self.partner = self.suspended_partner()
        self.token = token_from(mail.outbox[0])
        self.appeal(self.token)
        self.banding = PartnerAppeal.objects.get()

    def test_daftar_banding_dengan_filter(self):
        res = self.client.get(f"{ADMIN}/appeals", {"status": "menunggu", "partner_id": self.partner.pk})
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["meta"]["total"], 1)
        self.assertEqual(body["data"][0]["nama_usaha"], self.partner.nama_usaha)
        self.assertEqual(self.client.get(f"{ADMIN}/appeals", {"status": "ditolak"}).json()["meta"]["total"], 0)
        self.assertEqual(self.client.get(f"{ADMIN}/appeals", {"status": "salah"}).status_code, 400)
        self.assertEqual(self.client.get(f"{ADMIN}/appeals", {"partner_id": "abc"}).status_code, 400)

    def test_tolak_banding(self):
        res = self.client.post(f"{ADMIN}/appeals/{self.banding.pk}/reject",
                               {"alasan": "Bukti belum dilampirkan."}, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["data"]["status"], "ditolak")
        self.assertEqual(res.json()["data"]["admin_id"], ME_ADMIN["user_id"])
        self.assertTrue(res.json()["email_terkirim"])
        self.partner.refresh_from_db()
        self.assertEqual(self.partner.status, "ditangguhkan")
        self.assertEqual(mail.outbox[-1].to, [self.partner.email_usaha])
        self.assertIn("Bukti belum dilampirkan.", mail.outbox[-1].body)
        # partner boleh mengajukan banding lagi dengan link yang sama
        self.assertEqual(self.appeal(self.token).status_code, 201)

    def test_tolak_banding_tanpa_alasan_422_sudah_diproses_409_tidak_ada_404(self):
        url = f"{ADMIN}/appeals/{self.banding.pk}/reject"
        res = self.client.post(url, {"alasan": ""}, format="json")
        self.assertEqual(res.status_code, 422)
        self.assertEqual(res.json()["error"]["message"], MSG_ALASAN_BANDING_WAJIB)
        self.client.post(url, {"alasan": "Bukti belum cukup kuat."}, format="json")
        self.assertEqual(self.client.post(url, {"alasan": "Bukti belum cukup kuat."}, format="json").status_code, 409)
        self.assertEqual(self.client.post(f"{ADMIN}/appeals/999/reject", {"alasan": "Bukti belum cukup kuat."},
                                          format="json").status_code, 404)

    def test_aktifkan_kembali_setelah_banding(self):
        res = self.client.post(f"{ADMIN}/partners/{self.partner.pk}/activate")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["message"], "Partner diaktifkan kembali.")
        data = res.json()["data"]
        self.assertEqual(data["status"], "terverifikasi")
        self.assertIsNone(data["alasan_penangguhan"])
        self.assertFalse(data["banding_menunggu"])
        self.banding.refresh_from_db()
        self.assertEqual(self.banding.status, "diterima")
        self.assertEqual(self.banding.admin_id, ME_ADMIN["user_id"])
        self.assertEqual(mail.outbox[-1].to, [self.partner.email_usaha])

    def test_aktifkan_tanpa_banding_409(self):
        self.client.post(f"{ADMIN}/appeals/{self.banding.pk}/reject", {"alasan": "Bukti belum cukup kuat."}, format="json")
        res = self.client.post(f"{ADMIN}/partners/{self.partner.pk}/activate")
        self.assertEqual(res.status_code, 409)
        self.assertEqual(res.json()["error"]["message"], MSG_BELUM_BANDING)
        partner = make_partner(2, status="terverifikasi")
        self.assertEqual(self.client.post(f"{ADMIN}/partners/{partner.pk}/activate").status_code, 409)

    def test_daftar_partner_menampilkan_banding_menunggu(self):
        res = self.client.get(f"{ADMIN}/partners", {"status": "ditangguhkan"})
        self.assertTrue(res.json()["data"][0]["banding_menunggu"])


class ReportTest(SuspensionTestBase):
    def setUp(self):
        super().setUp()
        self.partner = make_partner(1, status="terverifikasi")
        self.url = f"/api/m3/v1/partners/{self.partner.pk}/reports"

    def report(self, url=None, ua="Browser A", ip="10.0.0.1", **body):
        body.setdefault("kategori", "pesanan_tidak_dikirim")
        return self.public.post(url or self.url, body, format="json",
                                HTTP_USER_AGENT=ua, HTTP_X_REAL_IP=ip)

    def test_laporan_tersimpan_tanpa_ip(self):
        res = self.report(keterangan="diabaikan karena bukan lainnya")
        self.assertEqual(res.status_code, 201)
        self.assertEqual(res.json()["message"], "Terima kasih, laporan Anda sudah kami terima.")
        r = PartnerReport.objects.get()
        self.assertEqual((r.kategori, r.status, r.keterangan), ("pesanan_tidak_dikirim", "baru", None))
        self.assertNotIn("10.0.0.1", r.ip_hash + r.device_hash)
        self.assertEqual(len(r.ip_hash), 64)

    def test_dengan_garis_miring_akhir(self):
        self.assertEqual(self.report(url=self.url + "/").status_code, 201)

    def test_partner_tidak_terverifikasi_404(self):
        for status in ("pending", "ditolak", "ditangguhkan"):
            partner = make_partner(status, status=status)
            self.assertEqual(self.report(url=f"/api/m3/v1/partners/{partner.pk}/reports").status_code, 404)
        self.assertEqual(self.report(url="/api/m3/v1/partners/999/reports").status_code, 404)

    def test_kategori_dan_keterangan_422(self):
        res = self.report(kategori="asal")
        self.assertEqual(res.status_code, 422)
        self.assertEqual(res.json()["error"]["fields"], {"kategori": MSG_KATEGORI_WAJIB})
        res = self.report(kategori="lainnya")
        self.assertEqual(res.status_code, 422)
        self.assertEqual(res.json()["error"]["message"], MSG_KETERANGAN_WAJIB)
        self.assertEqual(self.report(kategori="lainnya", keterangan="x" * 501).status_code, 422)
        self.assertEqual(self.report(kategori="lainnya", keterangan="Toko fiktif").status_code, 201)

    def test_satu_perangkat_sekali_sehari_409(self):
        self.assertEqual(self.report().status_code, 201)
        res = self.report(kategori="penipuan")
        self.assertEqual(res.status_code, 409)
        self.assertEqual(res.json()["error"], {"code": "REPORT_DUPLICATE", "message": MSG_REPORT_DUPLICATE})
        # perangkat lain di jaringan yang sama boleh
        self.assertEqual(self.report(ua="Browser B").status_code, 201)
        # besok boleh lagi
        PartnerReport.objects.update(created_at=timezone.now() - timedelta(days=1, hours=1))
        self.assertEqual(self.report().status_code, 201)

    @override_settings(M3_REPORT_LIMIT_PER_HOUR=2)
    def test_batas_per_jaringan_429(self):
        self.assertEqual(self.report(ua="A").status_code, 201)
        self.assertEqual(self.report(ua="B").status_code, 201)
        res = self.report(ua="C")
        self.assertEqual(res.status_code, 429)
        self.assertEqual(res.json()["error"]["code"], "TOO_MANY_REQUESTS")
        self.assertEqual(self.report(ua="C", ip="10.0.0.2").status_code, 201)

    def test_admin_daftar_dan_abaikan_laporan(self):
        self.report(ua="A")
        self.report(ua="B", kategori="penipuan")
        res = self.client.get(f"{ADMIN}/reports", {"partner_id": self.partner.pk, "status": "baru"})
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["meta"]["total"], 2)
        self.assertNotIn("ip_hash", res.json()["data"][0])
        self.assertEqual(self.client.get(f"{ADMIN}/partners").json()["data"][0]["laporan_baru"], 2)
        self.assertEqual(self.client.get(f"{ADMIN}/reports", {"status": "x"}).status_code, 400)

        res = self.client.post(f"{ADMIN}/partners/{self.partner.pk}/reports/reject")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["data"], {"jumlah_diabaikan": 2})
        self.assertEqual(res.json()["message"], "2 laporan diabaikan.")
        self.assertEqual(set(PartnerReport.objects.values_list("status", flat=True)), {"diabaikan"})
        self.assertEqual(self.client.post(f"{ADMIN}/partners/999/reports/reject").status_code, 404)

    def test_laporan_admin_hanya_untuk_admin(self):
        self.get_me.return_value = ME_PARTNER
        self.assertEqual(self.client.get(f"{ADMIN}/reports").status_code, 403)
        self.assertEqual(APIClient().get(f"{ADMIN}/appeals").status_code, 401)
