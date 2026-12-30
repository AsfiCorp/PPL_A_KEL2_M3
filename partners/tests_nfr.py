"""
Pengujian Non-Functional Requirement (NFR) Modul 3 - Sprint 1
+ pengamanan K-06 (T37/T42 Sprint 2).

NFR-01 Keamanan  : Data pendaftar hanya boleh dibaca pemiliknya.
                   Sesuai K-06: API publik hanya menampilkan partner terverifikasi
                   dan tanpa data pribadi (NIK, tanggal lahir, berkas).
NFR-02 Kinerja   : Halaman status pendaftaran tampil maksimal 3 detik.
NFR-03 Tampilan  : Label status mengikuti Panduan UI Bersama
                   (Menunggu Persetujuan, Ditolak, Terverifikasi).

Jalankan:  ./venv/bin/python manage.py test partners.tests_nfr -v 2
"""
import time

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework import status
from rest_framework.test import APIClient

from .models import Partner

User = get_user_model()

FIELD_PRIVAT = (
    "nik", "penanggung_jawab_nik", "tanggal_lahir", "tempat_lahir",
    "foto_ktp", "foto_memegang_ktp", "ktp", "foto_pemegang_ktp",
    "alasan_penolakan", "alasan_penangguhan", "password_encrypted",
)


FIELD_PRIVAT_IDENTITAS = FIELD_PRIVAT[:8]  # tanpa alasan penolakan/penangguhan


def buat_partner(nama, email, telp, status_pendaftaran=None, **extra):
    return Partner.objects.create(
        nama_usaha=nama,
        kategori_usaha="Produk",
        deskripsi_usaha="Deskripsi usaha.",
        alamat_usaha="Jl. Uji No. 1",
        nomor_telepon_usaha=telp,
        email_usaha=email,
        status=status_pendaftaran or Partner.StatusPendaftaran.PENDING,
        **extra,
    )


class NFR01KeamananKepemilikanDataTest(TestCase):
    """NFR-01 + K-06 (T37/T42): data pendaftar tidak boleh dibaca pihak lain."""

    def setUp(self):
        self.client_api = APIClient()
        self.belum_terverifikasi = buat_partner(
            "Toko Masih Pending", "pending@example.com", "081200000002",
            nik="3201010101010002",
        )
        self.sudah_terverifikasi = buat_partner(
            "Toko Sudah Verifikasi", "verifikasi@example.com", "081200000003",
            status_pendaftaran="terverifikasi",
            nik="3201010101010003",
        )

    def _detail(self, pk):
        return self.client_api.get(reverse("partners_api:partner-detail", kwargs={"pk": pk}))

    def test_nfr01_pendaftar_lain_tidak_muncul_di_detail_publik(self):
        """GET partner yang belum terverifikasi harus 404, sama seperti partner tidak ada."""
        res = self._detail(self.belum_terverifikasi.pk)
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)

    def test_nfr01_pendaftar_lain_tidak_muncul_di_daftar_publik(self):
        """Daftar publik (K-06) hanya memuat partner terverifikasi."""
        res = self.client_api.get(reverse("partners_api:partner-list-create"))
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        isi = str(res.data)
        self.assertNotIn("Toko Masih Pending", isi, msg="Pendaftar pending muncul di daftar publik.")
        self.assertNotIn("pending@example.com", isi, msg="Email pendaftar pending bocor.")

    def test_nfr01_partner_terverifikasi_tanpa_data_pribadi(self):
        """Partner terverifikasi boleh publik, tetapi tanpa NIK, lahir, berkas, alasan."""
        res = self._detail(self.sudah_terverifikasi.pk)
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        data = res.data["data"]
        for field in FIELD_PRIVAT:
            with self.subTest(field=field):
                self.assertNotIn(field, data, msg=f"Field privat '{field}' bocor di API publik.")
        self.assertNotIn("3201010101010003", str(data), msg="NIK bocor di API publik.")

    def test_nfr01_partner_login_bukan_pemilik_tidak_bisa_lihat_pendaftar_lain(self):
        """Partner yang login tetap tidak bisa membaca pendaftar lain lewat API publik."""
        user_a = User.objects.create_user(username="partner_a", password="Rahasia123")
        self.sudah_terverifikasi.user = user_a
        self.sudah_terverifikasi.save(update_fields=["user"])

        self.client_api.force_authenticate(user=user_a)
        self.assertEqual(
            self._detail(self.belum_terverifikasi.pk).status_code,
            status.HTTP_404_NOT_FOUND,
            msg="Partner A dapat membaca pendaftar lain.",
        )
        self.assertEqual(self._detail(self.sudah_terverifikasi.pk).status_code, status.HTTP_200_OK)


