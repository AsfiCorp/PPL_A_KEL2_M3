"""Test K-02: unit usaha dari Modul 2. M2 selalu di-mock, tidak pernah dipanggil sungguhan."""
import io
import json
import urllib.error
from unittest import mock

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse
from rest_framework.test import APIClient

from . import m2_client
from .admin_api import serialize_admin_partner
from .models import Partner
from .serializers import PartnerRegistrationSerializer

URL = "/api/m3/v1/unit-usaha"
M2_URL = "http://m2.test"

M2_BODY = {
    "success": True,
    "data": [
        {"id": 2, "kode_unik": "UNIT-002", "nama": "Kedai Kopi Senja", "status": "aktif",
         "kategori": {"id": 1, "nama": "Kuliner"}, "divisi": {"id": 1, "nama": "Operasional"}},
        {"id": 1, "kode_unik": "UNIT-001", "nama": "Warung Nasi Berkah", "status": "aktif",
         "kategori": {"id": 1, "nama": "Kuliner"}, "divisi": None},
        {"id": 3, "kode_unik": "UNIT-003", "nama": "Toko Tutup", "status": "tidak aktif",
         "kategori": None, "divisi": None},
    ],
}


def _fake_response(payload):
    res = mock.MagicMock()
    res.read.return_value = json.dumps(payload).encode()
    res.__enter__.return_value = res
    return res


@override_settings(M2_BASE_URL=M2_URL)
class M2TestBase(TestCase):
    def setUp(self):
        cache.clear()
        patcher = mock.patch("partners.m2_client.urllib.request.urlopen")
        self.urlopen = patcher.start()
        self.addCleanup(patcher.stop)
        self.urlopen.return_value = _fake_response(M2_BODY)

    def m2_down(self):
        self.urlopen.side_effect = urllib.error.URLError("timeout")


class UnitUsahaListTest(M2TestBase):
    def test_list_aktif_saja_dan_urut_nama(self):
        res = APIClient().get(URL)
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertTrue(body["success"])
        self.assertEqual([u["id"] for u in body["data"]], [2, 1])  # "Kedai" sebelum "Warung"
        self.assertEqual(body["data"][0], {
            "id": 2, "kode": "UNIT-002", "nama": "Kedai Kopi Senja",
            "kategori": "Kuliner", "divisi": "Operasional",
        })
        self.assertIsNone(body["data"][1]["divisi"])
        self.assertEqual(body["meta"]["total"], 2)
        req = self.urlopen.call_args.args[0]
        self.assertEqual(req.full_url, f"{M2_URL}/api/v1/unit-usaha")

    def test_tanpa_garis_miring_akhir_juga_bisa(self):
        self.assertEqual(APIClient().get(URL + "/").status_code, 200)

    def test_hasil_di_cache(self):
        APIClient().get(URL)
        APIClient().get(URL)
        self.assertEqual(self.urlopen.call_count, 1)

    def test_m2_mati_503(self):
        self.m2_down()
        res = APIClient().get(URL)
        self.assertEqual(res.status_code, 503)
        self.assertEqual(res.json()["error"]["code"], "M2_UNAVAILABLE")

    def test_kegagalan_m2_di_cache_sebentar(self):
        self.m2_down()
        APIClient().get(URL)
        APIClient().get(URL)
        self.assertEqual(self.urlopen.call_count, m2_client.ATTEMPTS)  # dicoba ulang sekali, lalu tidak dipanggil lagi

    def test_respons_m2_rusak_dianggap_mati(self):
        for body in ({"success": True, "data": {"id": 1}}, ["bukan", "objek"]):
            cache.clear()
            self.urlopen.return_value = _fake_response(body)
            self.assertEqual(APIClient().get(URL).status_code, 503)

    def test_http_error_m2(self):
        self.urlopen.side_effect = urllib.error.HTTPError(M2_URL, 500, "err", {}, io.BytesIO(b"{}"))
        self.assertEqual(APIClient().get(URL).status_code, 503)


