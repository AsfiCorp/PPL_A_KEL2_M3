"""Test T22: API verifikasi admin M3 (daftar, setujui, tolak). M1 selalu di-mock."""
from unittest import mock

from django.core.cache import cache
from django.test import TestCase, override_settings
from rest_framework.test import APIClient

from .admin_api import MSG_ALASAN_PENOLAKAN_WAJIB, MSG_INVALID_TRANSITION, MSG_NOT_FOUND
from .m1_client import M1RequestError, M1Unavailable
from .models import Partner, PartnerStatusLog
from .passwords import (
    MSG_PASSWORD_EMAIL, MSG_PASSWORD_PANJANG, MSG_PASSWORD_RULE,
    decrypt_password, encrypt_password, password_rule_error,
)

ALL_SLUGS = ["partner.vendor.view", "partner.vendor.approve", "partner.vendor.reject",
             "partner.vendor.suspend", "partner.vendor.activate", "partner.partnership.manage"]
ME_ADMIN = {"user_id": 7, "name": "Admin M3", "role": "admin_partner", "permissions": ALL_SLUGS, "division": None,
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
        password_encrypted=encrypt_password("Rahasia123"),
    )
    data.update(extra)
    return Partner.objects.create(**data)


class AdminApiTestBase(TestCase):
    def setUp(self):
        cache.clear()
        patcher = mock.patch("partners.authentication.get_me")
        self.get_me = patcher.start()
        self.addCleanup(patcher.stop)
        self.get_me.return_value = ME_ADMIN
        # M1 POST /users dan GET /users selalu di-mock; test tidak pernah memanggil M1 asli.
        p_create = mock.patch("partners.m1_client.create_user", return_value={"id": 501})
        p_find = mock.patch("partners.m1_client.find_user_by_partner", return_value=None)
        self.create_user = p_create.start()
        self.find_user = p_find.start()
        self.addCleanup(p_create.stop)
        self.addCleanup(p_find.stop)
        # Event ke M5 tidak pernah dikirim sungguhan di test.
        p_event = mock.patch("partners.events._post", return_value=None)
        self.event_post = p_event.start()
        self.addCleanup(p_event.stop)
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


class AdminSlugTest(AdminApiTestBase):
    """Setiap API admin hanya terbuka dengan slug miliknya."""

    ENDPOINTS = [
        ("get", "partners", "partner.vendor.view"),
        ("post", "partners/999/approve", "partner.vendor.approve"),
        ("post", "partners/999/m1-account", "partner.vendor.approve"),
        ("post", "partners/999/reject", "partner.vendor.reject"),
        ("post", "partners/999/suspend", "partner.vendor.suspend"),
        ("post", "partners/999/emails", "partner.vendor.suspend"),
        ("post", "partners/999/activate", "partner.vendor.activate"),
        ("post", "partners/999/reports/reject", "partner.partnership.manage"),
        ("get", "appeals", "partner.partnership.manage"),
        ("post", "appeals/999/reject", "partner.partnership.manage"),
        ("get", "reports", "partner.partnership.manage"),
    ]

    def _status(self, method, path, slugs):
        self.get_me.return_value = {**ME_ADMIN, "permissions": slugs}
        return getattr(self.client, method)(f"/api/m3/v1/admin/{path}").status_code

    def test_semua_rute_admin_tercakup(self):
        from .admin_urls import urlpatterns
        rute = {str(u.pattern).rstrip("/").replace("<int:pk>", "999") for u in urlpatterns}
        self.assertEqual(rute, {path for _, path, _ in self.ENDPOINTS})

    def test_slug_sendiri_diterima_slug_lain_ditolak(self):
        for method, path, slug in self.ENDPOINTS:
            with self.subTest(path=path):
                self.assertNotIn(self._status(method, path, [slug]), (401, 403))
                self.assertEqual(self._status(method, path, [s for s in ALL_SLUGS if s != slug]), 403)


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
        self.assertNotIn("password_encrypted", item)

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
        self.assertIsNone(p.password_encrypted)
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
                               {"alasan_penolakan": "Dokumen usaha tidak lengkap."}, format="json")
        self.assertEqual(res.status_code, 409)
        p.refresh_from_db()
        self.assertEqual(p.status, "terverifikasi")


