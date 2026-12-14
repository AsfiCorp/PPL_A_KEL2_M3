"""Test T24: GET /partners/me/status (guard.js M4) dan GET /dashboard-summary (K-03 M2).
M1 selalu di-mock."""
from datetime import timedelta

from django.core import mail
from django.test import override_settings
from django.utils import timezone
from rest_framework.test import APIClient

from .m1_client import M1Unavailable
from .models import Partner, PartnerAppeal
from .tests_admin import ME_ADMIN, ME_PARTNER, make_partner
from .tests_suspension import ADMIN, SuspensionTestBase, token_from

ME_STATUS = "/api/m3/v1/partners/me/status"
SUMMARY = "/api/m3/v1/dashboard-summary"
M2_KEY = "kunci-m2-untuk-test-minimal-32-byte-xx"

DATA_PRIBADI = ("nik", "penanggung_jawab_nik", "tanggal_lahir", "ktp", "foto_pemegang_ktp",
                "email_usaha", "nomor_telepon_usaha", "password_encrypted")


class MeStatusTest(SuspensionTestBase):
    def as_partner(self, partner):
        self.get_me.return_value = {**ME_PARTNER, "partner_id": partner.pk}

    def test_tanpa_token_401(self):
        self.client.credentials()
        res = self.client.get(ME_STATUS)
        self.assertEqual(res.status_code, 401)
        self.assertEqual(res.json()["error"]["code"], "UNAUTHENTICATED")

    def test_token_bukan_partner_403(self):
        self.get_me.return_value = ME_ADMIN
        res = self.client.get(ME_STATUS)
        self.assertEqual(res.status_code, 403)
        self.assertEqual(res.json()["error"]["code"], "FORBIDDEN")

    def test_partner_tidak_ada_di_m3_404(self):
        self.get_me.return_value = {**ME_PARTNER, "partner_id": 99999}
        res = self.client.get(ME_STATUS)
        self.assertEqual(res.status_code, 404)
        self.assertEqual(res.json()["error"]["code"], "NOT_FOUND")

    def test_m1_mati_503(self):
        self.get_me.side_effect = M1Unavailable()
        res = self.client.get(ME_STATUS)
        self.assertEqual(res.status_code, 503)
        self.assertEqual(res.json()["error"]["code"], "M1_UNAVAILABLE")

    def test_terverifikasi_boleh_beraktivitas(self):
        partner = make_partner(1, status="terverifikasi")
        self.as_partner(partner)
        res = self.client.get(ME_STATUS)
        self.assertEqual(res.status_code, 200)
        data = res.json()["data"]
        self.assertEqual(data, {
            "partner_id": partner.pk, "nama_usaha": "Toko 1", "status": "terverifikasi",
            "boleh_beraktivitas": True, "alasan_penangguhan": None, "status_banding": None,
            "appeal_url": "/m3/banding",
        })
        for field in DATA_PRIBADI:
            self.assertNotIn(field, data)

    def test_juga_tanpa_garis_miring_akhir(self):
        partner = make_partner(1, status="terverifikasi")
        self.as_partner(partner)
        self.assertEqual(self.client.get(ME_STATUS + "/").status_code, 200)

    def test_ditangguhkan_belum_banding(self):
        partner = self.suspended_partner()
        self.as_partner(partner)
        data = self.client.get(ME_STATUS).json()["data"]
        self.assertEqual(data["status"], "ditangguhkan")
        self.assertFalse(data["boleh_beraktivitas"])
        self.assertEqual(data["alasan_penangguhan"], partner.alasan_penangguhan)
        self.assertEqual(data["status_banding"], "belum_ada")

    def test_ditangguhkan_banding_menunggu_lalu_ditolak(self):
        partner = self.suspended_partner()
        self.assertEqual(self.appeal(token_from(mail.outbox[-1])).status_code, 201)
        self.as_partner(partner)
        self.assertEqual(self.client.get(ME_STATUS).json()["data"]["status_banding"], "menunggu")

        appeal = PartnerAppeal.objects.get(partner=partner)
        self.get_me.return_value = ME_ADMIN
        res = self.client.post(f"{ADMIN}/appeals/{appeal.pk}/reject",
                               {"alasan": "Bukti belum cukup."}, format="json")
        self.assertEqual(res.status_code, 200)
        self.as_partner(partner)
        self.assertEqual(self.client.get(ME_STATUS).json()["data"]["status_banding"], "ditolak")

    def test_banding_dari_penangguhan_lama_tidak_dihitung(self):
        partner = self.suspended_partner()
        PartnerAppeal.objects.create(partner=partner, penangguhan_log=None, isi_banding="lama",
                                     status=PartnerAppeal.Status.DITOLAK)
        self.as_partner(partner)
        self.assertEqual(self.client.get(ME_STATUS).json()["data"]["status_banding"], "belum_ada")

    def test_pending_dan_ditolak_tidak_boleh_beraktivitas(self):
        for n, status in ((1, "pending"), (2, "ditolak")):
            partner = make_partner(n, status=status)
            self.as_partner(partner)
            data = self.client.get(ME_STATUS).json()["data"]
            self.assertEqual(data["status"], status)
            self.assertFalse(data["boleh_beraktivitas"])
            self.assertIsNone(data["status_banding"])


