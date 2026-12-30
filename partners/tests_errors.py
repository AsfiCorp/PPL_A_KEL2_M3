"""Respons gagal yang seragam untuk frontend: selalu JSON {success: false, error: {code, message}}."""
from unittest import mock

from django.core.cache import cache
from django.test import TestCase, override_settings

from partners.models import Partner

URL_PARTNERS = "/api/m3/v1/partners/"
URL_REGISTRATIONS = "/api/m3/v1/registrations"
URL_ADMIN_LIST = "/api/m3/v1/admin/partners"

ALL_SLUGS = ["partner.vendor.view", "partner.vendor.approve", "partner.vendor.reject",
             "partner.vendor.suspend", "partner.vendor.activate", "partner.partnership.manage"]
ME_ADMIN = {"user_id": 1, "name": "Admin", "role": "admin_partner", "permissions": ALL_SLUGS, "partner_id": None,
            "unit_usaha_id": None, "is_super_admin": False}


def payload(**extra):
    data = {
        "nama_usaha": "Kopi Error Test",
        "kategori_usaha": "Produk",
        "deskripsi_usaha": "Kedai kopi",
        "alamat_usaha": "Jl. Dago No. 1, Bandung",
        "nomor_telepon_usaha": "081234567890",
        "email_usaha": "kopi.error@contoh.com",
    }
    data.update(extra)
    return data


class ErrorEnvelopeMixin:
    def assertError(self, res, status_code, code):
        self.assertEqual(res.status_code, status_code)
        self.assertTrue(res["Content-Type"].startswith("application/json"), res["Content-Type"])
        body = res.json()
        self.assertIs(body["success"], False)
        self.assertEqual(body["error"]["code"], code)
        self.assertTrue(body["error"]["message"])
        return body


class PublicFrameworkErrorTest(ErrorEnvelopeMixin, TestCase):
    def test_json_rusak_400_bad_request(self):
        res = self.client.post(URL_PARTNERS, data="{rusak", content_type="application/json")
        body = self.assertError(res, 400, "BAD_REQUEST")
        self.assertEqual(body["error"]["message"], "Format data yang dikirim tidak valid.")

    def test_jenis_data_tidak_didukung_415(self):
        res = self.client.post(URL_PARTNERS, data="halo", content_type="text/plain")
        self.assertError(res, 415, "UNSUPPORTED_MEDIA_TYPE")

    def test_metode_salah_405_bahasa_indonesia(self):
        for method, url in (("put", URL_PARTNERS), ("delete", "/api/m3/v1/partners/1/"),
                            ("post", URL_REGISTRATIONS)):
            res = getattr(self.client, method)(url)
            body = self.assertError(res, 405, "METHOD_NOT_ALLOWED")
            self.assertEqual(body["error"]["message"], "Metode tidak diizinkan untuk alamat ini.")
            self.assertTrue(res.has_header("Allow"))


class UnknownApiPathTest(ErrorEnvelopeMixin, TestCase):
    def test_alamat_api_tidak_ada_404_json(self):
        for url in ("/api/m3/v1/tidak-ada", "/api/m3/v1/admin/tidak-ada/", "/api/lain"):
            body = self.assertError(self.client.get(url), 404, "NOT_FOUND")
            self.assertEqual(body["error"]["message"], "Alamat API tidak ditemukan.")

    def test_tanpa_garis_miring_akhir_tetap_diarahkan(self):
        # APPEND_SLASH Django tetap jalan: /api/m3/v1/docs -> /api/m3/v1/docs/
        res = self.client.get("/api/m3/v1/docs")
        self.assertEqual(res.status_code, 301)

    def test_halaman_non_api_tidak_diubah(self):
        res = self.client.get("/halaman-yang-tidak-ada/")
        self.assertEqual(res.status_code, 404)
        self.assertFalse(res["Content-Type"].startswith("application/json"))