class AdminApproveM1AccountTest(AdminApiTestBase):
    """Approve membuat akun login partner di M1 (POST /api/m1/v1/users)."""

    def approve(self, p):
        return self.client.post(f"{LIST_URL}/{p.id}/approve")

    def test_akun_m1_dibuat_dan_password_dihapus(self):
        p = make_partner("a", unit=3)
        body = self.approve(p).json()
        self.assertEqual(body["m1_account"], {"created": True,
                                              "message": "Akun login partner berhasil dibuat."})
        self.assertEqual(body["data"]["m1_user_id"], 501)
        token, payload = self.create_user.call_args.args
        self.assertEqual(token, "token-admin")  # token admin M3 diteruskan ke M1
        self.assertEqual(payload, {
            "partner_id": p.id, "name": "Pemilik a", "email": "a@contoh.com",
            "password": "Rahasia123", "role": "partner", "unit_usaha_id": 3,
        })
        p.refresh_from_db()
        self.assertEqual(p.m1_user_id, 501)
        self.assertIsNone(p.password_encrypted)

    def test_akun_m1_memakai_email_akun(self):
        p = make_partner("a", email_akun="pemilik@contoh.com")
        body = self.approve(p).json()
        self.assertEqual(self.create_user.call_args.args[1]["email"], "pemilik@contoh.com")
        self.assertEqual(body["data"]["email_akun"], "pemilik@contoh.com")
        self.assertEqual(body["data"]["email_usaha"], "a@contoh.com")

    @override_settings(M3_PARTNER_DIVISION="mitra", M3_PARTNER_ROLE="partner_admin")
    def test_role_dan_division_dari_env(self):
        self.approve(make_partner("a"))
        payload = self.create_user.call_args.args[1]
        self.assertEqual((payload["role"], payload["division"]), ("partner_admin", "mitra"))

    def test_m1_menolak_admin_tetap_terverifikasi(self):
        self.create_user.side_effect = M1RequestError(403, "FORBIDDEN")
        p = make_partner("a")
        res = self.approve(p)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["m1_account"], {
            "created": False, "message": "Akun login partner belum bisa dibuat karena akses ke sistem akun ditolak. Hubungi pengelola sistem."})
        p.refresh_from_db()
        self.assertEqual(p.status, "terverifikasi")
        self.assertIsNone(p.m1_user_id)
        self.assertEqual(decrypt_password(p.password_encrypted), "Rahasia123")  # untuk Coba Lagi

    def test_m1_mati_tetap_terverifikasi(self):
        self.create_user.side_effect = M1Unavailable()
        p = make_partner("a")
        body = self.approve(p).json()
        self.assertFalse(body["m1_account"]["created"])
        self.assertEqual(body["data"]["status"], "terverifikasi")
        self.assertIsNone(body["data"]["m1_user_id"])

    def test_m1_422_pesan_m1_diteruskan(self):
        self.create_user.side_effect = M1RequestError(422, "VALIDATION_ERROR", "Data yang dikirim tidak valid")
        body = self.approve(make_partner("a")).json()
        self.assertEqual(body["m1_account"]["message"],
                         "Data akun partner ditolak oleh sistem akun. Data yang dikirim tidak valid")

    def test_email_duplikat_ditautkan_lewat_partner_id(self):
        self.create_user.side_effect = M1RequestError(409, "EMAIL_DUPLICATE")
        self.find_user.return_value = {"id": 77}
        p = make_partner("a")
        body = self.approve(p).json()
        self.assertEqual(body["m1_account"]["message"],
                         "Akun login partner sudah ada dan berhasil ditautkan.")
        self.find_user.assert_called_once_with("token-admin", p.id)
        p.refresh_from_db()
        self.assertEqual(p.m1_user_id, 77)
        self.assertIsNone(p.password_encrypted)

    def test_email_duplikat_milik_akun_lain(self):
        self.create_user.side_effect = M1RequestError(409, "EMAIL_DUPLICATE")
        p = make_partner("a")
        body = self.approve(p).json()
        self.assertEqual(body["m1_account"], {
            "created": False, "message": "Email akun partner ini sudah terdaftar sebagai akun login, kemungkinan akunnya sudah dibuat sebelumnya. Minta pengelola sistem memeriksanya."})
        p.refresh_from_db()
        self.assertIsNone(p.m1_user_id)

    def test_tanpa_password_tidak_memanggil_m1(self):
        p = make_partner("a", password_encrypted=None)
        body = self.approve(p).json()
        self.assertFalse(body["m1_account"]["created"])
        self.create_user.assert_not_called()


class AdminM1AccountRetryTest(AdminApiTestBase):
    """Tombol Coba Lagi: POST /admin/partners/{id}/m1-account."""

    def retry(self, p_id):
        return self.client.post(f"{LIST_URL}/{p_id}/m1-account")

    def test_coba_lagi_berhasil(self):
        p = make_partner("a", "terverifikasi")
        res = self.retry(p.id)
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.json()["data"]["m1_user_id"], 501)

    def test_coba_lagi_gagal_502(self):
        self.create_user.side_effect = M1Unavailable()
        p = make_partner("a", "terverifikasi")
        res = self.retry(p.id)
        self.assertEqual(res.status_code, 502)
        self.assertEqual(res.json()["error"], {
            "code": "M1_ACCOUNT_FAILED",
            "message": "Sistem akun sedang tidak dapat dihubungi. Coba lagi beberapa saat."})

    def test_coba_lagi_status_atau_akun_tidak_sesuai_409(self):
        pending = make_partner("a", "pending")
        sudah_ada = make_partner("b", "terverifikasi", m1_user_id=9)
        for p in (pending, sudah_ada):
            self.assertEqual(self.retry(p.id).status_code, 409)
        self.create_user.assert_not_called()

    def test_coba_lagi_404_dan_hanya_admin(self):
        self.assertEqual(self.retry(9999).status_code, 404)
        self.get_me.return_value = ME_PARTNER
        p = make_partner("a", "terverifikasi")
        self.assertEqual(self.retry(p.id).status_code, 403)


