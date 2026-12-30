# Cara Memeriksa NFR Modul 3 — Panduan Praktis

**Modul:** 3 — Manajemen Partner · **Sprint:** 1 · **QA:** Athailah
**Tanggal:** 7 Desember 2026 · **Baseline:** 52 test fungsional PASSED

Dokumen ini menjawab satu pertanyaan: **tiga NFR di Dokumen Teknis itu diperiksa dengan cara apa?**
Untuk tiap NFR diberikan tiga tingkat pemeriksaan — pilih sesuai kebutuhan (manual untuk lampiran screenshot, otomatis untuk bukti CI).

| NFR | Kategori | Kriteria | Metode | Status |
|:--|:--|:--|:--|:--|
| **NFR-01** | Keamanan | Partner hanya melihat status & informasi pendaftaran **miliknya sendiri** | Uji akses lintas data (IDOR) | ✅ **LULUS** (sejak T37/K-06) — sebelumnya ❌ GAGAL, lihat "Pembaruan" |
| **NFR-02** | Kinerja | Halaman status tampil **maksimal 3 detik** | Ukur waktu muat | ✅ LULUS |
| **NFR-03** | Tampilan | Tampilan mengikuti **Panduan UI Bersama** (Menunggu Persetujuan / Ditolak / Terverifikasi) | Inspeksi visual + cek label | ✅ LULUS |

---

## 0. Cara Tercepat: Jalankan Test Otomatis

Saya sudah membuatkan file test-nya: **`partners/tests_nfr.py`** (8 test).

```bash
cd '/Volumes/ssd atha/PPL_A_KEL2_M3'
./venv/bin/python manage.py test partners.tests_nfr -v 2
```

Hasil saat ini (7 Des 2026):

```
Ran 8 tests — FAILED (failures=3)
  NFR-01  GAGAL  3 test  -> endpoint detail membocorkan data partner lain
  NFR-02  LULUS  2 test
  NFR-03  LULUS  3 test
```

Bandingkan dengan test fungsional yang tetap hijau:

```bash
./venv/bin/python manage.py test partners -v 1     # 52 test, OK
```

---

## Pembaruan 30 Desember 2026 — QA ulang atas kode `origin/test` @ `93c6495`

**NFR-01 sudah diperbaiki** lewat T37/K-06 (`partners/public_api.py`):

- `PartnerPublicDetailView` kini hanya menjawab partner **terverifikasi**; pendaftar pending/ditolak dijawab **404** (sama seperti partner tidak ada).
- Field yang dikirim hanya field publik: tanpa NIK, tanggal lahir, berkas KTP, alasan penolakan.
- Cek status pakai email hanya mengembalikan status + alasan (alasan memang boleh dibaca pemiliknya, M3-US3 AC2).

Bagian A–D di atas NFR-01 menjelaskan **kondisi sebelum perbaikan** (7 Des) dan dipertahankan sebagai catatan cacat INC-01. Test keamanannya kini ada di `partners/tests_nfr.py` (kelas `NFR01KeamananKepemilikanDataTest` dan `K06CekStatusEmailTest`), 11 test lulus.

**Catatan kinerja (NFR-02):** halaman status tetap < 3 detik. Namun pemuatan **pertama** `/pendaftaran-partner/` bergantung pada M2 (`/unit-usaha`): terukur 2,8 detik saat M2 lambat, dan dapat mencapai ±12 detik (timeout 6 dtk × 2 percobaan) bila M2 tidak terjangkau dan cache kosong. Lihat OBS-01 di `QA_DEFECT_LOG_SPRINT_2.md`.

---

## NFR-01 — Keamanan: Hanya Data Milik Sendiri

**Kriteria:** Partner hanya dapat melihat status dan informasi pendaftaran miliknya sendiri.
**Cara di Dokumen Teknis:** *Menguji akses menggunakan Partner dengan data pendaftaran berbeda.*

### A. Pemeriksaan Manual (paling meyakinkan untuk lampiran)

Ini yang disebut "uji akses dengan data berbeda" — namanya **IDOR** (*Insecure Direct Object Reference*).

