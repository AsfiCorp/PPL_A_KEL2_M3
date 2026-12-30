"""Test tindakan Retrospective Sprint 1: cek status pakai email usaha (T38)
dan validasi di setiap langkah pendaftaran (T39)."""
import os
import tempfile
from io import BytesIO

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image
from rest_framework import serializers

from .models import Partner
from .tests_admin import make_partner
from .validators import MSG_TELEPON_TIDAK_VALID, validate_phone
from .validators import MSG_EMAIL_TANPA_AT


class CekStatusTest(TestCase):
    url = reverse('partner_ui:registration-status')

    def test_beranda_dan_pendaftaran_punya_tautan_cek_status(self):
        for page in ('home', 'partner-registration'):
            res = self.client.get(reverse(f'partner_ui:{page}'))
            self.assertContains(res, f'href="{self.url}?lookup=1"')

    def test_tanpa_pendaftaran_di_browser_menampilkan_form_email(self):
        self.assertContains(self.client.get(self.url), 'name="email"')

    def test_email_kosong_tetap_di_halaman_cek_status(self):
        res = self.client.get(self.url, {'email': '  '})
        self.assertContains(res, 'Email Usaha wajib diisi.')
        self.assertContains(res, 'name="email"')

    def test_format_email_salah(self):
        res = self.client.get(self.url, {'email': 'bukan-email'})
        self.assertContains(res, MSG_EMAIL_TANPA_AT)
        res = self.client.get(self.url, {'email': 'nama@'})
        self.assertContains(res, 'Format email tidak valid.')

    def test_nomor_partner_di_url_tidak_membuka_data_pendaftar_lain(self):
        partner = make_partner('rahasia')
        res = self.client.get(self.url, {'partner_id': partner.pk})
        self.assertNotContains(res, partner.nama_usaha)
        self.assertNotContains(res, partner.email_usaha)

    def test_alasan_penangguhan_tampil(self):
        partner = make_partner('tangguh')
        Partner.objects.filter(pk=partner.pk).update(
            status='ditangguhkan', alasan_penangguhan='Pesanan tidak dikirim.')
        res = self.client.get(self.url, {'email': 'TANGGUH@contoh.com'})
        self.assertContains(res, 'Alasan Penangguhan')
        self.assertContains(res, 'Pesanan tidak dikirim.')


class TombolMataTest(TestCase):
    def test_kedua_kolom_password_punya_tombol_mata(self):
        res = self.client.get(reverse('partner_ui:partner-registration'))
        for field in ('id_password', 'id_confirm_password'):
            self.assertContains(res, f'aria-controls="{field}" data-password-toggle')


class CekLangkahTest(TestCase):
    def cek(self, **data):
        res = self.client.post(reverse('partner_ui:check-step'), data)
        self.assertEqual(res.status_code, 200)
        return res.json()['errors']

    def test_email_sudah_terdaftar(self):
        make_partner('dipakai')
        get_user_model().objects.create_user('lain', email='akun@example.test')
        pesan = 'Email sudah terdaftar.'
        self.assertEqual(self.cek(account_email='Dipakai@contoh.com'), {'account_email': pesan})
        self.assertEqual(self.cek(account_email='akun@example.test'), {'account_email': pesan})
        self.assertEqual(self.cek(email_usaha='Dipakai@contoh.com'), {'email_usaha': pesan})

    def test_email_tanpa_tanda_at(self):
        for field in ('account_email', 'email_usaha'):
            self.assertEqual(self.cek(**{field: 'bukan-email'}), {field: MSG_EMAIL_TANPA_AT})
            self.assertEqual(self.cek(**{field: 'nama@'}), {field: 'Format email tidak valid.'})

    def test_nik_sudah_terdaftar(self):
        make_partner('nik', nik='3217081234567891')
        self.assertEqual(self.cek(nik='3217081234567891'), {'nik': 'NIK sudah terdaftar.'})

    def test_aturan_lain_sama_dengan_saat_dikirim(self):
        errors = self.cek(
            account_email='baru@example.test', password='usaha1@example.test',
            confirm_password='usaha1@example.test', email_usaha='usaha1@example.test')
        self.assertEqual(list(errors), ['password'])
        errors = self.cek(
            nama_usaha='x' * 256, nomor_telepon_usaha='abc', email_usaha='a@b',
            nama_lengkap='x' * 256, tempat_lahir='x' * 101, tanggal_lahir='2020-01-01')
        self.assertEqual(set(errors), {
            'nama_usaha', 'nomor_telepon_usaha', 'email_usaha',
            'nama_lengkap', 'tempat_lahir', 'tanggal_lahir'})

    def test_isian_benar_lolos_dan_tidak_disimpan(self):
        self.assertEqual(self.cek(
            account_email='baru@example.test', password='Rahasia123', confirm_password='Rahasia123',
            nama_usaha='Toko', kategori_usaha='Produk', email_usaha='usaha@example.test',
            nik='3217081234567892', tanggal_lahir='1995-04-12'), {})
        self.assertFalse(Partner.objects.exists())

    def test_hanya_post(self):
        self.assertEqual(self.client.get(reverse('partner_ui:check-step')).status_code, 405)