@override_settings(SUPABASE_SERVICE_ROLE_KEY="kunci-uji")
class AdminSignedUrlTest(AdminApiTestBase):
    def test_berkas_memakai_signed_url(self):
        make_partner("a", foto_ktp="partner_documents/ktp/a.jpg")
        with mock.patch("partners.storage.SupabaseStorage.signed_url",
                        return_value="https://x.supabase.co/storage/v1/object/sign/a?token=t") as signer:
            item = self.client.get(LIST_URL).json()["data"][0]
        self.assertEqual(item["foto_ktp_url"], "https://x.supabase.co/storage/v1/object/sign/a?token=t")
        signer.assert_called_with("partner_documents/ktp/a.jpg")


class PasswordRuleTest(TestCase):
    """Aturan password M1 dan enkripsi password pendaftaran."""

    def test_aturan_password_m1(self):
        self.assertIsNone(password_rule_error("Rahasia123", emails=("a@contoh.com",)))
        for bad in ("Pendek1", "tanpaangka", "12345678"):
            self.assertEqual(password_rule_error(bad), MSG_PASSWORD_RULE, bad)
        self.assertEqual(password_rule_error("a1" * 37), MSG_PASSWORD_PANJANG)  # 74 byte
        self.assertEqual(password_rule_error("toko1@contoh.com", emails=("Toko1@contoh.com",)),
                         MSG_PASSWORD_EMAIL)

    def test_enkripsi_bolak_balik_dan_tidak_berupa_teks_asli(self):
        token = encrypt_password("Rahasia123")
        self.assertNotIn("Rahasia123", token)
        self.assertEqual(decrypt_password(token), "Rahasia123")


class T18DatabaseTest(TestCase):
    """T18: status baru, tabel banding dan outbox, fixtures."""

    def test_hanya_empat_status(self):
        self.assertEqual(sorted(Partner.StatusPendaftaran.values),
                         ["ditangguhkan", "ditolak", "pending", "terverifikasi"])

    def test_migrasi_menormalkan_status_lama(self):
        import importlib
        from django.apps import apps as django_apps
        mig = importlib.import_module("partners.migrations.0007_t18_status_appeals_outbox")
        p = make_partner("lama", "pending")
        Partner.objects.filter(pk=p.pk).update(status="active")
        PartnerStatusLog.objects.create(partner=p, status_sebelum="approve", status_sesudah="suspend", aksi="x")
        mig.normalkan_status(django_apps, None)
        p.refresh_from_db()
        self.assertEqual(p.status, "terverifikasi")
        log = PartnerStatusLog.objects.get(aksi="x")
        self.assertEqual((log.status_sebelum, log.status_sesudah), ("terverifikasi", "ditangguhkan"))

    def test_satu_banding_menunggu_per_partner(self):
        from django.db import IntegrityError, transaction
        from .models import PartnerAppeal
        p = make_partner("b", "ditangguhkan")
        PartnerAppeal.objects.create(partner=p, isi_banding="satu")
        with self.assertRaises(IntegrityError), transaction.atomic():
            PartnerAppeal.objects.create(partner=p, isi_banding="dua")
        PartnerAppeal.objects.create(partner=p, isi_banding="lama", status="ditolak")  # boleh

    def test_outbox_event_id_otomatis_unik(self):
        from .models import PartnerEventOutbox
        a = PartnerEventOutbox.objects.create(event_type="partner.approved", target="M5", payload={})
        b = PartnerEventOutbox.objects.create(event_type="partner.approved", target="M5", payload={})
        self.assertNotEqual(a.event_id, b.event_id)
        self.assertEqual((a.status, a.attempts), ("pending", 0))

    def test_fixtures_satu_partner_per_status(self):
        from django.core.management import call_command
        from .models import PartnerAppeal
        call_command("loaddata", "sprint2_partners", verbosity=0)
        statuses = sorted(Partner.objects.filter(pk__gte=9001).values_list("status", flat=True))
        self.assertEqual(statuses, ["ditangguhkan", "ditolak", "pending", "terverifikasi"])
        appeal = PartnerAppeal.objects.get(pk=9001)
        self.assertEqual((appeal.partner_id, appeal.status), (9004, "menunggu"))
        self.assertEqual(appeal.penangguhan_log.status_sesudah, "ditangguhkan")
