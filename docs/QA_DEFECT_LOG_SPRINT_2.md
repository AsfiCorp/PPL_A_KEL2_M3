# QA Defect Log Sprint 2 — Athaillah

| ID | Task | Severity | Summary | Evidence/status | Owner |
|---|---|---|---|---|---|
| DEF-001 | T29/T30 | Medium | Duplicate-email wording from historical Sprint 1 required exact AC wording | Latest Sprint 2 suite passes; exact live contract needs targeted retest | Backend |
| DEF-002 | T29/T33 | Low | Documentation historically mentioned SVG while implementation uses Pillow/ImageField | Requirement alignment needs owner decision | Backend/Docs |
| BUG-003 | T25/T39 (FE) | Major | No minimum-age (17+) validation on `tanggal_lahir`; date input has no `min`/`max`; no age validator exists in `validators.py` or `forms.py` | Confirmed on `origin/feature/partners` @ `944eb9c`: `validators.py` only has `validate_nik`, `validate_image_document`, `validate_strong_password`; `forms.py` only checks image size; `register_partner.html` date input has no `min`/`max` — under-17 registrant can pass the form | FE + Backend |
| BUG-004 | T25/T38 (FE) | Major | Home page has no entry point to "Cek Status Pendaftaran"; `home.html` only links "Daftar Sekarang"; the lookup entry (`?lookup=1`) exists only inside the status page itself, unreachable by new visitors | Confirmed in `home.html`, `base.html`, `registration_status.html` on `944eb9c` | FE |
| BUG-005 | T25/T39 (FE) | Major | Pending-registrant redirect only works on the same device (`session['partner_application_id']` in `register_partner`); from another device, re-submitting a pending email yields a generic duplicate error instead of pointing to the email-based status check | Confirmed in `views.py register_partner` on `944eb9c`; T38 email lookup exists but has no visible entry point (relates to BUG-004) | FE (+Backend message) |
| BUG-006 | T23/T25/T39 | Major | Alasan penangguhan/penolakan only checked for non-empty after `.strip()`; admin can suspend/reject with pure symbols like `@#`; no min/max length, no alnum requirement. Reason flows into audit log and the suspension/rejection email to the partner | Confirmed in `admin_ui.py` (lines 256/262, 291/297) and `admin_api.py` (lines 318-320); repro: suspend with `@#` succeeds, log stores `suspension_reason = "@#"`. Fix proposal + 8 required tests in `docs/QA_REPORT_BUG006_validasi_alasan.md` | Backend + FE |
| BUG-007 | T25/K-02 (FE + M2) | Major | Dropdown **Unit Usaha** on the registration form is not filtered by the selected **Kategori Usaha** (Produk/Jasa); all active M2 units are listed, sorted by name only | Manual test 2026-12-30 on local build (`origin/test` @ `93c6495`): choosing "Jasa" still lists "Kedai Kopi …", "Kedai Roti Pagi". Code: `register_partner.html:124-129` renders every `unit_usaha_options`; no filter in `site.js`; M2 data has no Produk/Jasa attribute (see "Temuan uji manual" below) | FE M3 + M2 |
| BUG-008 | T26/T27 (FE admin) | Minor | Banner **"Menunggu akun M1. Partner sudah terverifikasi, tetapi akun loginnya belum dibuat."** and the **Coba Lagi** button are still shown for a partner whose status is **ditangguhkan** | Manual test 2026-12-30 on `/kelola-partner/<id>/` after suspension. Code: `admin_ui.py:62` sets `admin_waiting_m1` for both `verified` and `inactive`; `admin_partner_detail.html:26-33` | FE M3 |
| BUG-009 | M3-US4 (FE partner) | Major | **Partner appeal page is missing.** The suspension email links to `/banding/?token=…` (or `/m3/banding/…` on the portal), but no such page or form exists; the link returns **404**. Only the JSON API `/api/m3/v1/appeals/form` and `/api/m3/v1/appeals` exist | Manual test 2026-12-30: `GET /banding/?token=x` → 404, `GET /m3/banding/?token=x` → 404. Code: `suspension.py:41-44` (`appeal_url`), no route/template in `ui_urls.py` or `templates/partners/`; README already lists "Halaman lapor toko dan halaman banding — ⏳ Belum dibuat" | FE M3 |

## Current blockers, not confirmed defects

