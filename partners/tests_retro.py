"""Test tindakan Retrospective Sprint 1: cek status pakai email usaha (T38)
dan validasi di setiap langkah pendaftaran (T39)."""
from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from rest_framework import serializers

from .models import Partner
from .tests_admin import make_partner
from .validators import MSG_TELEPON_TIDAK_VALID, validate_phone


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
        self.assertContains(res, 'Alasan penangguhan')
        self.assertContains(res, 'Pesanan tidak dikirim.')


class TombolMataTest(TestCase):
    def test_kedua_kolom_password_punya_tombol_mata(self):
        res = self.client.get(reverse('partner_ui:partner-registration'))
        for field in ('id_password', 'id_confirm_password'):
            self.assertContains(res, f'aria-controls="{field}" data-password-toggle')


class CekEmailTest(TestCase):
    def cek(self, email, untuk):
        res = self.client.get(reverse('partner_ui:check-email'), {'email': email, 'untuk': untuk})
        self.assertEqual(res.status_code, 200)
        return res.json()

    def test_email_usaha_terdaftar_ditolak_di_kedua_langkah(self):
        make_partner('dipakai')
        for untuk in ('akun', 'usaha'):
            self.assertEqual(self.cek('Dipakai@contoh.com', untuk), {'terdaftar': True})

    def test_email_akun_partner_lain_hanya_berlaku_untuk_akun(self):
        get_user_model().objects.create_user('lain', email='akun@example.test')
        self.assertEqual(self.cek('akun@example.test', 'akun'), {'terdaftar': True})
        self.assertEqual(self.cek('akun@example.test', 'usaha'), {'terdaftar': False})

    def test_email_baru_dan_kosong(self):
        self.assertEqual(self.cek('baru@example.test', 'akun'), {'terdaftar': False})
        self.assertEqual(self.cek('', 'akun'), {'terdaftar': False})


class TeleponTest(TestCase):
    def test_nomor_valid(self):
        for value in ('081234567890', '+62 812-3456-7890', '0221234567'):
            self.assertEqual(validate_phone(value), value)

    def test_nomor_tidak_valid(self):
        for value in ('abc', '08123', '0' * 16, '0812abc67890'):
            with self.subTest(value=value), self.assertRaisesMessage(
                    serializers.ValidationError, MSG_TELEPON_TIDAK_VALID):
                validate_phone(value)