1. **Siapkan dua partner** yang berbeda pemilik. Catat ID-nya:
   - Partner A → `id = 1` (milik akun yang Anda pakai)
   - Partner B → `id = 2` (milik orang lain)
2. **Login sebagai Partner A** (atau jangan login sama sekali untuk kasus terburuk).
3. Buka di browser / Postman:

   ```
   GET http://127.0.0.1:8000/api/m3/v1/partners/2/
   ```

4. **Yang diharapkan:** `401` (belum login) atau `403` (login tapi bukan pemilik).
5. **Yang terjadi sekarang:** `200 OK` + seluruh data Partner B — nama usaha, **email**, **nomor telepon**, **NIK**, **alasan penolakan**. Ini kebocoran data pribadi.

### B. Bukti dari kode

| Lokasi | Masalah |
|:--|:--|
| `partners/views.py` → `PartnerDetailView.get()` | Tidak ada `permission_classes`, tidak ada `request.user`, tidak ada filter pemilik. Query langsung `Partner.objects.filter(pk=...)` |
| `docs/openapi.yaml` → `GET /partners/{id}` | `security: []` — kontraknya sendiri menyatakan **publik** |

Bandingkan: seluruh endpoint `/admin/partners*` sudah benar memakai `security: [bearerAuth]`.

### C. Hasil uji otomatis (terbukti)

```
FAIL test_nfr01_akses_anonim_data_partner_lain_ditolak
  AssertionError: 200 not found in (401, 403) : Data partner lain terbuka untuk publik (HTTP 200).

FAIL test_nfr01_akses_anonim_tidak_membocorkan_data_pribadi
  AssertionError: 'orang@example.com' unexpectedly found in response
  Response memuat: nama_usaha, email_usaha, nomor_telepon_usaha, nik, alasan_penolakan

FAIL test_nfr01_partner_login_hanya_melihat_miliknya_sendiri
  AssertionError: 200 not found in (403, 404) : Partner A dapat membaca data partner B.
```

### D. Rekomendasi perbaikan (untuk Hari)

```python
from rest_framework.permissions import IsAuthenticated

class PartnerDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk=None, identifier=None, *args, **kwargs):
        val = pk if pk is not None else identifier
        qs = Partner.objects.all()
        partner = (qs.filter(pk=int(val)).first() if str(val).isdigit()
                   else qs.filter(partner_id__iexact=str(val)).first())
        if not partner:
            return Response({...}, status=404)
        # KUNCI NFR-01: hanya pemilik atau admin
        if partner.user_id != request.user.id and not request.user.is_staff:
            return Response(
                {"success": False,
                 "error": {"code": "FORBIDDEN",
                           "message": "Anda tidak berhak mengakses data partner ini.",
                           "fields": None}},
                status=403)
        ...
```

Lalu ubah `docs/openapi.yaml` untuk `GET /partners/{id}` menjadi `security: - bearerAuth: []`.

> **Catatan penting:** Modul 4 & 5 juga memanggil endpoint ini untuk verifikasi status mitra. Jika endpoint dikunci, siapkan **service token** atau endpoint terpisah agar integrasi tidak putus. Koordinasikan dengan tim M4/M5 sebelum menutup akses.

---

## NFR-02 — Kinerja: Halaman Status ≤ 3 Detik

**Kriteria:** Halaman status pendaftaran ditampilkan maksimal 3 detik.
**Cara di Dokumen Teknis:** *Mengukur waktu pemuatan halaman melalui browser.*

### A. Manual — DevTools (paling sesuai bunyi NFR)

1. Jalankan server: `./venv/bin/python manage.py runserver`
2. Buka halaman status: `http://127.0.0.1:8000/pendaftaran-partner/status/`
3. Tekan **F12** → tab **Network** → centang **Disable cache** → **Ctrl+R**
4. Lihat baris paling bawah (status bar): **`Load: 850 ms`** atau **`Finish: 1.2 s`**
5. **Lulus** jika `Load` **< 3000 ms**.

Catat 3 kali percobaan (cold start vs warm cache) dan ambil rata-rata.

### B. Manual — Lighthouse (skor + screenshot rapi)