- T32: **sebagian selesai 30 Des 2026** — halaman admin diuji pada build Vercel dengan akun QA M1 (lihat "Hasil uji Vercel dan halaman admin"). Masih terbuka: aksi tolak/tangguhkan/setujui ujung-ke-ujung, isi email, dan alur lintas modul M4/M5.
- T33: **sebagian selesai 30 Des 2026** — halaman publik, pengalihan admin, dan CORS terbukti di Vercel lewat permintaan HTTP. Uji lewat browser (JavaScript, dialog, tampilan ponsel) belum dilakukan.
- T31/T42 external email/catalog behavior is not proven by local mocks alone.
- `feature/partners` is 12 commits behind `origin/test`. This is a process risk, not a code defect: the branch must merge/rebase `test` before the PR so CI validates the real integration state.

Defects are added only after a reproducible actual-vs-expected mismatch. Blocked is not PASS or FAIL.

## Review log — 2026-12-14

| Scope | Result | New defect |
|---|---|---|
| `origin/test` @ `2218b26` full regression (174 tests) | PASS | none |
| `origin/test` @ `2218b26` focused QA suite (127 tests) | PASS | none |
| `origin/feature/partners` @ `944eb9c` standalone (150 tests) | PASS | none |
| `origin/feature/partners` merged with `test` (187 tests) | PASS, no conflict | none |
| Route smoke test on merged tree (8 routes) | PASS, auth guard correct | none |

No reproducible actual-vs-expected mismatch was found in the automated/regression
review, so none of those runs opened a defect ID. Three functional bugs were then
found by exploratory QA and confirmed against the code: BUG-003, BUG-004, BUG-005
(see table above). Suspected deletions of `partners/emails.py` and migrations
`0008`/`0009` in the `test..feature/partners` diff were investigated and ruled
out: the branch only lacks those files because it is behind `test`, and the real
merge keeps them.
## Catatan backend (Hari) — 2026-12-14

Mohon dites ulang. ✅ = selesai di backend, ⬜ = masih menunggu FE.

