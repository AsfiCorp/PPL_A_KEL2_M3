"""Base path /m3 untuk portal M1 (Panduan Integrasi M3 bagian 2.2).

Rewrite M1 membuang /m3 sebelum request sampai ke M3, jadi request tetap
masuk ke rute biasa. Yang berubah hanya URL yang dibuat Django di halaman.
"""
from django.test import TestCase, override_settings
from django.urls import set_script_prefix

from .tests_admin import make_partner


class BasePathKosongTestCase(TestCase):
    """Lokal dan domain M3 langsung: M3_BASE_PATH kosong, link tanpa awalan."""

    def test_link_dan_static_tanpa_awalan(self):
        res = self.client.get('/')
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'href="/pendaftaran-partner/"')
        self.assertContains(res, 'href="/static/partners/site.css"')
        self.assertContains(res, '<body data-base="/">')


@override_settings(FORCE_SCRIPT_NAME='/m3', STATIC_URL='/m3/static/')
class BasePathM3TestCase(TestCase):
    """Lewat portal M1: M3_BASE_PATH=/m3."""

    def setUp(self):
        # Di production WSGIHandler memanggil set_script_prefix(FORCE_SCRIPT_NAME)
        # di setiap request. Test client tidak melakukannya, jadi diatur di sini.
        set_script_prefix('/m3/')
        self.addCleanup(set_script_prefix, '/')

    def test_link_halaman_memakai_awalan_m3(self):
        res = self.client.get('/')
        self.assertEqual(res.status_code, 200)
        self.assertContains(res, 'href="/m3/pendaftaran-partner/"')
        self.assertNotContains(res, 'href="/pendaftaran-partner/"')

    def test_static_memakai_awalan_m3(self):
        res = self.client.get('/')
        self.assertContains(res, 'href="/m3/static/partners/site.css"')
        self.assertContains(res, 'src="/m3/static/partners/site.js"')

    def test_body_menyimpan_base_path_untuk_javascript(self):
        res = self.client.get('/')
        self.assertContains(res, '<body data-base="/m3/">')

    def test_redirect_memakai_awalan_m3(self):
        session = self.client.session
        session['partner_application_id'] = make_partner('base-path').pk
        session.save()
        res = self.client.get('/pendaftaran-partner/')
        self.assertRedirects(res, '/m3/pendaftaran-partner/status/', fetch_redirect_response=False)

    def test_form_pendaftaran_mengirim_ke_awalan_m3(self):
        res = self.client.get('/pendaftaran-partner/')
        self.assertContains(res, 'action="/m3/pendaftaran-partner/"')
