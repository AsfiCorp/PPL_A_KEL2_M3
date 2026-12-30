"""Test perbaikan temuan QA Sprint 2 (Athailah).

BUG-006: alasan penolakan, penangguhan, dan penolakan banding harus berupa keterangan
         yang jelas (minimal 10 karakter, ada huruf/angka, maksimal 500 karakter).
BUG-003: pendaftar minimal berusia 17 tahun dan tanggal lahir tidak boleh di masa depan.
DEF-001: email akun yang sudah dipakai dijawab sama seperti email usaha dobel (409).
"""
from datetime import date

from django.core import mail
from django.urls import reverse
from rest_framework.test import APITestCase
from rest_framework import serializers

from .admin_api import MSG_ALASAN_PENANGGUHAN_WAJIB, MSG_ALASAN_PENOLAKAN_WAJIB
from .models import Partner, PartnerAppeal, PartnerStatusLog
from .tests_admin import make_partner
from .tests_suspension import ADMIN, SuspensionTestBase
from .validators import (
    MSG_ALASAN_TIDAK_VALID,
    MSG_TANGGAL_LAHIR_MASA_DEPAN,
    MSG_USIA_MINIMAL,
    alasan_error,
    validate_usia_minimal,
)

ALASAN_TIDAK_JELAS = ["@#", "!!!!!", "-----", "!@#$%^&*()_+", "a", "x" * 600]
ALASAN_VALID = "  Pesanan pembeli tidak dikirim berulang kali.  "


class AlasanHelperTest(APITestCase):
    def test_alasan_tidak_jelas_ditolak(self):
        for value in ALASAN_TIDAK_JELAS + [None, 123]:
            with self.subTest(value=value):
                self.assertEqual(alasan_error(value), MSG_ALASAN_TIDAK_VALID)

    def test_batas_panjang(self):
        self.assertEqual(alasan_error("a" * 9), MSG_ALASAN_TIDAK_VALID)
        self.assertIsNone(alasan_error("a" * 10))
        self.assertIsNone(alasan_error("a" * 500))
        self.assertEqual(alasan_error("a" * 501), MSG_ALASAN_TIDAK_VALID)
        # Panjang dihitung setelah spasi di awal dan akhir dibuang.
        self.assertEqual(alasan_error("   Penipuan   "), MSG_ALASAN_TIDAK_VALID)  # 8 karakter
        self.assertIsNone(alasan_error("   Toko palsu   "))  # 10 karakter


class SuspendAlasanTest(SuspensionTestBase):
    def test_alasan_tidak_jelas_422_status_tetap(self):
        partner = make_partner("a", status="terverifikasi")
        for alasan in ALASAN_TIDAK_JELAS:
            with self.subTest(alasan=alasan[:10]):
                res = self.suspend(partner, alasan)
                self.assertEqual(res.status_code, 422)
                body = res.json()["error"]
                self.assertEqual(body["code"], "VALIDATION_ERROR")
                self.assertEqual(body["message"], MSG_ALASAN_TIDAK_VALID)
                self.assertEqual(body["fields"], {"alasan_penangguhan": MSG_ALASAN_TIDAK_VALID})
        partner.refresh_from_db()
        self.assertEqual(partner.status, "terverifikasi")
        self.assertIsNone(partner.alasan_penangguhan)
        self.assertEqual(len(mail.outbox), 0)

    def test_spasi_saja_tetap_pesan_ac(self):
        partner = make_partner("a", status="terverifikasi")
        res = self.suspend(partner, "   ")
        self.assertEqual(res.status_code, 422)
        self.assertEqual(res.json()["error"]["message"], MSG_ALASAN_PENANGGUHAN_WAJIB)

    def test_alasan_valid_tersimpan_di_log_dan_email(self):
        partner = make_partner("a", status="terverifikasi")
        res = self.suspend(partner, ALASAN_VALID)
        self.assertEqual(res.status_code, 200)
        partner.refresh_from_db()
        self.assertEqual(partner.alasan_penangguhan, ALASAN_VALID.strip())
        log = PartnerStatusLog.objects.filter(partner=partner, status_sesudah="ditangguhkan").latest("id")
        self.assertEqual(log.alasan, ALASAN_VALID.strip())
        self.assertIn(ALASAN_VALID.strip(), mail.outbox[0].body)