class BerkasIdentitasTest(TestCase):
    """Form mengirim tiap foto sekali; backend mengisi kolom pasangannya."""

    def setUp(self):
        media = tempfile.TemporaryDirectory()
        self.addCleanup(media.cleanup)
        override = override_settings(MEDIA_ROOT=media.name)
        override.enable()
        self.addCleanup(override.disable)

    def kirim(self, ktp):
        foto = BytesIO()
        Image.new('RGB', (20, 20)).save(foto, 'PNG')
        return self.client.post('/api/m3/v1/partners/', {
            'complete_registration': 'true', 'account_email': 'baru@example.test',
            'password': 'Rahasia123', 'confirm_password': 'Rahasia123',
            'nama_usaha': 'Toko', 'kategori_usaha': 'Produk', 'deskripsi_usaha': 'd', 'alamat_usaha': 'a',
            'nomor_telepon_usaha': '081234567890', 'email_usaha': 'usaha@example.test',
            'nama_lengkap': 'Baru', 'nik': '3217081234567892', 'tempat_lahir': 'Bandung',
            'tanggal_lahir': '1995-04-12',
            'ktp': SimpleUploadedFile('ktp.png', ktp, 'image/png'),
            'foto_pemegang_ktp': SimpleUploadedFile('selfie.png', foto.getvalue(), 'image/png'),
        })

    def test_foto_besar_tersimpan_di_kedua_kolom(self):
        # Di atas 2,5 MB Django memakai berkas sementara yang dipindahkan saat disimpan.
        foto = BytesIO()
        Image.frombytes('RGB', (1000, 1000), os.urandom(3_000_000)).save(foto, 'PNG')
        res = self.kirim(foto.getvalue())
        self.assertEqual(res.status_code, 201, res.content)
        partner = Partner.objects.get()
        for field in (partner.ktp, partner.foto_ktp):
            with field.open('rb') as saved:
                self.assertTrue(saved.read() == foto.getvalue())
        self.assertTrue(partner.foto_memegang_ktp)

    def test_berkas_bukan_gambar_ditolak(self):
        res = self.kirim(b'bukan gambar')
        self.assertEqual(res.status_code, 422)
        self.assertEqual(res.json()['error']['fields'], {
            'ktp': 'Format berkas foto KTP harus berupa gambar JPG atau PNG.'})
        self.assertFalse(Partner.objects.exists())


class TeleponTest(TestCase):
    def test_nomor_valid(self):
        for value in ('081234567890', '+62 812-3456-7890', '0221234567'):
            self.assertEqual(validate_phone(value), value)

    def test_nomor_tidak_valid(self):
        for value in ('abc', '08123', '0' * 16, '0812abc67890'):
            with self.subTest(value=value), self.assertRaisesMessage(
                    serializers.ValidationError, MSG_TELEPON_TIDAK_VALID):
                validate_phone(value)


class PerbaikanDefectQATest(TestCase):
    """Regresi untuk defect FE yang ditutup QA (BUG-003, BUG-005)."""

    url_daftar = reverse('partner_ui:partner-registration')

    def test_bug003_input_tanggal_lahir_punya_batas_usia(self):
        """BUG-003: input tanggal lahir punya min (17 tahun) dan max (hari ini)."""
        from django.utils import timezone

        res = self.client.get(self.url_daftar)
        self.assertEqual(res.status_code, 200)
        html = res.content.decode('utf-8')

        hari_ini = timezone.localdate()
        usia_minimal = 17
        batas = hari_ini.replace(year=hari_ini.year - usia_minimal)
        tag = html[html.index('id="id_tanggal_lahir"'):]
        tag = tag[:tag.index('>')]
        self.assertIn(f'max="{hari_ini.isoformat()}"', tag)
        self.assertIn(f'min="{batas.isoformat()}"', tag)

    def test_bug005_email_pending_di_perangkat_lain_dapat_tautan_cek_status(self):
        """BUG-005: daftar ulang dengan email yang masih pending -> notis + tautan cek status.

        Session browser ini tidak punya pendaftaran (meniru perangkat lain).
        """
        make_partner('bug005')  # status pending, email bug005@contoh.com

        res = self.client.post(self.url_daftar, {
            'complete_registration': 'true',
            'email_usaha': 'bug005@contoh.com',
        })
        self.assertEqual(res.status_code, 200)
        self.assertNotIn('partner_application_id', self.client.session)

        html = res.content.decode('utf-8')
        self.assertIn('masih diproses', html)
        self.assertIn('bug005@contoh.com', html)
        self.assertIn('Cek Status Pendaftaran', html)
        self.assertIn('/pendaftaran-partner/status/?email=bug005%40contoh.com', html)

    def test_bug005_tidak_ada_notis_bila_email_baru(self):
        """Email yang belum terdaftar tidak menampilkan notis pending."""
        res = self.client.post(self.url_daftar, {
            'complete_registration': 'true',
            'email_usaha': 'belumada@contoh.com',
        })
        self.assertEqual(res.status_code, 200)
        self.assertNotIn('masih diproses', res.content.decode('utf-8'))

    def test_bug005_tidak_ada_notis_bila_pendaftar_sudah_ditolak(self):
        """Notis 'masih diproses' hanya untuk status pending, bukan ditolak."""
        make_partner('bug005b', status='ditolak')
        res = self.client.post(self.url_daftar, {
            'complete_registration': 'true',
            'email_usaha': 'bug005b@contoh.com',
        })
        self.assertNotIn('masih diproses', res.content.decode('utf-8'))
