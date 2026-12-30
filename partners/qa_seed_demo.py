"""Mengisi data contoh untuk uji manual QA Sprint 2 (DB lokal saja).

Jalankan:  ./venv/bin/python manage.py shell < partners/qa_seed_demo.py
"""
from django.utils import timezone

from partners.models import Partner
from partners.tests_admin import encrypt_password

S = Partner.StatusPendaftaran
hari_ini = timezone.localdate()

DATA = [
    ("QA Pending", "qa-pending@contoh.com", S.PENDING, ""),
    (
        "QA Ditolak", "qa-ditolak@contoh.com", S.DITOLAK,
        "Berkas NIB tidak terlampir. Silakan daftar ulang dengan berkas lengkap.",
    ),
    ("QA Terverifikasi", "qa-terverifikasi@contoh.com", S.TERVERIFIKASI, ""),
]

for nama, email, st, alasan in DATA:
    obj, dibuat = Partner.objects.get_or_create(
        email_usaha=email,
        defaults=dict(
            nama_usaha=nama,
            kategori_usaha="Produk",
            deskripsi_usaha="Data contoh untuk uji manual QA Sprint 2.",
            alamat_usaha="Jl. Uji Manual No. 1",
            nomor_telepon_usaha="081200009999",
            status=st,
            penanggung_jawab_nama="Peserta Uji QA",
            penanggung_jawab_nik="320101010109999",
            password_encrypted=encrypt_password("QaManual123"),
            tanggal_lahir=hari_ini.replace(year=hari_ini.year - 30),
        ),
    )
    if alasan and not obj.alasan_penolakan:
        obj.alasan_penolakan = alasan
        obj.save(update_fields=["alasan_penolakan"])
    print("DIBUAT" if dibuat else "SUDAH ADA", obj.email_usaha, obj.status)

print("total partner:", Partner.objects.count())