class RejectAlasanTest(SuspensionTestBase):
    def test_reject_simbol_saja_422_alasan_tidak_tersimpan(self):
        partner = make_partner("a")
        res = self.client.post(f"{ADMIN}/partners/{partner.pk}/reject",
                               {"alasan_penolakan": "@#"}, format="json")
        self.assertEqual(res.status_code, 422)
        self.assertEqual(res.json()["error"]["message"], MSG_ALASAN_TIDAK_VALID)
        partner.refresh_from_db()
        self.assertEqual((partner.status, partner.alasan_penolakan), ("pending", None))

    def test_reject_kosong_tetap_pesan_ac(self):
        partner = make_partner("a")
        res = self.client.post(f"{ADMIN}/partners/{partner.pk}/reject",
                               {"alasan_penolakan": ""}, format="json")
        self.assertEqual(res.json()["error"]["message"], MSG_ALASAN_PENOLAKAN_WAJIB)

    def test_reject_alasan_valid(self):
        partner = make_partner("a")
        res = self.client.post(f"{ADMIN}/partners/{partner.pk}/reject",
                               {"alasan_penolakan": "Foto KTP buram, mohon unggah ulang."}, format="json")
        self.assertEqual(res.status_code, 200)
        partner.refresh_from_db()
        self.assertEqual(partner.status, "ditolak")


class AppealRejectAlasanTest(SuspensionTestBase):
    def test_tolak_banding_simbol_saja_422(self):
        partner = make_partner("a", status="ditangguhkan")
        banding = PartnerAppeal.objects.create(partner=partner, isi_banding="Sudah diperbaiki.")
        res = self.client.post(f"{ADMIN}/appeals/{banding.pk}/reject", {"alasan": "-----"}, format="json")
        self.assertEqual(res.status_code, 422)
        self.assertEqual(res.json()["error"]["fields"], {"alasan": MSG_ALASAN_TIDAK_VALID})
        banding.refresh_from_db()
        self.assertEqual(banding.status, "menunggu")


class UsiaMinimalHelperTest(APITestCase):
    HARI_INI = date(2026, 12, 14)

    def test_tepat_17_tahun_lolos(self):
        self.assertEqual(validate_usia_minimal(date(2009, 12, 14), self.HARI_INI), date(2009, 12, 14))

    def test_kurang_sehari_dari_17_tahun_ditolak(self):
        with self.assertRaisesMessage(serializers.ValidationError, MSG_USIA_MINIMAL):
            validate_usia_minimal(date(2009, 12, 15), self.HARI_INI)

    def test_lahir_29_februari(self):
        # Lahir 29 Feb 2008: genap 17 tahun pada 1 Mar 2025.
        self.assertEqual(validate_usia_minimal(date(2008, 2, 29), date(2025, 3, 1)), date(2008, 2, 29))
        with self.assertRaises(serializers.ValidationError):
            validate_usia_minimal(date(2008, 2, 29), date(2025, 2, 28))

    def test_masa_depan_ditolak(self):
        with self.assertRaisesMessage(serializers.ValidationError, MSG_TANGGAL_LAHIR_MASA_DEPAN):
            validate_usia_minimal(date(2026, 12, 15), self.HARI_INI)

    def test_kosong_dibiarkan(self):
        self.assertIsNone(validate_usia_minimal(None, self.HARI_INI))