| ID | Yang dilakukan backend | Cara cek ulang |
|---|---|---|
| BUG-006 | ✅ Sudah di prod (PR #49). Alasan tolak, tangguhkan, dan tolak banding wajib 10–500 karakter dan ada huruf/angka. Kalau tidak, ditolak 422. | Alasan `@#` atau `x` → 422 |
| BUG-003 | ✅ Sudah di prod (PR #49). Pendaftar minimal 17 tahun. Tanggal lahir di masa depan ditolak. | Lahir 2015 → 422 "Usia minimal 17 tahun sesuai syarat KTP." |
| DEF-001 | ✅ Sudah di prod (PR #51/#52). Email akun yang dobel sekarang sama dengan email usaha yang dobel: 409 `EMAIL_DUPLICATE` "Email sudah terdaftar." | `account_email` yang sudah ada → 409 |
| DEF-002 | ✅ Backend hanya menerima JPG/PNG, jadi SVG ditolak 422. ⬜ Sisa teks "SVG" ada di halaman daftar (FE). | Upload `.svg` → 422 |
| BUG-005 | ✅ Backend siap. `GET /api/m3/v1/registrations?email=` mengembalikan status `pending`. ⬜ Pesan "pendaftaran masih diproses" dibuat di FE. | Cek status email pending → `pending` |
| BUG-004 | ⬜ FE, tidak ada perubahan backend. | – |

## Hasil verifikasi QA terhadap catatan backend — 2026-12-14 (Athaillah)

Verifikasi dilakukan terhadap kode aktual `origin/test` @ `3562618` (bukan hanya
membaca catatan). Hasil: **semua klaim ✅ Hari terbukti benar di kode.**

| ID | Klaim Hari | Bukti yang saya periksa | Verdict QA |
|---|---|---|---|
| BUG-006 | Validasi alasan 10–500 char + alnum, tolak 422 | `validators.py:85 alasan_error()` (pesan persis usulan QA) + dipasang di `admin_api.py:38,211`; `tests_validasi_qa.py` 19 test mencakup `@#`, batas 9/10/500/501, spasi, status tetap, reject, tolak banding | ✅ **Backend Verified** — ⬜ UI (`admin_ui.py` hanya di `feature/partners`, masih `944eb9c`, tanpa `alasan_error`/`minlength`) |
| BUG-003 | Usia minimal 17, tanggal masa depan ditolak | `validators.py validate_usia_minimal` (USIA_MINIMAL=17) + `serializers.validate_tanggal_lahir`; test tepat-17, kurang-sehari, 29 Feb, masa depan | ✅ **Backend Verified** — ⬜ FE (`min`/`max` di template belum ada) |
| DEF-001 | Email akun dobel → 409 EMAIL_DUPLICATE "Email sudah terdaftar." | `serializers.py` pesan diubah ke "Email sudah terdaftar." (teks AC persis); commit `7fc2e12` (PR #51); test `test_email_akun_dobel_409` | ✅ **Verified — defect boleh ditutup** |
| DEF-002 | SVG ditolak 422 | Belum ada test/keyword SVG eksplisit; penolakan via Pillow/ImageField (indirect). Klaim masuk akal, bukti test tidak eksplisit | ✅ Indirect — saran: 1 test eksplisit upload `.svg` |
| BUG-005 | `registrations?email=` siap | `public_api.py RegistrationStatusView.get`: `?email=` validasi format → partner (termasuk `pending`) / 404 | ✅ **Backend Verified** — ⬜ FE (pesan "masih diproses" + link dari beranda) |
| BUG-004 | Tidak ada perubahan backend | Benar — tidak ada diff backend terkait | ⬜ Open di FE |

**Full regression gate `test` @ `3562618`: 233 tests, 0 failure, 0 error** (naik dari 174), `check` + migration check PASS.

Status defect setelah review 2026-12-30 (lihat "Review log" di bawah):
- **Verified & bisa ditutup:** DEF-001, BUG-004 (tautan Cek Status di beranda), NFR-01/INC-01 (K-06), DEF-002 sisa teks FE.
- **Diperbaiki QA 30 Des, menunggu review dev sebelum merge:** BUG-003 (`min`/`max` tanggal lahir), BUG-005 (notis "masih diproses" + tautan Cek Status).
- **Backend Verified, cek tampilan pesan di UI saat T33:** BUG-006.
- **Temuan baru:** OBS-01 (kinerja muat awal form, tergantung M2), OBS-02 (PR #55 konflik — skip sesuai permintaan), OBS-03 (branch T42 menyempitkan CI).


## Review log — 2026-12-30 (QA ulang kode terbaru)

Ruang lingkup: branch QA `feature/T29-rencana-uji-qa-sprint-2` setelah merge `origin/test` @ `93c6495`
(isi sama dengan `main`; CI GitHub pada `test` hijau). Pengujian dijalankan lokal; merge commit QA `8c8a8b4`.

### Gate otomatis

| Pemeriksaan | Hasil |
|---|---|
| `manage.py check` | PASS |
| `makemigrations --check --dry-run` | PASS (tidak ada migrasi tertinggal) |
| Suite resmi `partners` (15 file, tanpa `tests_nfr.py`) | **PASS — 315 test, 0 failure, 0 error** (naik dari 233 pada verifikasi 14 Des) |
| `partners/tests_nfr.py` (NFR-01/02/03 + K-06, ditulis QA) | **PASS — 11 test** |
| Regresi perbaikan QA BUG-003/BUG-005 (`tests_retro.py::PerbaikanDefectQATest`) | **PASS — 4 test** |
| Total | **330 test lulus** |

Tidak ada kegagalan yang dapat direproduksi pada suite resmi, jadi run ini tidak membuka ID defect baru.
Status defect lama diperbarui berdasarkan kode aktual (bukan hanya catatan backend):

| ID | Bukti di kode | Verdict QA |
|---|---|---|
| BUG-004 (tautan cek status di beranda) | `home.html:11` memuat tautan "Cek Status Pendaftaran" ke `registration-status?lookup=1`; `tests_retro.py::test_beranda_dan_pendaftaran_punya_tautan_cek_status` lulus | ✅ **Fixed — boleh ditutup** |
| DEF-002 (teks "SVG") | Tidak ada lagi teks "SVG" di `register_partner.html` (hanya ikon `<svg>`) | ✅ **Fixed — boleh ditutup** |
| INC-01 / NFR-01 (API publik membuka data pendaftar) | `public_api.py::PartnerPublicDetailView` hanya menjawab partner terverifikasi; lainnya 404. `PublicPartnerSerializer` tanpa NIK/tanggal lahir/berkas/alasan. 6 test K-06 lulus | ✅ **Fixed (T37) — boleh ditutup** |
| BUG-003 (usia 17+ di sisi FE) | **Diperbaiki QA 30 Des:** input `id_tanggal_lahir` kini punya `min` (tanggal ulang tahun ke-17) dan `max` (hari ini); test `test_bug003_input_tanggal_lahir_punya_batas_usia` lulus | 🟡 **Fixed by QA — menunggu review dev** |
| BUG-005 (pesan "masih diproses" lintas perangkat) | **Diperbaiki QA 30 Des:** mendaftar ulang dengan email yang masih pending menampilkan notis "masih diproses" + tautan Cek Status (tanpa session); 3 test `test_bug005_*` lulus | 🟡 **Fixed by QA — menunggu review dev** |
| BUG-006 (validasi alasan di halaman admin) | `admin_ui.py` mengirim alasan ke API admin yang memakai `alasan_error()`; tidak ada `minlength` di form | ✅ Terkunci di API; UI mengandalkan pesan 422 API — cek tampilan pesan saat T33 |

### Temuan baru (belum defect, perlu keputusan pemilik)

| ID | Jenis | Severity | Ringkasan | Bukti |
|---|---|---|---|---|
| OBS-01 | Kinerja | Low–Medium | Pemuatan **pertama** `/pendaftaran-partner/` menunggu M2 `/unit-usaha`. Terukur 2,80 dtk saat M2 lambat (nyaris batas 3 dtk); dapat mencapai ±12 dtk bila M2 tidak terjangkau dan cache kosong, karena `TIMEOUT_SECONDS = 6` × `ATTEMPTS = 2`. Setelah cache terisi: ±2 mdtk. Halaman **status** (NFR-02) tidak terpengaruh. | `m2_client.py:27-28`, smoke lokal 30 Des, log "K-02 gagal setelah 2 percobaan" |
| OBS-02 | Proses | Medium | **PR #55** (`login admin lewat M1`) **konflik** dengan `test` pada `admin_login.html`, `admin_dashboard.css`, `tests_admin_ui.py`. Tidak dapat diuji pada kondisi ter-merge sampai dikonflikkan selesai. | `git merge origin/test` pada worktree PR #55: 3 file konflik |
| OBS-03 | Proses | Medium | **Branch T42** (`537b6ae`) hanya mengubah `ci.yml` + README; **tidak berisi test**. Perubahan `ci.yml` akan **menyempitkan** CI dari `test partners` ke daftar subset. | diff `origin/test..origin/feature/T42-...` |

Usulan: OBS-01 → muat daftar unit secara asinkron atau perpendek timeout saat cache kosong; OBS-02 → minta author PR #55 rebase ke `test`;
OBS-03 → jangan merge `ci.yml` dari branch T42; gantinya commit test K-06/NFR dari `partners/tests_nfr.py` (sudah lulus) ke suite resmi.

### Cakupan test terhadap AC (untuk T30/T31)

| Task | Cakupan terbukti | Status QA |
|---|---|---|
| T30 US2 | `tests_auth` (401/403/503/service key), `tests_admin` (approve, reject 422, 409, filter, paginasi, log, akun M1, coba lagi, signed URL) | ✅ Tercakup otomatis |
| T31 US4 | `tests_suspension` (tangguhkan 422/409, email, banding, tolak banding, aktifkan kembali, laporan pembeli 404/422/409/429), `tests_events` (event M5, retry, idempoten), `tests_integration` (`partners/me/status`) | ✅ Tercakup otomatis; alur nyata M1/M4/M5 = T32 |
| T42 | `partners/tests_nfr.py` (`K06CekStatusEmailTest`, `NFR01KeamananKepemilikanDataTest`) + `tests_errors` (`registrations`) | ✅ Lulus lokal; menunggu masuk CI |
| T21–T24, T37 | 315 test resmi lulus | ✅ Backend Verified |
| T25/T26/T27/T38/T39 | Smoke lokal 30 Des: rute publik 200; rute admin tanpa login → 302 ke `/admin-login/?next=…`; 404 untuk halaman tak dikenal | ⏳ Tetap In Review sampai uji URL Vercel (T33) |

### Smoke test UI lokal 30 Des (`runserver`, tanpa login admin)

| Rute | Hasil | Catatan |
|---|---|---|
| `/` | 200 | |
| `/pendaftaran-partner/` | 200 | pemuatan pertama 2,8 dtk (OBS-01) |
| `/pendaftaran-partner/status/` dan `?lookup=1` | 200 | "Cek Status Pendaftaran" |
| `/toko-saya/` | 200 | |
| `/admin-login/` | 200 | "Masuk Administrator" (login lewat M1) |
| `/admin-dashboard/`, `/verifikasi-partner/`, `/kelola-partner/` | 302 → `/admin-login/?next=…` | guard login benar |
| `/halaman-tidak-ada/` | 404 | |

Belum diuji (butuh lingkungan bersama): aksi setujui/tolak lewat UI (menyetujui akan membuat akun M1 sungguhan), isi 4 email, URL Vercel → T32 dan T33.

## Temuan uji manual — 2026-12-30 (Athaillah)

Diuji lewat browser pada server lokal (branch QA, isi kode sama dengan `origin/test` @ `93c6495`) memakai data contoh dari `partners/qa_seed_demo.py`. Ketiga temuan dicek ke kodenya. Ditujukan kepada pemilik modul untuk diperbaiki.

### BUG-007 — Unit usaha tidak tersaring menurut Kategori Usaha (Major — FE M3 + M2)

| | |
|---|---|
| Halaman | `/pendaftaran-partner/` (langkah 1, Informasi Usaha) |
| Langkah | Buka form → pilih **Kategori Usaha** = `Jasa` → buka dropdown **Unit Usaha** |
| Hasil aktual | Semua unit dari M2 tetap tampil (terurut abjad saja): "aku bisa", "asd", "Kedai Kopi Pagi", "Kedai Kopi Senja Bandung", "Kedai Roti Pagi", "tes", … |
| Hasil yang diharapkan | Hanya unit usaha yang sesuai untuk jenis **Jasa** yang tampil; memilih **Produk** hanya menampilkan unit jenis Produk |
| Bukti kode | `partners/templates/partners/register_partner.html:124-129` menggambar seluruh `unit_usaha_options` tanpa saringan; tidak ada logika penyaringan di `partners/static/partners/site.js`; `_registration_context` di `views.py:30` meneruskan semua unit |
| Akar masalah | Data `GET /api/v1/unit-usaha` dari M2 tidak punya atribut jenis Produk/Jasa. Saat dicek 30 Des, 9 unit aktif dengan `kategori` berupa nama bebas: "Kuliner 2" (6 unit), "Jasa 2" (1), "tes 2" (2). M3 tidak punya dasar untuk menyaring |
| Usulan perbaikan | (1) **M2:** tambahkan atribut jenis unit (mis. `jenis`: `produk` / `jasa`) pada unit usaha. (2) **M3 FE:** saat Kategori Usaha dipilih, tampilkan hanya unit yang jenisnya cocok; kalau belum memilih kategori, dropdown dikosongkan/dinonaktifkan. (3) **M3 BE:** validasi `validate_unit_usaha_id` menolak unit yang jenisnya tidak cocok dengan `kategori_usaha` (422) |
| Catatan tambahan untuk M2 | Data produksi M2 masih berisi unit uji ("toko berhasil", "asd", "tes", kategori "tes 2") dan ikut tampil ke pendaftar |

### BUG-008 — Notis "Menunggu akun M1" muncul pada partner yang ditangguhkan (Minor — FE M3)

| | |
|---|---|
| Halaman | `/kelola-partner/<id>/` (detail partner, di atas kartu "Informasi usaha") |
| Prasyarat | Partner pernah disetujui, tetapi pembuatan akun M1 gagal (`m1_user_id` kosong), lalu partner **ditangguhkan** |
| Langkah | Buka detail partner → status badge "Ditangguhkan" |
| Hasil aktual | Banner **"Menunggu akun M1. Partner sudah terverifikasi, tetapi akun loginnya belum dibuat."** + tombol **Coba Lagi** tetap tampil |
| Hasil yang diharapkan | Banner tidak tampil untuk partner `ditangguhkan`, atau teksnya sesuai status (mis. "Akun login belum dibuat") tanpa menyebut "sudah terverifikasi"; tombol **Coba Lagi** tidak ditawarkan selama penangguhan |
| Bukti kode | `partners/admin_ui.py:62` → `admin_waiting_m1 = css_class in ("verified", "inactive") and not partner.m1_user_id`. Status `ditangguhkan`/`suspend` memakai kelas `inactive`, sehingga ikut terpilih. Template: `admin_partner_detail.html:26-33` |
| Risiko | `AdminPartnerM1AccountView` (`admin_api.py:466`) mengizinkan pembuatan akun untuk status `ditangguhkan`, jadi tombol **Coba Lagi** pada partner yang ditangguhkan benar-benar membuat akun login M1 |
| Usulan perbaikan | Tampilkan banner hanya untuk status `terverifikasi` (perlukan keputusan pemilik: sembunyikan untuk `ditangguhkan`, atau pertahankan tombolnya dengan teks yang sesuai status). Tambah test UI untuk kedua status |

### BUG-009 — Halaman "Ajukan Banding" untuk partner belum ada; link di email 404 (Major — FE M3)

| | |
|---|---|
| Lokasi | Link di dalam email penangguhan |
| Langkah | Admin menangguhkan partner → email berisi alasan dan link banding → buka link tersebut |
| Hasil aktual | Link menuju `/banding/?token=…` (atau `/m3/banding/…` lewat portal), halaman **tidak tersedia (404)**. Tidak ada halaman atau form bagi partner untuk mengajukan banding |
| Hasil yang diharapkan | Partner membuka link, melihat alasan penangguhan, dan dapat mengisi **isi banding** + **link bukti** lalu mengirim; muncul pesan "Banding terkirim. Mohon tunggu keputusan admin." |
| Bukti kode | `partners/suspension.py:41-44` (`appeal_url`) membangun link ke `{M3_BASE_PATH}/banding/?token=…`; tidak ada rute `/banding/` di `partners/ui_urls.py` atau `config/urls.py`, dan tidak ada templat banding di `partners/templates/partners/`. Uji lokal 30 Des: `GET /banding/?token=x` → 404, `GET /m3/banding/?token=x` → 404 |
| Yang sudah ada | Backend lengkap dan lulus uji otomatis: `GET /api/m3/v1/appeals/form` (data halaman), `POST /api/m3/v1/appeals` (kirim banding), serta peninjauan banding di halaman admin. README mencatat "Halaman lapor toko dan halaman banding — ⏳ Belum dibuat" |
| Dampak | Alur banding ujung-ke-ujung belum dapat dipakai partner: partner tidak bisa mengajukan banding, sehingga admin tidak dapat mengaktifkan kembali partner (tombol "Aktifkan kembali" aktif hanya setelah ada banding) |
| Usulan perbaikan | Buat halaman `/banding/?token=…` yang memanggil kedua API di atas (tanpa login, pakai token dari email; tampilkan pesan link tidak valid/kedaluwarsa dari API). Tambah test UI + smoke test rute |

### Ringkasan untuk pemilik modul

| ID | Severity | Yang diperbaiki | Penanggung jawab |
|---|---|---|---|
| BUG-007 | Major | Atribut jenis unit usaha (M2) + penyaringan dropdown dan validasi (M3) | **M2 + FE M3 + BE M3** |
| BUG-008 | Minor | Banner dan tombol "Menunggu akun M1" pada status ditangguhkan | **FE M3** (perlu keputusan pemilik) |
| BUG-009 | Major | Halaman form banding partner di `/banding/` | **FE M3** |

Status ketiganya: **Open — belum diperbaiki.** Belum ada perbaikan dari QA karena BUG-007 menunggu perubahan data M2, BUG-008 menunggu keputusan pemilik, dan BUG-009 berupa halaman baru.

### Hasil uji manual tanpa login — 30 Des 2026 (Athaillah)

Diuji lewat browser pada server lokal. **7 area diuji, semuanya LULUS, tidak ada bug baru.**

| No | Area | Yang dicek | Hasil |
|---|---|---|---|
| 1 | Alur pendaftaran 4 langkah | Validasi tiap langkah, langkah Tinjau, submit | **LULUS** |
| 2 | Unggah berkas | Berkas bukan gambar, ukuran di atas batas, berkas wajib | **LULUS** |
| 3 | Tombol mata password | Kedua kolom bisa dimunculkan/disembunyikan | **LULUS** |
| 4 | Notis "masih diproses" (BUG-005) | Tidak muncul untuk email ditolak dan email baru | **LULUS** |
| 5 | Cek status: validasi dan privasi | Format email, email kosong, `partner_id` orang lain tidak membuka data | **LULUS** |
| 6 | Cek status: alasan penolakan | Alasan penolakan tampil untuk partner ditolak | **LULUS** |
| 7 | Navigasi | Tautan header/drawer, keluar, toko saya, halaman 404 | **LULUS** |

Belum diuji: tampilan layar sempit (ponsel) dan navigasi keyboard.

### Gate otomatis akhir — 30 Des 2026

Dijalankan ulang setelah seluruh perubahan QA (perbaikan BUG-003/005, test NFR, test regresi) dan setelah uji manual di atas.

| Pemeriksaan | Hasil |
|---|---|
| `manage.py check` | PASS |
| `makemigrations --check --dry-run` | PASS (`No changes detected`) |
| `manage.py test partners` | **330 test lulus, 0 gagal, 0 error** |
| `manage.py test` (seluruh proyek) | **330 test lulus, 0 gagal, 0 error** |

Suite otomatis tidak menemukan kegagalan. BUG-007, BUG-008, dan BUG-009 hanya ketahuan lewat uji manual karena belum ada uji otomatis yang mencakup kasus tersebut (lihat tabel matriks).

## Hasil uji Vercel dan halaman admin — 30 Des 2026 (T32/T33)

Dijalankan QA (Athaillah) lewat permintaan HTTP langsung ke build Vercel `https://araya-business-hub-m3.vercel.app` memakai akun QA M1 modul 3 yang diberikan tim. Kredensial tidak dicatat di dokumen maupun repo. **Cara ini membuktikan respons server dan isi halaman, bukan perilaku JavaScript di browser** (lihat "Perlu uji manual browser" di bawah).

### T33 — Build Vercel

| Pemeriksaan | Hasil | Keterangan |
|---|---|---|
| Halaman publik `/`, `/pendaftaran-partner/`, `/pendaftaran-partner/status/`, `/toko-saya/`, `/admin-login/` | **LULUS** | Semua 200 |
| Halaman admin tanpa login (`/admin-dashboard/`, `/verifikasi-partner/`, `/kelola-partner/`) | **LULUS** | 302 ke `/admin-login/?next=…` |
| Halaman tidak dikenal | **LULUS** | 404, tanpa 500 |
| CORS dari asal M4 ke `/api/m3/v1/partners/me/status` | **LULUS** | Pra-permintaan OPTIONS dijawab dengan `Access-Control-Allow-Origin: https://araya-business-hub-m4.vercel.app`; respons tanpa token 401 dan tetap membawa header CORS |
| Perlindungan CSRF saat login | **LULUS** | POST tanpa header `Referer` ditolak 403 |
| `/banding/` (link di email penangguhan) | **GAGAL — BUG-009** | 404 di build Vercel, sama seperti lokal |
| `/lapor/` (halaman lapor toko untuk M5) | **BELUM TERSEDIA** | 404; README sudah menandainya "Belum dibuat" (bukan regresi) |

### T32 — Halaman admin (baca-saja)

| Pemeriksaan | Hasil | Keterangan |
|---|---|---|
| Login admin dengan `admin.m3@araya.example` | **LULUS** | 302 ke `/admin-dashboard/`; dashboard dan kedua daftar 200 |
| Password salah | **LULUS** | Tetap di halaman login, pesan "Email atau kata sandi salah." |
| Akun admin modul lain (M2, M4, M5) | **LULUS** | Ditolak, pesan "Akun ini tidak memiliki akses administrator."; dashboard tetap mengalihkan ke login |
| Daftar verifikasi partner | **LULUS** | 6 partner; pencarian tanpa cocok menampilkan 0 |
| Daftar kelola partner: filter status | **LULUS** | `Aktif` 2 partner, `Ditangguhkan` 2 partner |
| Daftar kelola partner: filter ID partner | **LULUS** | 1 partner sesuai ID |
| Daftar kelola partner: filter tak dikenal | **LULUS (catatan)** | Nilai status yang tidak dikenal diam-diam kembali ke "Semua status" (`admin_ui.py:142-143`), bukan error |
| Pencarian daftar (`q`) | **LULUS** | Tidak peka huruf besar/kecil; satu huruf tetap menyaring (5 dari 6 partner); tidak cocok menampilkan 0; spasi saja diabaikan |
| Nomor halaman tidak sah (`page=abc`, `0`, `-1`, `999`) | **LULUS** | Kembali ke halaman pertama, 200 (`admin_ui.py:184`) |
| Kelola partner: filter kategori | **LULUS** | `Produk` 4 partner, `Jasa` 0; nilai tak dikenal kembali ke semua |
| Kelola partner: urutan "Laporan baru terbanyak" | **LULUS** | Urutan daftar berubah saat `urut=laporan` |
| Kelola partner: ID partner bukan angka atau tidak ada | **LULUS** | Menampilkan 0 partner |
| Kelola partner: gabungan filter status dan kategori | **LULUS** | 2 partner |
| Daftar verifikasi: filter status lewat URL | **LULUS (catatan)** | `status=pending` menampilkan 1 partner; nilai di luar daftar (`terverifikasi`, `menunggu`) kembali ke semua. Halaman ini hanya menyediakan kotak pencarian, tanpa kotak filter status |
| Halaman detail partner (10 halaman) | **LULUS** | Semua 200; NIK tampil tersamar `•••• •••• •••• 7892` |
| Dokumen KTP dan swafoto | **LULUS** | 2 gambar per halaman lewat tautan bertanda tangan Supabase; dapat dibuka (200, `image/jpeg`), berlaku 600 detik (`storage.py:73`) |
| Tombol sesuai status | **LULUS** | Terverifikasi: "Tangguhkan". Ditangguhkan tanpa banding: "Aktifkan kembali" nonaktif. Ditangguhkan dengan banding: "Tolak banding" dan "Aktifkan kembali" aktif |
| Notis "Menunggu akun M1" pada partner ditangguhkan | **GAGAL — BUG-008** | Terkonfirmasi di Vercel pada 2 partner berstatus "Ditangguhkan": notis tampil dan tombol "Coba Lagi" aktif |

### Pengamatan (bukan defect, perlu diketahui pemilik)

| ID | Pengamatan | Penilaian QA |
|---|---|---|
| OBS-04 | NIK asli lengkap ada di atribut `data-full` pada tombol "Tampilkan NIK" di halaman detail admin, meskipun yang tampil tersamar | Sesuai desain (dipakai untuk membuka penutup NIK). Halaman hanya dapat dibuka setelah login admin, sehingga tidak bocor ke publik. Disarankan tidak dicetak di laporan otomatis/log |
| OBS-05 | Tautan dokumen bertanda tangan dapat dibuka tanpa sesi admin | Sifat tautan bertanda tangan: siapa pun yang memegang tautan dapat membuka KTP selama 10 menit. Sesuai desain; pastikan tautan tidak ikut masuk log |

### Perlu uji manual browser

Hal berikut tidak dapat dibuktikan lewat permintaan HTTP dan **belum diuji**:

1. Validasi form di browser (pesan error langsung, tombol Lanjutkan pada tiap langkah) di build Vercel.
2. Klik "Tampilkan NIK", pratinjau gambar KTP/swafoto, dan buka tautan dokumen.
3. Dialog dan pesan setelah aksi admin (tolak, tangguhkan, aktifkan kembali, kirim ulang email, tolak banding, abaikan laporan).
4. Halaman login lewat portal M1 (tombol login M1) — bergantung pada M1, di luar lingkup uji M3.
5. Tampilan layar sempit (ponsel) dan navigasi keyboard.
6. Tampilan dan isi email yang benar-benar diterima.

### Batas lingkup uji (instruksi 30 Des 2026)

Uji QA dibatasi pada pekerjaan Modul 3. QA tidak membuka situs atau mengubah data di modul lain, dan tidak menjalankan aksi M3 yang memanggil modul lain.

- **Tidak dijalankan:** menyetujui partner (membuat akun login di M1), serta menangguhkan dan mengaktifkan kembali partner (mengirim pemberitahuan ke M5).
- **Belum dijalankan:** menolak pendaftaran. Aksi ini hanya menyentuh data M3, tetapi menambah data uji ke daftar partner tim sehingga menunggu keputusan pemilik M3. BUG-006 (alasan lemah saat menolak) karena itu **belum diverifikasi di build Vercel**.
- **Di luar lingkup QA M3:** halaman login lewat portal M1, halaman partner M4, katalog M5, dan dashboard M2.