class UnitUsahaRetryTest(M2TestBase):
    """M2 kadang gagal sesaat: coba ulang dan pakai daftar terakhir."""

    def test_gagal_sekali_lalu_berhasil(self):
        self.urlopen.side_effect = [urllib.error.URLError("reset"), _fake_response(M2_BODY)]
        res = APIClient().get(URL)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["meta"]["total"], 2)
        self.assertEqual(self.urlopen.call_count, 2)

    def test_m2_mati_pakai_daftar_terakhir(self):
        APIClient().get(URL)  # berhasil, tersimpan sebagai daftar terakhir
        cache.delete(m2_client.CACHE_KEY)  # cache 10 menit habis
        self.m2_down()
        with self.assertLogs("partners.m2_client", "WARNING") as logs:
            res = APIClient().get(URL)
        self.assertEqual(res.status_code, 200)
        self.assertEqual([u["id"] for u in res.json()["data"]], [2, 1])
        self.assertIn("memakai daftar terakhir", logs.output[0])
        self.assertIn("timeout", logs.output[0])  # penyebab ikut dicatat

    def test_kegagalan_di_cache_15_detik(self):
        self.m2_down()
        with mock.patch.object(m2_client.cache, "set", wraps=m2_client.cache.set) as cache_set:
            APIClient().get(URL)
        cache_set.assert_any_call(m2_client.CACHE_KEY, m2_client.FAILED, 15)


class UnitUsahaValidationTest(M2TestBase):
    def _errors(self, unit_id):
        s = PartnerRegistrationSerializer(data={"unit_usaha_id": unit_id}, partial=True)
        s.is_valid()
        return s.errors

    def test_unit_aktif_diterima(self):
        self.assertNotIn("unit_usaha_id", self._errors(1))

    def test_unit_tidak_ada_ditolak(self):
        self.assertEqual(
            self._errors(99)["unit_usaha_id"], ["Unit usaha tidak ditemukan atau tidak aktif."]
        )

    def test_unit_tidak_aktif_ditolak(self):
        self.assertIn("unit_usaha_id", self._errors(3))

    def test_kosong_tidak_memanggil_m2(self):
        self.assertNotIn("unit_usaha_id", self._errors(None))
        self.urlopen.assert_not_called()

    def test_m2_mati_pendaftaran_tetap_jalan(self):
        self.m2_down()
        self.assertNotIn("unit_usaha_id", self._errors(99))


class UnitUsahaAdminTest(M2TestBase):
    def _partner(self, unit):
        return Partner.objects.create(
            nama_usaha="Toko Uji", kategori_usaha="Produk", deskripsi_usaha="-", alamat_usaha="-",
            nomor_telepon_usaha="081234567890", email_usaha=f"uji{unit}@contoh.com", unit_usaha_id=unit,
        )

    def test_nama_unit_usaha_di_data_admin(self):
        self.assertEqual(serialize_admin_partner(self._partner(2))["unit_usaha_nama"], "Kedai Kopi Senja")

    def test_unit_kosong_tidak_memanggil_m2(self):
        self.assertIsNone(serialize_admin_partner(self._partner(None))["unit_usaha_nama"])
        self.urlopen.assert_not_called()

    def test_m2_mati_nama_kosong(self):
        self.m2_down()
        self.assertIsNone(serialize_admin_partner(self._partner(2))["unit_usaha_nama"])

    def test_tanpa_m2_base_url_tidak_memanggil_m2(self):
        with override_settings(M2_BASE_URL=""):
            with self.assertRaises(m2_client.M2Unavailable):
                m2_client.list_unit_usaha()
        self.urlopen.assert_not_called()


class UnitUsahaFormTest(M2TestBase):
    """Pilihan unit usaha di form pendaftaran (K-02)."""

    def test_form_menampilkan_unit_aktif(self):
        html = self.client.get(reverse("partner_ui:partner-registration")).content.decode()
        self.assertIn('name="unit_usaha_id"', html)
        self.assertIn('<option value="2" >Kedai Kopi Senja</option>', html)
        self.assertIn("Warung Nasi Berkah", html)
        self.assertNotIn("Toko Tutup", html)

    def test_m2_mati_pilihan_dinonaktifkan_tanpa_name(self):
        self.m2_down()
        html = self.client.get(reverse("partner_ui:partner-registration")).content.decode()
        self.assertIn("Data unit usaha sedang tidak tersedia", html)
        self.assertNotIn('name="unit_usaha_id"', html)

    def test_cek_langkah_unit_kosong_tidak_error(self):
        res = self.client.post(reverse("partner_ui:check-step"), {"unit_usaha_id": ""})
        self.assertNotIn("unit_usaha_id", res.json()["errors"])

    def test_cek_langkah_unit_tidak_aktif_ditolak(self):
        res = self.client.post(reverse("partner_ui:check-step"), {"unit_usaha_id": "3"})
        self.assertEqual(res.json()["errors"]["unit_usaha_id"], "Unit usaha tidak ditemukan atau tidak aktif.")