class NFR02KinerjaHalamanStatusTest(TestCase):
    """NFR-02: halaman status pendaftaran tampil maksimal 3 detik."""

    BATAS_DETIK = 3.0

    def setUp(self):
        self.partner = buat_partner("Toko Kinerja", "kinerja@example.com", "081200000004")

    def test_nfr02_waktu_muat_halaman_status_di_bawah_3_detik(self):
        """Render halaman status (server-side) harus selesai < 3 detik."""
        session = self.client.session
        session["partner_application_id"] = self.partner.pk
        session.save()

        mulai = time.perf_counter()
        res = self.client.get(reverse("partner_ui:registration-status"))
        durasi = time.perf_counter() - mulai

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertLess(
            durasi, self.BATAS_DETIK,
            msg=f"Halaman status butuh {durasi:.3f} detik (batas {self.BATAS_DETIK} detik).",
        )

    def test_nfr02_waktu_respons_api_status_di_bawah_3_detik(self):
        """GET API cek status harus selesai < 3 detik."""
        mulai = time.perf_counter()
        res = APIClient().get(reverse("registration-status-api"), {"email": "kinerja@example.com"})
        durasi = time.perf_counter() - mulai

        self.assertEqual(res.status_code, status.HTTP_200_OK)
        self.assertLess(
            durasi, self.BATAS_DETIK,
            msg=f"API status butuh {durasi:.3f} detik (batas {self.BATAS_DETIK} detik).",
        )


class K06CekStatusEmailTest(TestCase):
    """T37/T42: cek status pakai email tidak membuka data pribadi."""

    def setUp(self):
        self.client_api = APIClient()
        buat_partner(
            "Toko Cek Status", "cekstatus@example.com", "081200000012",
            nik="3201010101010012",
        )

    def _cek(self, email):
        return self.client_api.get(reverse("registration-status-api"), {"email": email})

    def test_email_ditemukan_tanpa_data_pribadi(self):
        res = self._cek("cekstatus@example.com")
        self.assertEqual(res.status_code, status.HTTP_200_OK)
        isi = str(res.data)
        self.assertIn("pending", isi)
        # alasan_penolakan/alasan_penangguhan memang boleh dibaca pemiliknya (M3-US3 AC2),
        # jadi yang dilarang di cek status hanya identitas dan berkas.
        for field in FIELD_PRIVAT_IDENTITAS:
            with self.subTest(field=field):
                self.assertNotIn(field, isi, msg=f"Field privat '{field}' bocor di cek status.")
        self.assertNotIn("3201010101010012", isi, msg="NIK bocor di cek status.")

    def test_email_tidak_ditemukan_404(self):
        res = self._cek("tidakada@example.com")
        self.assertEqual(res.status_code, status.HTTP_404_NOT_FOUND)


class NFR03KesesuaianTampilanTest(TestCase):
    """NFR-03: label status mengikuti Panduan UI Bersama."""

    LABEL_RESMI = {
        "pending": "Menunggu Persetujuan",
        "ditolak": "Ditolak",
        "terverifikasi": "Terverifikasi",
    }

    def _render_status(self, partner):
        session = self.client.session
        session["partner_application_id"] = partner.pk
        session.save()
        return self.client.get(reverse("partner_ui:registration-status"))

    def test_nfr03_label_status_sesuai_panduan_ui(self):
        """Ketiga status wajib memakai label resmi dari Panduan UI Bersama."""
        for status_pendaftaran, label in self.LABEL_RESMI.items():
            with self.subTest(status=status_pendaftaran):
                Partner.objects.all().delete()
                partner = buat_partner(
                    f"Toko {status_pendaftaran}",
                    f"{status_pendaftaran}@example.com",
                    "081200000009",
                    status_pendaftaran=status_pendaftaran,
                )
                res = self._render_status(partner)
                self.assertEqual(res.status_code, status.HTTP_200_OK)
                html = res.content.decode("utf-8")
                self.assertIn(
                    label, html,
                    msg=f"Label '{label}' untuk status '{status_pendaftaran}' tidak ditemukan.",
                )

    def test_nfr03_alasan_penolakan_tampil_saat_ditolak(self):
        """Status Ditolak wajib menampilkan alasan penolakan (M3-US3 AC2)."""
        partner = buat_partner(
            "Toko Ditolak", "ditolak@example.com", "081200000010",
            status_pendaftaran=Partner.StatusPendaftaran.DITOLAK,
            alasan_penolakan="Berkas NIB tidak valid atau belum terlampir.",
        )
        res = self._render_status(partner)
        self.assertIn("Berkas NIB tidak valid atau belum terlampir.", res.content.decode("utf-8"))

    def test_nfr03_tidak_menampilkan_alasan_saat_pending(self):
        """Status Menunggu Persetujuan tidak boleh menampilkan blok alasan penolakan."""
        partner = buat_partner("Toko Pending", "pending@example.com", "081200000011")
        res = self._render_status(partner)
        html = res.content.decode("utf-8")
        self.assertIn("Menunggu Persetujuan", html)
        self.assertNotIn("Alasan penolakan", html)
