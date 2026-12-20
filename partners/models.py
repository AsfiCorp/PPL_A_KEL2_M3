import os
import uuid

from django.conf import settings
from django.db import models


def _random_name(folder, filename):
    """Nama berkas acak agar tidak bisa ditebak dan tidak menimpa berkas lain."""
    ext = os.path.splitext(filename)[1].lower()[:10]
    return f"{folder}{uuid.uuid4().hex}{ext}"


def upload_profil_usaha(instance, filename):
    return _random_name('partner_profiles/', filename)


def upload_ktp(instance, filename):
    return _random_name('partner_documents/ktp/', filename)


def upload_ktp_holder(instance, filename):
    return _random_name('partner_documents/ktp_holders/', filename)


def upload_selfie(instance, filename):
    return _random_name('partner_documents/selfie/', filename)


class Partner(models.Model):
    class KategoriUsaha(models.TextChoices):
        PRODUK = 'Produk', 'Produk'
        JASA = 'Jasa', 'Jasa'

    class StatusPendaftaran(models.TextChoices):
        # Empat status Sprint 2 (T18). Status adalah hasil aksi admin, bukan nama aksi.
        PENDING = 'pending', 'Menunggu Persetujuan'
        TERVERIFIKASI = 'terverifikasi', 'Terverifikasi'
        DITOLAK = 'ditolak', 'Ditolak'
        DITANGGUHKAN = 'ditangguhkan', 'Ditangguhkan'

    # Nomor partner = `id`. Dipakai M1 sebagai `partner_id` (kode PRT dihapus di T18).
    unit_usaha_id = models.IntegerField(null=True, blank=True)
    # id akun partner di M1. Kosong = akun M1 belum dibuat ("menunggu akun M1").
    m1_user_id = models.IntegerField(null=True, blank=True, db_index=True)

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='partner_applications',
        db_constraint=False
    )
    nama_usaha = models.CharField(max_length=255)
    kategori_usaha = models.CharField(
        max_length=50,
        choices=KategoriUsaha.choices
    )
    deskripsi_usaha = models.TextField()
    alamat_usaha = models.TextField()
    nomor_telepon_usaha = models.CharField(max_length=30)
    email_usaha = models.EmailField(unique=True)
    # Email login di M1, dari langkah pertama pendaftaran. Kosong untuk pendaftar
    # lama, yang login dengan email usaha.
    email_akun = models.EmailField(unique=True, null=True, blank=True)
    profil_usaha = models.ImageField(
        upload_to=upload_profil_usaha,
        null=True,
        blank=True
    )
    nama_lengkap = models.CharField(max_length=255, blank=True)
    nik = models.CharField(max_length=16, blank=True)
    tempat_lahir = models.CharField(max_length=100, blank=True)
    tanggal_lahir = models.DateField(null=True, blank=True)
    ktp = models.FileField(upload_to=upload_ktp, null=True, blank=True)
    foto_pemegang_ktp = models.FileField(
        upload_to=upload_ktp_holder,
        null=True,
        blank=True,
    )

    # Identitas Penanggung Jawab & Dokumen
    penanggung_jawab_nama = models.CharField(max_length=255, null=True, blank=True)
    penanggung_jawab_nik = models.CharField(max_length=16, null=True, blank=True)
    tempat_lahir = models.CharField(max_length=100, null=True, blank=True)
    tanggal_lahir = models.DateField(null=True, blank=True)
    foto_ktp = models.ImageField(
        upload_to=upload_ktp,
        null=True,
        blank=True
    )
    foto_memegang_ktp = models.ImageField(
        upload_to=upload_selfie,
        null=True,
        blank=True
    )

    # Password akun M1, terenkripsi (Fernet) sampai akun M1 dibuat, lalu dikosongkan.
    # M1 meminta password asli di POST /users, jadi M3 tidak menyimpan hash.
    password_encrypted = models.TextField(null=True, blank=True)

    status = models.CharField(
        max_length=20,
        choices=StatusPendaftaran.choices,
        default=StatusPendaftaran.PENDING
    )
    alasan_penolakan = models.TextField(blank=True, null=True)
    alasan_penangguhan = models.TextField(blank=True, null=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'partners'
        ordering = ['-created_at']
        verbose_name = 'Partner'
        verbose_name_plural = 'Partners'
        indexes = [
            models.Index(fields=['status', 'unit_usaha_id'], name='partners_status_unit_idx'),
        ]

    @property
    def email_login(self):
        return self.email_akun or self.email_usaha

    def save(self, *args, **kwargs):
        is_new = self.pk is None
        old_status = None
        if not is_new:
            orig = Partner.objects.filter(pk=self.pk).values('status').first()
            if orig:
                old_status = orig['status']

        super().save(*args, **kwargs)

        # Otomatis catat ke riwayat PartnerStatusLog
        if is_new:
            PartnerStatusLog.objects.create(
                partner=self,
                status_sebelum='none',
                status_sesudah=self.status,
                aksi='REGISTRASI_BARU',
                alasan='Pendaftaran partner baru oleh mitra'
            )
        elif old_status and old_status != self.status:
            alasan_text = (
                self.alasan_penolakan if self.status == self.StatusPendaftaran.DITOLAK
                else self.alasan_penangguhan if self.status == self.StatusPendaftaran.DITANGGUHKAN
                else 'Perubahan status pendaftaran oleh sistem/admin'
            )
            PartnerStatusLog.objects.create(
                partner=self,
                status_sebelum=old_status,
                status_sesudah=self.status,
                aksi=f'STATUS_{self.status.upper()}',
                alasan=alasan_text
            )

    def __str__(self):
        return f"{self.nama_usaha} #{self.pk} ({self.get_status_display()})"


class PartnerStatusLog(models.Model):
    partner = models.ForeignKey(
        Partner,
        on_delete=models.CASCADE,
        related_name='status_logs'
    )
    admin_id = models.BigIntegerField(null=True, blank=True)
    status_sebelum = models.CharField(max_length=20)
    status_sesudah = models.CharField(max_length=20)
    aksi = models.CharField(max_length=50)
    alasan = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'partner_status_logs'
        ordering = ['-created_at']
        verbose_name = 'Partner Status Log'
        verbose_name_plural = 'Partner Status Logs'

    def __str__(self):
        return f"Log #{self.pk} - {self.partner.nama_usaha} ({self.aksi})"


class PartnerAppeal(models.Model):
    """Banding partner atas penangguhan (M3-US4, dipakai T23)."""

    class Status(models.TextChoices):
        MENUNGGU = 'menunggu', 'Menunggu'
        DITERIMA = 'diterima', 'Diterima'
        DITOLAK = 'ditolak', 'Ditolak'

    partner = models.ForeignKey(Partner, on_delete=models.CASCADE, related_name='appeals')
    # Penangguhan yang dibanding: baris log saat partner ditangguhkan. Link banding dari
    # email terikat ke penangguhan ini, jadi link dari penangguhan lama ditolak.
    penangguhan_log = models.ForeignKey(
        PartnerStatusLog, on_delete=models.SET_NULL, null=True, blank=True, related_name='appeals'
    )
    isi_banding = models.TextField()
    link_bukti = models.URLField(max_length=500, null=True, blank=True)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.MENUNGGU)
    alasan_penolakan = models.TextField(null=True, blank=True)
    admin_id = models.BigIntegerField(null=True, blank=True)  # user_id admin M3 dari /me
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'partner_appeals'
        ordering = ['-created_at']
        indexes = [models.Index(fields=['partner', 'status'], name='appeals_partner_status_idx')]
        constraints = [
            # Hanya satu banding menunggu per partner (409 APPEAL_PENDING di T23).
            models.UniqueConstraint(
                fields=['partner'], condition=models.Q(status='menunggu'),
                name='appeals_one_pending_per_partner',
            ),
        ]

    def __str__(self):
        return f"Banding #{self.pk} - {self.partner.nama_usaha} ({self.status})"


