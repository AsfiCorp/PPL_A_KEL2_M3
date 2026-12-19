"""Test T21: login M1 di backend dan hak akses admin M3. M1 selalu di-mock."""
import io
import json
import urllib.error
from unittest import mock

from django.core.cache import cache
from django.test import SimpleTestCase, override_settings
from rest_framework import permissions
from rest_framework.test import APIRequestFactory

from . import m1_client
from .authentication import (
    MSG_FORBIDDEN,
    MSG_M1_UNAVAILABLE,
    MSG_UNAUTHENTICATED,
    M1AuthAPIView,
    M3AdminAPIView,
    success,
)

ALL_SLUGS = ["partner.vendor.view", "partner.vendor.approve", "partner.vendor.reject",
             "partner.vendor.suspend", "partner.vendor.activate", "partner.partnership.manage"]
ME_ADMIN = {"user_id": 7, "name": "Admin M3", "role": "admin_partner", "permissions": ALL_SLUGS, "division": None,
            "partner_id": None, "unit_usaha_id": None, "is_super_admin": False}
ME_PARTNER = {"user_id": 41, "name": "Toko Roti", "role": "partner", "division": None,
              "partner_id": 1, "unit_usaha_id": 1, "is_super_admin": False}
ME_SUPER = {**ME_ADMIN, "user_id": 1, "role": "administrator", "is_super_admin": True,
            "permissions": ["iam.permission.manage", "iam.permission.submit"]}


class _AdminView(M3AdminAPIView):
    required_permission = "partner.vendor.view"

    def get(self, request):
        return success({"user_id": request.user.user_id})


