import os
import urllib.request
import urllib.error
import urllib.parse
from django.core.files.storage import FileSystemStorage
from django.conf import settings


class SupabaseStorage(FileSystemStorage):
    """
    Storage backend yang menyimpan berkas ke bucket privat Supabase Storage.

    - Upload memakai `SUPABASE_SERVICE_ROLE_KEY` (cadangan: `SUPABASE_ANON_KEY`).
      Kunci hanya dipakai di server, tidak pernah dikirim ke browser.
    - Bucket `partner-documents` privat: berkas hanya bisa dibuka lewat
      signed URL berumur pendek, tidak pernah lewat URL publik.
    - Tanpa kunci (automated test lokal) berkas hanya disimpan di disk lokal.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.supabase_url = os.environ.get('SUPABASE_URL', 'https://ahemuctnwslwikbqyyrv.supabase.co').rstrip('/')
        self.supabase_anon_key = os.environ.get('SUPABASE_ANON_KEY', '')
        self.bucket = 'partner-documents'

    def _save(self, name, content):
        # Simpan ke storage lokal / tmp
        saved_name = super()._save(name, content)

        upload_key = getattr(settings, 'SUPABASE_SERVICE_ROLE_KEY', '') or self.supabase_anon_key
        if upload_key:
            try:
                content.seek(0)
                file_data = content.read()
                quoted_name = urllib.parse.quote(saved_name, safe='/')
                upload_url = f"{self.supabase_url}/storage/v1/object/{self.bucket}/{quoted_name}"
                headers = {
                    'apikey': upload_key,
                    'Authorization': f"Bearer {upload_key}",
                    'Content-Type': getattr(content, 'content_type', 'application/octet-stream'),
                    # Nama berkas sudah unik (lihat partners.models), jadi berkas
                    # yang sudah ada tidak boleh ditimpa.
                    'x-upsert': 'false'
                }
                req = urllib.request.Request(upload_url, data=file_data, headers=headers, method='POST')
                with urllib.request.urlopen(req, timeout=15) as resp:
                    pass
            except Exception:
                # Jangan biarkan error upload membatalkan transaksi bila lokal tersimpan
                pass

        return saved_name

    def url(self, name):
        # Bucket privat: tidak ada URL publik. Pakai signed URL kalau kunci server
        # tersedia, kalau tidak (lokal, test) pakai URL media lokal.
        signed = self.signed_url(name)
        if signed:
            return signed
        return super().url(name)

    def signed_url(self, name, expires_in=None):
        """Signed URL berumur pendek untuk berkas di bucket privat (T22, T36).

        Memakai `SUPABASE_SERVICE_ROLE_KEY` (hanya di server, tidak pernah dikirim
        ke browser). Kembalikan None kalau kunci belum diisi atau Supabase gagal.
        """
        import json

        service_key = getattr(settings, 'SUPABASE_SERVICE_ROLE_KEY', '')
        if not service_key or not name:
            return None
        expires_in = expires_in or getattr(settings, 'SIGNED_URL_SECONDS', 600)
        quoted_name = urllib.parse.quote(name, safe='/')
        req = urllib.request.Request(
            f"{self.supabase_url}/storage/v1/object/sign/{self.bucket}/{quoted_name}",
            data=json.dumps({'expiresIn': int(expires_in)}).encode(),
            headers={
                'apikey': service_key,
                'Authorization': f"Bearer {service_key}",
                'Content-Type': 'application/json',
            },
            method='POST',
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                signed = json.loads(resp.read()).get('signedURL')
        except Exception:
            return None
        if not signed:
            return None
        return f"{self.supabase_url}/storage/v1{signed}"
