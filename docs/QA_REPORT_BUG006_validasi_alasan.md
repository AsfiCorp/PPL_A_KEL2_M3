# Laporan QA — BUG-006: Alasan penangguhan/penolakan tidak divalidasi kontennya

- **Ditemukan oleh:** Athailah (QA / Tester), exploratory testing
- **Tanggal:** 14 Desember 2026
- **Severity:** Major — menyangkut AC eksplisit M3-US4-7 dan M3-US3-2
- **Owner:** Backend (Hari) + Frontend (Trimeldawani)
- **Status:** Open
- **Branch verifikasi:** `origin/feature/partners` @ `944eb9c` (admin UI); jalur API admin di `origin/test` @ `2218b26` punya cacat serupa

## 1. Ringkasan

Saat ini admin bisa menangguhkan partner dengan alasan berisi simbol murni seperti
`@#` — sistem hanya memvalidasi bahwa field **tidak kosong setelah strip**. Tidak ada
batasan panjang minimal, tidak ada cek bahwa isinya bermakna (minimal mengandung
huruf/angka), dan tidak ada batas panjang maksimal.

Alasan seperti ini juga tersimpan ke audit log dan **dikirim via email ke partner**,
sehingga partner menerima penangguhan resmi dengan alasan `@#`. Cacat identik ada
pada alasan **penolakan pendaftaran** (`reject`), yang alamannya ditampilkan ke
partner di halaman status (M3-US3-2).

## 2. Bukti (kode, tidak perlu menebak)

### UI — `partners/admin_ui.py`

`suspend_partner` (baris 291, 297):
```python
reason = request.POST.get("alasan_penangguhan", "").strip()
...
if not reason:        # <-- satu-satunya validasi; "@#" lolos
```
Alasan lalu dipakai untuk email penangguhan (baris 303–305, `suspension_reason`).

`reject_partner` (baris 256, 262): pola identik untuk `alasan_penolakan`.

### API — `partners/admin_api.py` (branch `test`)

`AdminPartnerRejectView.validate` (baris 318–320):
```python
alasan = body.get("alasan_penolakan")
alasan = alasan.strip() if isinstance(alasan, str) else ""
if not alasan:        # "@#" lolos juga di jalur API
```

### Form — `partners/admin_forms.py`

Tidak ada field alasan dan tidak ada validasi apa pun untuk alasan.

### Repro langkah

1. Login sebagai admin (`is_staff=True`).
2. Buka `/kelola-partner/`, pilih partner `terverifikasi`, klik Tangguhkan.
3. Isi alasan penangguhan dengan `@#` (atau `!!!` atau `-----`).
4. Submit → partner ditangguhkan dengan alasan `@#`.
5. Bukti lanjutan: baris `partner_status_logs` berisi `suspension_reason = "@#"`;
   email penangguhan ke partner memuat alasan yang sama.

## 3. Dampak

| Dampak | Penjelasan |
|---|---|
| Pelanggaran AC M3-US4-7 | AC: alasan wajib diisi; kenyataannya "diisi apa saja" dianggap sah |
| Email penangguhan tidak informatif | Partner menerima email resmi dengan alasan `@#` → tidak tahu pelanggarannya apa |
| Banding tidak berbasis informasi | Partner harus menebak alasan untuk menyusun banding (AC M3-US4-4) |
| Audit log tidak dapat dipertanggungjawabkan | `partner_status_logs` adalah bukti keputusan admin; isinya bisa jadi sampah simbol |
| Alasan penolakan tampil ke partner (M3-US3-2) | Jalur reject punya cacat yang sama — halaman status menampilkan alasan simbol |

## 4. Usulan perbaikan (action items)

### Backend (Hari) — sumber kebenaran validasi

Buat satu helper, dipakai bersama oleh admin UI dan admin API:

```python
MSG_ALASAN_TIDAK_VALID = (
    "Alasan wajib diisi dengan keterangan yang jelas "
    "(minimal 10 karakter dan mengandung huruf/angka, maksimal 500 karakter)."
)

def validate_alasan(value, *, min_len=10, max_len=500):
    """Return None jika valid, atau pesan error jika tidak."""
    if not isinstance(value, str):
        return MSG_ALASAN_TIDAK_VALID
    alasan = value.strip()
    if len(alasan) < min_len or len(alasan) > max_len:
        return MSG_ALASAN_TIDAK_VALID
    # tolak simbol murni: wajib ada huruf atau angka
    if not any(ch.isalnum() for ch in alasan):
        return MSG_ALASAN_TIDAK_VALID
    return None
```