class _OptionalLoginView(M1AuthAPIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        return success({"partner_id": getattr(request.user, "partner_id", None)})


def _call(view, token=None, header=None):
    factory = APIRequestFactory()
    kwargs = {}
    if header is not None:
        kwargs["HTTP_AUTHORIZATION"] = header
    elif token:
        kwargs["HTTP_AUTHORIZATION"] = f"Bearer {token}"
    response = view.as_view()(factory.get("/x", **kwargs))
    response.render()
    return response, json.loads(response.content)


class M3AdminPermissionTest(SimpleTestCase):
    def setUp(self):
        patcher = mock.patch("partners.authentication.get_me")
        self.get_me = patcher.start()
        self.addCleanup(patcher.stop)

    def test_tanpa_token_401(self):
        res, body = _call(_AdminView)
        self.assertEqual(res.status_code, 401)
        self.assertEqual(body, {"success": False, "error": {"code": "UNAUTHENTICATED", "message": MSG_UNAUTHENTICATED}})
        self.assertEqual(res["WWW-Authenticate"], "Bearer")
        self.get_me.assert_not_called()

    def test_header_bukan_bearer_401(self):
        res, body = _call(_AdminView, header="Token abc")
        self.assertEqual(res.status_code, 401)
        self.assertEqual(body["error"]["code"], "UNAUTHENTICATED")

    def test_token_ditolak_m1_401(self):
        self.get_me.return_value = None
        res, body = _call(_AdminView, token="kedaluwarsa")
        self.assertEqual(res.status_code, 401)
        self.assertEqual(body["error"]["message"], MSG_UNAUTHENTICATED)

    def test_partner_bukan_admin_403(self):
        self.get_me.return_value = ME_PARTNER
        res, body = _call(_AdminView, token="t")
        self.assertEqual(res.status_code, 403)
        self.assertEqual(body, {"success": False, "error": {"code": "FORBIDDEN", "message": MSG_FORBIDDEN}})

    def test_super_admin_tanpa_slug_partner_403(self):
        self.get_me.return_value = ME_SUPER
        res, _ = _call(_AdminView, token="t")
        self.assertEqual(res.status_code, 403)

    def test_admin_m3_200(self):
        self.get_me.return_value = ME_ADMIN
        res, body = _call(_AdminView, token="t")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(body, {"success": True, "data": {"user_id": 7}})
        self.get_me.assert_called_once_with("t")

    def test_m1_mati_503(self):
        self.get_me.side_effect = m1_client.M1Unavailable()
        res, body = _call(_AdminView, token="t")
        self.assertEqual(res.status_code, 503)
        self.assertEqual(body, {"success": False, "error": {"code": "M1_UNAVAILABLE", "message": MSG_M1_UNAVAILABLE}})

    def test_permissions_kosong_hilang_atau_rusak_403(self):
        tanpa = {k: v for k, v in ME_ADMIN.items() if k != "permissions"}
        for me in (tanpa, *({**ME_ADMIN, "permissions": p}
                            for p in ([], None, "partner.vendor.view", ["partner.vendor.approve"], [None, {}]))):
            with self.subTest(permissions=me.get("permissions", "tidak ada")):
                self.get_me.return_value = me
                res, _ = _call(_AdminView, token="t")
                self.assertEqual(res.status_code, 403)

    def test_view_tanpa_required_permission_403(self):
        class LupaDiisi(M3AdminAPIView):
            def get(self, request):
                return success({})

        self.get_me.return_value = ME_ADMIN
        res, _ = _call(LupaDiisi, token="t")
        self.assertEqual(res.status_code, 403)

    def test_login_opsional_tanpa_token_200(self):
        res, body = _call(_OptionalLoginView)
        self.assertEqual(res.status_code, 200)
        self.assertIsNone(body["data"]["partner_id"])

    def test_login_opsional_partner_dikenali(self):
        self.get_me.return_value = ME_PARTNER
        res, body = _call(_OptionalLoginView, token="t")
        self.assertEqual(body["data"]["partner_id"], 1)


def _fake_response(payload):
    res = mock.MagicMock()
    res.read.return_value = json.dumps(payload).encode()
    res.__enter__.return_value = res
    return res


def _http_error(code):
    return urllib.error.HTTPError("https://m1/api/m1/v1/me", code, "err", {}, io.BytesIO(b"{}"))


@override_settings(M1_BASE_URL="https://m1.test/")
class GetMeTest(SimpleTestCase):
    def setUp(self):
        cache.clear()
        patcher = mock.patch("partners.m1_client.urllib.request.urlopen")
        self.urlopen = patcher.start()
        self.addCleanup(patcher.stop)

    def test_token_sah_dan_di_cache(self):
        self.urlopen.return_value = _fake_response({"success": True, "data": ME_ADMIN})
        self.assertEqual(m1_client.get_me("abc"), ME_ADMIN)
        self.assertEqual(m1_client.get_me("abc"), ME_ADMIN)
        self.assertEqual(self.urlopen.call_count, 1)
        req = self.urlopen.call_args.args[0]
        self.assertEqual(req.full_url, "https://m1.test/api/m1/v1/me")
        self.assertEqual(req.get_header("Authorization"), "Bearer abc")
        self.assertEqual(self.urlopen.call_args.kwargs["timeout"], 5)

    def test_401_jadi_none_dan_di_cache(self):
        self.urlopen.side_effect = _http_error(401)
        self.assertIsNone(m1_client.get_me("palsu"))
        self.assertIsNone(m1_client.get_me("palsu"))
        self.assertEqual(self.urlopen.call_count, 1)

    def test_token_berbeda_tidak_berbagi_cache(self):
        self.urlopen.return_value = _fake_response({"success": True, "data": ME_ADMIN})
        m1_client.get_me("a")
        m1_client.get_me("b")
        self.assertEqual(self.urlopen.call_count, 2)

    def test_token_kosong_none_tanpa_memanggil_m1(self):
        self.assertIsNone(m1_client.get_me(""))
        self.urlopen.assert_not_called()

    def test_m1_error_500(self):
        self.urlopen.side_effect = _http_error(500)
        with self.assertRaises(m1_client.M1Unavailable):
            m1_client.get_me("abc")

    def test_m1_tidak_bisa_dihubungi(self):
        self.urlopen.side_effect = urllib.error.URLError("timeout")
        with self.assertRaises(m1_client.M1Unavailable):
            m1_client.get_me("abc")

    def test_respons_tanpa_data_pengguna(self):
        self.urlopen.return_value = _fake_response({"success": True, "data": None})
        with self.assertRaises(m1_client.M1Unavailable):
            m1_client.get_me("abc")

    def test_error_tidak_di_cache(self):
        self.urlopen.side_effect = [_http_error(503), _fake_response({"success": True, "data": ME_PARTNER})]
        with self.assertRaises(m1_client.M1Unavailable):
            m1_client.get_me("abc")
        self.assertEqual(m1_client.get_me("abc"), ME_PARTNER)


@override_settings(M1_BASE_URL="https://m1.test/")
class CreateUserServiceKeyTest(SimpleTestCase):
    """T22: akun partner dibuat di M1 dengan X-Service-Key milik M3."""

    PAYLOAD = {"name": "Budi", "email": "budi@contoh.id", "password": "Rahasia123",
               "role": "partner", "partner_id": 15, "unit_usaha_id": 10}

    def setUp(self):
        patcher = mock.patch("partners.m1_client.urllib.request.urlopen")
        self.urlopen = patcher.start()
        self.addCleanup(patcher.stop)
        self.urlopen.return_value = _fake_response({"success": True, "data": {"id": 501}})

    def _request(self):
        req = self.urlopen.call_args.args[0]
        return req, {k.lower(): v for k, v in req.header_items()}

    @override_settings(M3_SERVICE_KEY="kunci-m3-untuk-test-minimal-32-byte")
    def test_memakai_service_key_tanpa_token_admin(self):
        user = m1_client.create_user("token-admin", self.PAYLOAD)
        self.assertEqual(user["id"], 501)
        req, headers = self._request()
        self.assertEqual(req.full_url, "https://m1.test/api/m1/v1/users")
        self.assertEqual(req.get_method(), "POST")
        self.assertEqual(headers["x-service-key"], "kunci-m3-untuk-test-minimal-32-byte")
        self.assertNotIn("authorization", headers)
        self.assertEqual(json.loads(req.data), self.PAYLOAD)

    @override_settings(M3_SERVICE_KEY="")
    def test_tanpa_service_key_memakai_token_admin(self):
        m1_client.create_user("token-admin", self.PAYLOAD)
        _, headers = self._request()
        self.assertEqual(headers["authorization"], "Bearer token-admin")
        self.assertNotIn("x-service-key", headers)

    @override_settings(M3_SERVICE_KEY="kunci-salah")
    def test_kunci_salah_401_diteruskan(self):
        self.urlopen.side_effect = _http_error(401)
        with self.assertRaises(m1_client.M1RequestError) as ctx:
            m1_client.create_user("token-admin", self.PAYLOAD)
        self.assertEqual(ctx.exception.status, 401)

    @override_settings(M3_SERVICE_KEY="kunci-m3-untuk-test-minimal-32-byte")
    def test_cari_akun_tetap_memakai_token_admin(self):
        # Kunci M3 hanya berlaku untuk POST /users, jadi GET /users tetap pakai token.
        self.urlopen.return_value = _fake_response({"success": True, "data": [{"id": 501}]})
        self.assertEqual(m1_client.find_user_by_partner("token-admin", 15)["id"], 501)
        _, headers = self._request()
        self.assertEqual(headers["authorization"], "Bearer token-admin")
        self.assertNotIn("x-service-key", headers)