class PartnerEventOutbox(models.Model):
    """Antrean event ke modul lain (T24): dicoba ulang 3 kali (1, 5, 30 menit)."""

    class Status(models.TextChoices):
        PENDING = 'pending', 'Menunggu dikirim'
        SENT = 'sent', 'Terkirim'
        FAILED = 'failed', 'Gagal'

    event_id = models.UUIDField(default=uuid.uuid4, unique=True, editable=False)
    event_type = models.CharField(max_length=50)  # partner.approved, partner.suspended, partner.activated
    target = models.CharField(max_length=10)      # modul penerima, contoh: M5
    payload = models.JSONField()                  # amplop event lengkap
    attempts = models.PositiveSmallIntegerField(default=0)
    next_retry_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PENDING)
    last_error = models.TextField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    sent_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'partner_event_outbox'
        ordering = ['created_at']
        indexes = [models.Index(fields=['status', 'next_retry_at'], name='outbox_status_retry_idx')]

    def __str__(self):
        return f"{self.event_type} -> {self.target} ({self.status})"


class PartnerReport(models.Model):
    """Laporan pembeli dari halaman lapor M3 (link di footer M5) (M3-US4, T23).

    Tidak menyimpan IP atau identitas pelapor. `device_hash` dan `ip_hash` adalah
    HMAC dengan SECRET_KEY, hanya untuk membatasi laporan ganda dan banjir laporan.
    """

    class Kategori(models.TextChoices):
        PESANAN_TIDAK_DIKIRIM = 'pesanan_tidak_dikirim', 'Pesanan tidak dikirim'
        PRODUK_TIDAK_SESUAI = 'produk_tidak_sesuai', 'Produk tidak sesuai deskripsi'
        PRODUK_DILARANG = 'produk_dilarang', 'Produk dilarang'
        PENIPUAN = 'penipuan', 'Penipuan'
        TOKO_TIDAK_BISA_DIHUBUNGI = 'toko_tidak_bisa_dihubungi', 'Toko tidak bisa dihubungi'
        INFORMASI_PALSU = 'informasi_palsu', 'Informasi toko palsu'
        LAINNYA = 'lainnya', 'Lainnya'

    class Status(models.TextChoices):
        BARU = 'baru', 'Baru'
        DITINDAKLANJUTI = 'ditindaklanjuti', 'Ditindaklanjuti'
        DIABAIKAN = 'diabaikan', 'Diabaikan'

    partner = models.ForeignKey(Partner, on_delete=models.CASCADE, related_name='reports')
    kategori = models.CharField(max_length=40, choices=Kategori.choices)
    keterangan = models.TextField(null=True, blank=True)  # hanya untuk kategori lainnya
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.BARU)
    # Penangguhan yang menindaklanjuti laporan ini (diisi saat admin menangguhkan).
    penangguhan_log = models.ForeignKey(
        PartnerStatusLog, on_delete=models.SET_NULL, null=True, blank=True, related_name='reports'
    )
    admin_id = models.BigIntegerField(null=True, blank=True)  # admin yang menindaklanjuti/mengabaikan
    device_hash = models.CharField(max_length=64)
    ip_hash = models.CharField(max_length=64)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        db_table = 'partner_reports'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['partner', 'status'], name='reports_partner_status_idx'),
            models.Index(fields=['partner', 'device_hash', 'created_at'], name='reports_device_day_idx'),
            models.Index(fields=['ip_hash', 'created_at'], name='reports_ip_time_idx'),
        ]

    def __str__(self):
        return f"Laporan #{self.pk} - {self.partner.nama_usaha} ({self.kategori})"