1. F12 → tab **Lighthouse** → pilih **Performance** → **Analyze page load**
2. Lihat metrik **LCP** (*Largest Contentful Paint*) — target < 2.5 s
3. Screenshot hasilnya untuk lampiran Bab 4.3

### C. Otomatis (sudah dibuat)

Dua test di `partners/tests_nfr.py` mengukur waktu render server-side dengan `time.perf_counter()`:

- `test_nfr02_waktu_muat_halaman_status_di_bawah_3_detik` → halaman UI
- `test_nfr02_waktu_respons_api_status_di_bawah_3_detik` → endpoint API

Keduanya **LULUS** (render < 3 detik). Ini mengukur waktu **server**, bukan waktu unduh aset di browser — karena itu DevTools tetap dipakai untuk bukti utama.

---

## NFR-03 — Tampilan: Sesuai Panduan UI Bersama

**Kriteria:** Tampilan halaman status mengikuti Panduan UI Bersama, termasuk status **Menunggu Persetujuan**, **Ditolak**, **Terverifikasi**.
**Cara di Dokumen Teknis:** *Memeriksa kesesuaian tampilan dengan Panduan UI Bersama.*

### A. Manual — Checklist visual

Buka halaman status untuk **tiap** status (ubah `status` record di DB atau lewat admin), lalu bandingkan dengan Panduan UI Bersama:

| Status di DB | Label wajib muncul | Warna badge | Ada alasan? |
|:--|:--|:--|:--|
| `pending` | **Menunggu persetujuan** | kuning / netral | tidak |
| `ditolak` | **Ditolak** | merah | **ya**, wajib tampil |
| `terverifikasi` | **Terverifikasi** | hijau | tidak |
| `ditangguhkan` | **Ditangguhkan** | abu-abu | — |

Cara cepat mengubah status untuk pengujian:

```bash
./venv/bin/python manage.py shell -c "
from partners.models import Partner
p = Partner.objects.first()
p.status = 'ditolak'
p.alasan_penolakan = 'Berkas NIB tidak valid.'
p.save()
print('status ->', p.status)
"
```

Lalu refresh halaman status dan periksa: label, warna badge, ikon, dan munculnya alasan penolakan.

### B. Bukti dari kode

`partners/templates/partners/registration_status.html` baris 61–69 memetakan status ke label:

```django
{% if partner.status == 'pending' %}
    <span class="status-badge status-pending">...Menunggu persetujuan</span>
{% elif partner.status == 'terverifikasi' %}
    <span class="status-badge status-success">...Terverifikasi</span>
{% elif partner.status == 'ditolak' %}
    <span class="status-badge status-danger">...Ditolak</span>
{% else %}
    <span class="status-badge status-neutral">...Ditangguhkan</span>
{% endif %}
```

### C. Otomatis (sudah dibuat)

Tiga test memverifikasi label resmi benar-benar muncul di HTML hasil render:

- `test_nfr03_label_status_sesuai_panduan_ui` — ketiga label wajib ada
- `test_nfr03_alasan_penolakan_tampil_saat_ditolak` — alasan tampil saat ditolak
- `test_nfr03_tidak_menampilkan_alasan_saat_pending` — tidak muncul saat pending

Semua **LULUS**.

---

## Ringkasan untuk Bab 4.3

| NFR | Metode bukti | Hasil | Tindak lanjut |
|:--|:--|:--|:--|
| NFR-01 | Test otomatis + probe manual | ❌ GAGAL | **INC-01 Kritis** → perbaiki `PartnerDetailView`, tambah `permission_classes` + cek kepemilikan; update OpenAPI. Koordinasi M4/M5 |
| NFR-02 | DevTools Network + test otomatis | ✅ LULUS | Lampirkan screenshot `Load: <3 s` |
| NFR-03 | Checklist visual + test otomatis | ✅ LULUS | Lampirkan screenshot 3 status |

**Catatan:** NFR-01 yang gagal ini **tidak menutup Sprint 1**, karena AC fungsional M3-US1/M3-US3 tetap terpenuhi. Namun untuk platform yang menyimpan NIK & dokumen KTP, kebocoran ini wajib diperbaiki sebelum rilis publik.