Penerapan:
- `admin_ui.suspend_partner` dan `admin_ui.reject_partner` → ganti `if not reason`
  dengan helper; render ulang halaman dengan pesan error tersebut.
- `admin_api` (reject dan aksi suspend/appeal terkait) → sama; jawab
  `error_response(...)` dengan kode `VALIDATION_ERROR` dan pesan di atas,
  mengikuti kontrak error seragam T22/T23.
- Terapkan juga pada alasan banding ditolak bila ada field serupa, supaya konsisten
  untuk semua alasan yang sampai ke partner.

### Frontend (Trimeldawani)

- Textarea alasan penangguhan/penolakan: `minlength="10" maxlength="500"`, wajib
  mengandung huruf/angka.
- Validasi saat tombol aksi ditekan; pesan error sama persis dengan backend dan
  tampil di tempat field berada (pola retro T39).
- Tampilkan counter karakter pada textarea.

## 5. Test yang wajib ditambahkan (QA eksekusi setelah fix)

| # | Kasus | Expected |
|---|---|---|
| 1 | `@#` | Ditolak, 422/VALIDATION_ERROR, status partner tidak berubah |
| 2 | `!!!!!` / `-----` | Ditolak |
| 3 | `   ` (spasi saja) | Ditolak (regresi: sudah benar, tetap benar) |
| 4 | `a` (1 karakter) | Ditolak (< 10) |
| 5 | `"x"` × 600 | Ditolak (> 500) |
| 6 | Alasan valid ≥ 10 karakter | Lulus; log & email memuat alasan persis seperti input setelah trim |
| 7 | Reject UI dengan simbol murni | Ditolak; alasan penolakan tidak tersimpan |
| 8 | Reject API dengan simbol murni | `VALIDATION_ERROR`, status tidak berubah |

### Data existing (retro-fit)

Jalankan query identifikasi (bukan auto-fix) pada `partner_status_logs`,
`alasan_penangguhan`, dan `alasan_penolakan` untuk menemukan entri tanpa
huruf/angka, lalu serahkan daftarnya ke admin untuk koreksi manual. QA hanya
meminta laporan hasil query, bukan pengubahan data.

## 6. Kriteria QA untuk menutup BUG-006

1. Seluruh 8 test di atas lulus di CI.
2. Pesan error backend == pesan error frontend (persis).
3. Smoke test manual: tangguhkan dengan `@#` → gagal dengan pesan benar;
   alasan valid → sukses dan email memuat alasan benar.
4. Regresi penuh `manage.py test partners` tetap hijau.
5. Status di defect log naik menjadi **Verified** setelah retest.

— QA Modul 3 (Athaillah)
## 7. Catatan perbaikan backend (Hari) — 14 Desember 2026

Sudah di prod lewat PR #49. Mohon dites ulang.

- ✅ Helper `alasan_error()` di `partners/validators.py`: 10–500 karakter dan wajib ada huruf/angka.
- ✅ API tolak pendaftaran (`alasan_penolakan`), tangguhkan (`alasan_penangguhan`), dan tolak banding (`alasan`) memakai helper itu. Kalau tidak lolos: 422 `VALIDATION_ERROR`, status partner tidak berubah.
- ✅ Pesan error sama persis dengan usulan QA: "Alasan wajib diisi dengan keterangan yang jelas (minimal 10 karakter dan mengandung huruf/angka, maksimal 500 karakter)."
- ✅ Alasan kosong tetap memakai pesan AC yang lama.
- ✅ Test di `partners/tests_validasi_qa.py` mencakup kasus 1–6 dan 8 dari tabel bagian 5, ditambah tolak banding. Regresi penuh `manage.py test partners` hijau.
- ⬜ Kasus 7 (reject lewat UI) dan validasi di textarea: bagian FE (`admin_ui.py` di `feature/partners`, Trimeldawani). FE bisa langsung memakai `alasan_error()`.
- ⬜ Query data lama yang alasannya simbol saja: belum dijalankan.