@override_settings(M2_SERVICE_KEY=M2_KEY)
class DashboardSummaryTest(SuspensionTestBase):
    def setUp(self):
        super().setUp()
        make_partner(1, status="pending", unit=1)
        make_partner(2, status="pending", unit=2)
        make_partner(3, status="terverifikasi", unit=1)
        make_partner(4, status="ditolak", unit=1)
        make_partner(5, status="ditangguhkan", unit=2)
        self.m2 = APIClient()
        self.m2.credentials(HTTP_X_SERVICE_KEY=M2_KEY)

    def test_dengan_token_m1(self):
        res = self.client.get(SUMMARY)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json(), {"success": True, "data": {
            "total_partners": 5, "total_pending": 2, "total_terverifikasi": 1,
            "total_ditolak": 1, "total_ditangguhkan": 1}})

    def test_token_partner_juga_boleh(self):
        self.get_me.return_value = ME_PARTNER
        self.assertEqual(self.client.get(SUMMARY).status_code, 200)

    def test_dengan_service_key_m2(self):
        res = self.m2.get(SUMMARY + "/")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["data"]["total_partners"], 5)
        self.get_me.assert_not_called()

    def test_service_key_salah_401(self):
        self.m2.credentials(HTTP_X_SERVICE_KEY="kunci-salah")
        res = self.m2.get(SUMMARY)
        self.assertEqual(res.status_code, 401)
        self.assertEqual(res.json()["error"]["code"], "UNAUTHENTICATED")

    @override_settings(M2_SERVICE_KEY="")
    def test_service_key_belum_diatur_401(self):
        self.assertEqual(self.m2.get(SUMMARY).status_code, 401)

    def test_tanpa_token_401(self):
        res = APIClient().get(SUMMARY)
        self.assertEqual(res.status_code, 401)
        self.assertEqual(res.json()["error"]["code"], "UNAUTHENTICATED")

    def test_filter_unit_usaha(self):
        data = self.m2.get(SUMMARY, {"unit_usaha_id": 2}).json()["data"]
        self.assertEqual(data, {"total_partners": 2, "total_pending": 1, "total_terverifikasi": 0,
                                "total_ditolak": 0, "total_ditangguhkan": 1})

    def test_filter_tanggal(self):
        lama = timezone.now() - timedelta(days=40)
        Partner.objects.filter(nama_usaha__in=["Toko 1", "Toko 2"]).update(created_at=lama)
        hari_ini = timezone.localdate().isoformat()
        data = self.m2.get(SUMMARY, {"from": hari_ini, "to": hari_ini}).json()["data"]
        self.assertEqual(data["total_partners"], 3)
        self.assertEqual(data["total_pending"], 0)

    def test_tanpa_data_semua_nol(self):
        data = self.m2.get(SUMMARY, {"unit_usaha_id": 777}).json()["data"]
        self.assertEqual(set(data.values()), {0})

    def test_parameter_tidak_valid_422(self):
        for params, field in (({"from": "14-12-2026"}, "from"),
                              ({"to": "besok"}, "to"),
                              ({"from": "2026-12-31", "to": "2026-12-01"}, "from"),
                              ({"unit_usaha_id": "abc"}, "unit_usaha_id")):
            res = self.m2.get(SUMMARY, params)
            self.assertEqual(res.status_code, 422, params)
            self.assertEqual(res.json()["error"]["code"], "VALIDATION_ERROR")
            self.assertIn(field, res.json()["error"]["fields"])