class UnexpectedErrorTest(ErrorEnvelopeMixin, TestCase):
    def test_error_tak_terduga_500_json_tanpa_traceback(self):
        with mock.patch("partners.views.catalog_list", side_effect=RuntimeError("rahasia internal")), \
                self.assertLogs("partners.middleware", level="ERROR"):
            res = self.client.get(URL_PARTNERS)
        body = self.assertError(res, 500, "INTERNAL_ERROR")
        self.assertNotIn("rahasia internal", res.content.decode())
        self.assertNotIn("Traceback", res.content.decode())
        self.assertEqual(body["error"]["message"], "Terjadi kesalahan di server. Coba lagi beberapa saat.")


class NikDuplicateTest(ErrorEnvelopeMixin, TestCase):
    NIK = "3273010101010001"

    def test_nik_sudah_terdaftar_409(self):
        first = self.client.post(URL_PARTNERS, data=payload(nik=self.NIK), content_type="application/json")
        self.assertEqual(first.status_code, 201, first.content)
        res = self.client.post(
            URL_PARTNERS,
            data=payload(nik=self.NIK, email_usaha="lain@contoh.com"),
            content_type="application/json",
        )
        body = self.assertError(res, 409, "NIK_DUPLICATE")
        self.assertEqual(body["error"]["fields"]["nik"], "NIK sudah terdaftar.")
        self.assertEqual(Partner.objects.count(), 1)

    def test_email_duplikat_didahulukan(self):
        self.client.post(URL_PARTNERS, data=payload(nik=self.NIK), content_type="application/json")
        res = self.client.post(URL_PARTNERS, data=payload(nik=self.NIK), content_type="application/json")
        self.assertError(res, 409, "EMAIL_DUPLICATE")

    def test_nik_kosong_tidak_dicek_duplikat(self):
        self.client.post(URL_PARTNERS, data=payload(), content_type="application/json")
        res = self.client.post(URL_PARTNERS, data=payload(email_usaha="b@contoh.com"),
                               content_type="application/json")
        self.assertEqual(res.status_code, 201, res.content)


class AdminFrameworkErrorTest(ErrorEnvelopeMixin, TestCase):
    def setUp(self):
        cache.clear()
        patcher = mock.patch("partners.authentication.get_me", return_value=ME_ADMIN)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_admin_metode_salah_405_bahasa_indonesia(self):
        res = self.client.post(URL_ADMIN_LIST, HTTP_AUTHORIZATION="Bearer t")
        body = self.assertError(res, 405, "METHOD_NOT_ALLOWED")
        self.assertEqual(body["error"]["message"], "Metode tidak diizinkan untuk alamat ini.")

    def test_admin_json_rusak_400(self):
        p = Partner.objects.create(**payload(status="pending"))
        res = self.client.post(f"/api/m3/v1/admin/partners/{p.pk}/reject", data="{rusak",
                               content_type="application/json", HTTP_AUTHORIZATION="Bearer t")
        body = self.assertError(res, 400, "BAD_REQUEST")
        self.assertEqual(body["error"]["message"], "Format data yang dikirim tidak valid.")


@override_settings(DEBUG=True)
class DebugModeErrorTest(ErrorEnvelopeMixin, TestCase):
    """Produksi masih DEBUG=True: halaman debug Django tidak boleh muncul di /api/."""

    def test_404_debug_tetap_json(self):
        self.assertError(self.client.get("/api/m3/v1/tidak-ada"), 404, "NOT_FOUND")

    def test_500_debug_tetap_json_tanpa_traceback(self):
        with mock.patch("partners.views.catalog_list", side_effect=RuntimeError("rahasia internal")), \
                self.assertLogs("partners.middleware", level="ERROR"):
            res = self.client.get(URL_PARTNERS)
        self.assertError(res, 500, "INTERNAL_ERROR")
        self.assertNotIn("rahasia internal", res.content.decode())
