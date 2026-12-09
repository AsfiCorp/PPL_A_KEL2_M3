"""Test T22: API verifikasi admin M3 (daftar, setujui, tolak). M1 selalu di-mock."""
from unittest import mock

from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from .admin_api import MSG_ALASAN_PENOLAKAN_WAJIB, MSG_INVALID_TRANSITION, MSG_NOT_FOUND
from .m1_client import M1Unavailable
from .models import Partner, PartnerStatusLog

ADMIN_ROLE = "admin_m3"
ME_ADMIN = {"user_id": 7, "name": "Admin M3", "role": ADMIN_ROLE, "division": None,
            "partner_id": None, "unit_usaha_id": None, "is_super_admin": False}
ME_PARTNER = {"user_id": 41, "name": "Toko Roti", "role": "partner", "division": None,
              "partner_id": 1, "unit_usaha_id": 1, "is_super_admin": False}

LIST_URL = "/api/m3/v1/admin/partners"


def make_partner(n, status="pending", unit=1, **extra):
    data = dict(
        nama_usaha=f"Toko {n}", kategori_usaha="Produk", deskripsi_usaha="d",
        alamat_usaha="a", nomor_telepon_usaha="081234567890",
        email_usaha=f"{n}@contoh.com", status=status, unit_usaha_id=unit,
        penanggung_jawab_nama=f"Pemilik {n}", penanggung_jawab_nik="3273010101010001",
        password_hash="hash-lama",
    )
    data.update(extra)
    return Partner.objects.create(**data)


@override_settings(M3_ADMIN_ROLE=ADMIN_ROLE)
class AdminApiTestBase(TestCase):
    def setUp(self):
        cache.clear()
        patcher = mock.patch("partners.authentication.get_me")
        self.get_me = patcher.start()
        self.addCleanup(patcher.stop)
        self.get_me.return_value = ME_ADMIN
        self.client = APIClient()
        self.client.credentials(HTTP_AUTHORIZATION="Bearer token-admin")


class AdminAccessTest(AdminApiTestBase):
    def test_tanpa_token_401(self):
        self.client.credentials()
        res = self.client.get(LIST_URL)
        self.assertEqual(res.status_code, 401)
        self.assertEqual(res.json()["error"]["code"], "UNAUTHENTICATED")

    def test_token_partner_403(self):
        self.get_me.return_value = ME_PARTNER
        res = self.client.get(LIST_URL)
        self.assertEqual(res.status_code, 403)
        self.assertEqual(res.json()["error"]["code"], "FORBIDDEN")

    def test_m1_mati_503(self):
        self.get_me.side_effect = M1Unavailable()
        res = self.client.get(LIST_URL)
        self.assertEqual(res.status_code, 503)
        self.assertEqual(res.json()["error"]["code"], "M1_UNAVAILABLE")

    def test_aksi_juga_hanya_admin(self):
        p = make_partner("a")
        self.get_me.return_value = ME_PARTNER
        res = self.client.post(f"{LIST_URL}/{p.id}/approve")
        self.assertEqual(res.status_code, 403)
        p.refresh_from_db()
        self.assertEqual(p.status, "pending")


class AdminListTest(AdminApiTestBase):
    def setUp(self):
        super().setUp()
        self.pending = make_partner("baru", "pending", unit=1)
        self.verified_lama = make_partner("aktif", "active", unit=2)  # status lama Sprint 1
        self.ditolak = make_partner("tolak", "ditolak", unit=1, alasan_penolakan="KTP buram")

    def test_semua_status_tampil_dengan_meta(self):
        body = self.client.get(LIST_URL).json()
        self.assertTrue(body["success"])
        self.assertEqual(len(body["data"]), 3)
        self.assertEqual(body["meta"], {"page": 1, "per_page": 20, "total": 3, "total_pages": 1})

    def test_dengan_garis_miring_akhir(self):
        self.assertEqual(self.client.get(LIST_URL + "/").status_code, 200)

    def test_field_admin_dan_status_dinormalkan(self):
        body = self.client.get(LIST_URL, {"q": "aktif"}).json()
        item = body["data"][0]
        self.assertEqual(item["status"], "terverifikasi")
        for key in ("penanggung_jawab_nik", "foto_ktp_url", "foto_memegang_ktp_url",
                    "m1_user_id", "banding_menunggu", "alasan_penolakan"):
            self.assertIn(key, item)
        self.assertNotIn("password_hash", item)

    def test_filter_status_membaca_status_lama(self):
        body = self.client.get(LIST_URL, {"status": "terverifikasi"}).json()
        self.assertEqual([d["id"] for d in body["data"]], [self.verified_lama.id])

    def test_filter_status_salah_400(self):
        res = self.client.get(LIST_URL, {"status": "approve"})
        self.assertEqual(res.status_code, 400)
        self.assertEqual(res.json()["error"]["code"], "BAD_REQUEST")

    def test_filter_unit_usaha_dan_q(self):
        body = self.client.get(LIST_URL, {"unit_usaha_id": 1, "q": "tolak"}).json()
        self.assertEqual([d["id"] for d in body["data"]], [self.ditolak.id])
        res = self.client.get(LIST_URL, {"unit_usaha_id": "abc"})
        self.assertEqual(res.status_code, 400)

    def test_cari_nama_penanggung_jawab(self):
        body = self.client.get(LIST_URL, {"q": "Pemilik baru"}).json()
        self.assertEqual([d["id"] for d in body["data"]], [self.pending.id])

    def test_paginasi(self):
        body = self.client.get(LIST_URL, {"per_page": 2, "page": 2}).json()
        self.assertEqual(len(body["data"]), 1)
        self.assertEqual(body["meta"], {"page": 2, "per_page": 2, "total": 3, "total_pages": 2})
        body = self.client.get(LIST_URL, {"per_page": 500}).json()
        self.assertEqual(body["meta"]["per_page"], 100)


