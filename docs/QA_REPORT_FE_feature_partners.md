# Laporan QA untuk Frontend — branch `feature/partners`

- **Diperiksa oleh:** Athailah (QA / Tester)
- **Tanggal review:** 14 Desember 2026
- **Branch yang direview:** `origin/feature/partners` @ `944eb9c` — commit *"T: 25,26,27, 38, 39"*
- **Review terhadap:** `origin/test` @ `2218b26`
- **Keputusan QA:** **PASS dengan syarat** — boleh lanjut PR, wajib merge `test` dulu, dan perbaiki bug di bawah

---

## 1. Hasil pengujian QA pada branch kamu

| Pengujian | Hasil |
|---|---|
| `manage.py check` (standalone `944eb9c`) | PASS |
| Full test standalone (150 test) | PASS, 0 gagal, 0 error |
| Merge ke `test` (tanpa konflik) | PASS |
| Full test hasil merge (187 test) | PASS, 0 gagal, 0 error |
| Migration check | PASS, `No changes detected` |
| Smoke test 8 route (`runserver`) | PASS |
| Guard halaman admin (belum login) | PASS — redirect ke `/admin-login/` |
| T38: cek status via `?email=` + pesan "tidak ditemukan" | PASS — sudah diimplementasikan dengan benar |

Yang kamu kerjakan (T25–T27, T38, T39) **sudah masuk dan lulus automated QA**. Tidak ada 500, tidak ada `TemplateDoesNotExist`, dan proteksi admin bekerja.

## 2. Bug yang ditemukan QA — WAJIB diperbaiki

### BUG-003 — Tidak ada validasi usia minimal 17 tahun — Severity: Major

**Bukti (kode branch kamu):**
- `partners/validators.py` hanya punya `validate_nik`, `validate_image_document`, `validate_strong_password`. **Tidak ada validator usia.**
- `partners/forms.py` hanya memvalidasi ukuran gambar 5 MB. Tidak ada `clean_tanggal_lahir`.
- `register_partner.html`: input `tanggal_lahir` bertipe `date` **tanpa `min`/`max`**.

**Dampak:** pendaftar yang belum 17 tahun (belum punya KTP) bisa lolos isi form.

**Yang diminta:**
1. Validasi usia di backend/form: jika `tanggal_lahir` < 17 tahun → tolak dengan pesan jelas ("Usia minimal 17 tahun sesuai syarat KTP"); blokir juga tanggal masa depan.
2. Frontend: `max` pada input date = hari ini dikurangi 17 tahun, plus cek saat tombol Lanjutkan ditekan (pola T39).

### BUG-004 — Beranda tidak punya jalur "Cek Status Pendaftaran" — Severity: Major

**Bukti:**
- `home.html` hanya berisi link **"Daftar Sekarang"**.
- Link ke cek status (`?lookup=1`) hanya muncul **di dalam halaman status sendiri** — tidak terjangkau pengunjung baru.
- Drawer profil juga tidak punya menu cek status.

**Dampak:** fitur cek status (T38) sudah bagus, tapi user tidak tahu ada di sana.

**Yang diminta:** tambahkan tombol/link **"Cek Status Pendaftaran"** di beranda (dan/atau drawer) → `/pendaftaran-partner/status/?lookup=1`.

### BUG-005 — Pendaftar pending tidak bisa lanjut dari perangkat lain — Severity: Major

**Bukti (`partners/views.py` → `register_partner`):**
- Redirect ke status "menunggu verifikasi" hanya jika ada `request.session['partner_application_id']` → **session tersimpan di 1 perangkat saja**.
- Di gadget lain, submit dengan email yang sudah pending hanya memunculkan error generik duplikat email, **bukan** pesan "Anda sudah mendaftar, silakan cek status".

**Yang diminta:**
1. Saat submit dengan email yang sudah terdaftar & status `pending` → tampilkan pesan spesifik + tombol langsung ke cek status via email (`?lookup=1`).
2. Ini sekaligus menutup celah BUG-004 untuk kasus lintas perangkat.

## 3. Syarat sebelum PR

1. **Merge/rebase `origin/test` dulu** — branch kamu sekarang 12 commit di belakang; PR tanpa ini membuat CI menguji kode lama.
2. PR **hanya ke `test`**, jangan ke `main`.
3. Perbaiki BUG-003/004/005 di branch ini (atau branch lanjutan dari `test`).
4. Kabari QA ("siap diretest") → QA menjalankan ulang gate: full test + merge check + smoke test.

## 4. Status temuan

| ID | Judul | Owner | Status |
|---|---|---|---|
| BUG-003 | Validasi usia 17+ | FE + Backend | Open |
| BUG-004 | Link cek status di beranda | FE | Open |
| BUG-005 | Pending lintas perangkat | FE (+Backend pesan) | Open |

Tidak ada bug lain yang terkonfirmasi pada review ini. Dugaan penghapusan `partners/emails.py` dan migrasi `0008`/`0009` pada diff ternyata hanya efek branch yang tertinggal — merge nyata mengamankan semuanya.

— QA Modul 3 (Athaillah)