class RegistrasiUsiaTest(APITestCase):
    def setUp(self):
        self.url = reverse('partners:partner-register')
        self.payload = {
            "nama_usaha": "Kopi Senja QA", "kategori_usaha": "Produk",
            "deskripsi_usaha": "Kedai kopi", "alamat_usaha": "Jl. Cihampelas No. 12, Bandung",
            "nomor_telepon_usaha": "081234567890", "email_usaha": "kopisenja@qa.test",
        }

    def _fields(self, res):
        return res.data.get("errors") or res.data.get("error", {}).get("fields", {})

    def test_di_bawah_17_tahun_ditolak(self):
        res = self.client.post(self.url, {**self.payload, "tanggal_lahir": "2015-01-01"}, format="json")
        self.assertIn(res.status_code, (400, 422))
        self.assertIn(MSG_USIA_MINIMAL, str(self._fields(res).get("tanggal_lahir")))
        self.assertFalse(Partner.objects.filter(email_usaha="kopisenja@qa.test").exists())

    def test_masa_depan_ditolak(self):
        res = self.client.post(self.url, {**self.payload, "tanggal_lahir": "2999-01-01"}, format="json")
        self.assertIn(MSG_TANGGAL_LAHIR_MASA_DEPAN, str(self._fields(res).get("tanggal_lahir")))

    def test_dewasa_lolos(self):
        res = self.client.post(self.url, {**self.payload, "tanggal_lahir": "1995-04-12"}, format="json")
        self.assertEqual(res.status_code, 201)


class EmailAkunDobelTest(APITestCase):
    """DEF-001: email akun dobel -> 409 EMAIL_DUPLICATE 'Email sudah terdaftar.'"""

    def setUp(self):
        self.url = "/api/m3/v1/partners"
        self.payload = {
            "nama_usaha": "Kopi A", "kategori_usaha": "Produk", "deskripsi_usaha": "Kedai kopi",
            "alamat_usaha": "Jl. A No. 1, Bandung", "nomor_telepon_usaha": "081234567890",
            "email_usaha": "dobel@qa.test",
        }
        self.assertEqual(self.client.post(self.url, self.payload, format="json").status_code, 201)

    def test_email_akun_dobel_409(self):
        res = self.client.post(self.url, {
            **self.payload, "nama_usaha": "Kopi C", "email_usaha": "lain@qa.test",
            "account_email": "DOBEL@qa.test",
        }, format="json")
        self.assertEqual(res.status_code, 409)
        self.assertEqual(res.data["error"]["code"], "EMAIL_DUPLICATE")
        self.assertEqual(res.data["message"], "Email sudah terdaftar.")
        self.assertEqual(res.data["error"]["fields"]["account_email"], "Email sudah terdaftar.")

    def test_email_akun_disimpan_dan_tidak_bisa_dipakai_pendaftar_lain(self):
        res = self.client.post(self.url, {
            **self.payload, "email_usaha": "sama@qa.test", "account_email": "Sama@qa.test",
        }, format="json")
        self.assertEqual(res.status_code, 201)  # boleh sama dengan email usahanya sendiri
        self.client.post(self.url, {
            **self.payload, "email_usaha": "toko@qa.test", "account_email": "Pemilik@qa.test",
        }, format="json")
        partner = Partner.objects.get(email_usaha="toko@qa.test")
        self.assertEqual(partner.email_akun, "pemilik@qa.test")
        self.assertEqual(partner.email_login, "pemilik@qa.test")
        for extra, field in (
            ({"email_usaha": "lain@qa.test", "account_email": "PEMILIK@qa.test"}, "account_email"),
            ({"email_usaha": "PEMILIK@qa.test"}, "email_usaha"),
        ):
            res = self.client.post(self.url, {**self.payload, **extra}, format="json")
            self.assertEqual(res.status_code, 409)
            self.assertEqual(res.data["error"]["fields"][field], "Email sudah terdaftar.")

    def test_tanpa_email_akun_login_memakai_email_usaha(self):
        partner = Partner.objects.get(email_usaha="dobel@qa.test")
        self.assertIsNone(partner.email_akun)
        self.assertEqual(partner.email_login, "dobel@qa.test")

    def test_email_usaha_dobel_tetap_409(self):
        res = self.client.post(self.url, {**self.payload, "nama_usaha": "Kopi B"}, format="json")
        self.assertEqual(res.status_code, 409)
        self.assertEqual(res.data["error"]["code"], "EMAIL_DUPLICATE")
