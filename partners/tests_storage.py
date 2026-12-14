"""Berkas identitas partner disimpan di bucket privat Supabase (tanpa URL publik)."""
import io
from unittest import mock

from django.core.files.base import ContentFile
from django.test import SimpleTestCase, override_settings

from partners.models import upload_ktp, upload_selfie
from partners.storage import SupabaseStorage


class _FakeResponse(io.BytesIO):
    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False


class SupabaseStoragePrivatTest(SimpleTestCase):
    def setUp(self):
        self.storage = SupabaseStorage()
        self.storage.supabase_anon_key = "anon-uji"

    def test_nama_berkas_acak_dan_tidak_memakai_nama_asli(self):
        a = upload_ktp(None, "ktp budi.JPG")
        b = upload_ktp(None, "ktp budi.JPG")
        self.assertRegex(a, r"^partner_documents/ktp/[0-9a-f]{32}\.jpg$")
        self.assertNotEqual(a, b)
        self.assertNotIn("budi", upload_selfie(None, "selfie_budi.png"))

    @override_settings(SUPABASE_SERVICE_ROLE_KEY="")
    def test_url_tidak_pernah_url_publik_supabase(self):
        url = self.storage.url("partner_documents/ktp/a.png")
        self.assertNotIn("/object/public/", url)
        self.assertNotIn("supabase.co", url)

    @override_settings(SUPABASE_SERVICE_ROLE_KEY="service-uji")
    def test_url_memakai_signed_url_kalau_kunci_server_ada(self):
        body = b'{"signedURL": "/object/sign/partner-documents/a.png?token=t"}'
        with mock.patch("urllib.request.urlopen", return_value=_FakeResponse(body)):
            url = self.storage.url("partner_documents/ktp/a.png")
        self.assertIn("/storage/v1/object/sign/partner-documents/a.png?token=t", url)

    @override_settings(SUPABASE_SERVICE_ROLE_KEY="service-uji")
    def test_upload_memakai_kunci_server_dan_tidak_menimpa(self):
        with mock.patch.object(SupabaseStorage.__mro__[1], "_save", return_value="partner_documents/ktp/x.png"), \
                mock.patch("urllib.request.urlopen", return_value=_FakeResponse(b"{}")) as urlopen:
            self.storage._save("partner_documents/ktp/x.png", ContentFile(b"isi", name="x.png"))
        req = urlopen.call_args[0][0]
        self.assertEqual(req.get_header("Authorization"), "Bearer service-uji")
        self.assertEqual(req.get_header("X-upsert"), "false")
