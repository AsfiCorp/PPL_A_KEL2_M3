"""CORS untuk API M3 yang dipanggil dari browser M4 (/partners/me/status)."""
from django.test import SimpleTestCase, override_settings

M4 = "https://araya-business-hub-m4.vercel.app"
STATUS_URL = "/api/m3/v1/partners/me/status"


@override_settings(CORS_ALLOWED_ORIGINS=[M4])
class CorsM4Test(SimpleTestCase):
    def preflight(self, origin, path=STATUS_URL):
        return self.client.options(
            path,
            HTTP_ORIGIN=origin,
            HTTP_ACCESS_CONTROL_REQUEST_METHOD="GET",
            HTTP_ACCESS_CONTROL_REQUEST_HEADERS="authorization",
        )

    def test_preflight_dari_m4_dijawab_tanpa_token(self):
        res = self.preflight(M4)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res["Access-Control-Allow-Origin"], M4)
        self.assertIn("GET", res["Access-Control-Allow-Methods"])
        self.assertIn("Authorization", res["Access-Control-Allow-Headers"])
        self.assertIn("Origin", res["Vary"])

    def test_respons_api_dari_m4_membawa_header_cors(self):
        res = self.client.get(STATUS_URL, HTTP_ORIGIN=M4)
        self.assertEqual(res.status_code, 401)  # tanpa token, tapi browser M4 tetap bisa membaca errornya
        self.assertEqual(res["Access-Control-Allow-Origin"], M4)

    def test_origin_lain_tidak_diizinkan(self):
        for res in (self.preflight("https://situs-lain.example"),
                    self.client.get(STATUS_URL, HTTP_ORIGIN="https://situs-lain.example")):
            self.assertNotIn("Access-Control-Allow-Origin", res)

    def test_hanya_untuk_api_m3(self):
        res = self.client.get("/admin-login/", HTTP_ORIGIN=M4)
        self.assertNotIn("Access-Control-Allow-Origin", res)
        self.assertNotIn("Access-Control-Allow-Origin", self.preflight(M4, "/admin-login/"))