class AdminApproveTest(AdminApiTestBase):
    def test_approve_pending(self):
        p = make_partner("a")
        res = self.client.post(f"{LIST_URL}/{p.id}/approve")
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["message"], "Pendaftaran partner disetujui.")
        self.assertEqual(body["data"]["status"], "terverifikasi")
        self.assertIsNone(body["data"]["m1_user_id"])  # menunggu akun M1
        p.refresh_from_db()
        self.assertEqual(p.status, "terverifikasi")

    def test_log_berisi_admin_id(self):
        p = make_partner("a")
        self.client.post(f"{LIST_URL}/{p.id}/approve/")
        log = PartnerStatusLog.objects.filter(partner=p).order_by("-id").first()
        self.assertEqual((log.status_sebelum, log.status_sesudah), ("pending", "terverifikasi"))
        self.assertEqual(log.admin_id, ME_ADMIN["user_id"])
        registrasi = PartnerStatusLog.objects.filter(partner=p, aksi="REGISTRASI_BARU").first()
        self.assertIsNone(registrasi.admin_id)

    def test_approve_bukan_pending_409(self):
        for status in ("terverifikasi", "active", "ditolak", "ditangguhkan"):
            p = make_partner(status, status)
            res = self.client.post(f"{LIST_URL}/{p.id}/approve")
            self.assertEqual(res.status_code, 409, status)
            self.assertEqual(res.json()["error"], {
                "code": "INVALID_STATUS_TRANSITION", "message": MSG_INVALID_TRANSITION})

    def test_partner_tidak_ada_404(self):
        res = self.client.post(f"{LIST_URL}/9999/approve")
        self.assertEqual(res.status_code, 404)
        self.assertEqual(res.json()["error"]["message"], MSG_NOT_FOUND)

    def test_get_tidak_diizinkan(self):
        p = make_partner("a")
        self.assertEqual(self.client.get(f"{LIST_URL}/{p.id}/approve").status_code, 405)


class AdminRejectTest(AdminApiTestBase):
    def test_reject_dengan_alasan(self):
        p = make_partner("a")
        res = self.client.post(f"{LIST_URL}/{p.id}/reject",
                               {"alasan_penolakan": "  Foto KTP buram.  "}, format="json")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["message"], "Pendaftaran partner ditolak.")
        p.refresh_from_db()
        self.assertEqual(p.status, "ditolak")
        self.assertEqual(p.alasan_penolakan, "Foto KTP buram.")
        self.assertIsNone(p.password_hash)
        log = PartnerStatusLog.objects.filter(partner=p).order_by("-id").first()
        self.assertEqual(log.alasan, "Foto KTP buram.")
        self.assertEqual(log.admin_id, ME_ADMIN["user_id"])

    def test_reject_tanpa_alasan_422(self):
        p = make_partner("a")
        for body in ({}, {"alasan_penolakan": "   "}, {"alasan_penolakan": None}):
            res = self.client.post(f"{LIST_URL}/{p.id}/reject", body, format="json")
            self.assertEqual(res.status_code, 422, body)
            self.assertEqual(res.json()["error"], {
                "code": "VALIDATION_ERROR",
                "message": MSG_ALASAN_PENOLAKAN_WAJIB,
                "fields": {"alasan_penolakan": MSG_ALASAN_PENOLAKAN_WAJIB},
            })
        p.refresh_from_db()
        self.assertEqual(p.status, "pending")

    def test_reject_bukan_pending_409(self):
        p = make_partner("a", "terverifikasi")
        res = self.client.post(f"{LIST_URL}/{p.id}/reject",
                               {"alasan_penolakan": "x"}, format="json")
        self.assertEqual(res.status_code, 409)
        p.refresh_from_db()
        self.assertEqual(p.status, "terverifikasi")
