import os
import urllib.request
import urllib.error
import urllib.parse
from django.core.files.storage import FileSystemStorage
from django.conf import settings


class SupabaseStorage(FileSystemStorage):
    """
    Storage backend yang menyimpan berkas ke Supabase Cloud Storage
    bila konfigurasi SUPABASE_ANON_KEY tersedia.
    Jika tidak tersedia (misal saat automated test lokal tanpa koneksi),
    secara otomatis beralih ke FileSystemStorage lokal.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.supabase_url = os.environ.get('SUPABASE_URL', 'https://ahemuctnwslwikbqyyrv.supabase.co').rstrip('/')
        self.supabase_anon_key = os.environ.get('SUPABASE_ANON_KEY', '')
        self.bucket = 'partner-documents'

    def _save(self, name, content):
        # Simpan ke storage lokal / tmp
        saved_name = super()._save(name, content)

        if self.supabase_anon_key:
            try:
                content.seek(0)
                file_data = content.read()
                quoted_name = urllib.parse.quote(saved_name, safe='/')
                upload_url = f"{self.supabase_url}/storage/v1/object/{self.bucket}/{quoted_name}"
                headers = {
                    'apikey': self.supabase_anon_key,
                    'Authorization': f"Bearer {self.supabase_anon_key}",
                    'Content-Type': getattr(content, 'content_type', 'application/octet-stream'),
                    'x-upsert': 'true'
                }
                req = urllib.request.Request(upload_url, data=file_data, headers=headers, method='POST')
                with urllib.request.urlopen(req, timeout=15) as resp:
                    pass
            except Exception as e:
                # Jangan biarkan error upload membatalkan transaksi bila lokal tersimpan
                pass

        return saved_name

    def url(self, name):
        if self.supabase_anon_key:
            quoted_name = urllib.parse.quote(name, safe='/')
            return f"{self.supabase_url}/storage/v1/object/public/{self.bucket}/{quoted_name}"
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
