# Araya Business Hub - Modul 3: Manajemen Partner

Repositori Modul 3 (Manajemen Partner) Araya Business Hub. Modul ini menjadi sumber data partner: pendaftaran mandiri pelaku usaha, verifikasi identitas, pembuatan akun login partner di Modul 1, penangguhan dan banding, laporan pembeli, serta data partner terverifikasi untuk modul lain.

* **Production**: [araya-business-hub-m3.vercel.app](https://araya-business-hub-m3.vercel.app)
* **Dokumentasi API (Scalar)**: [araya-m3-api-docs.vercel.app](https://araya-m3-api-docs.vercel.app)
* **Kelompok**: A3 · Sprint 2: 7 Desember 2026 – 9 Januari 2027

---

## 1. Status Pengerjaan

| Bagian | Task | Status |
| :--- | :--- | :--- |
| Pendaftaran partner (M3-US1) dan cek status lewat API email usaha (M3-US3) | Sprint 1, T37 | Jalan di production |
| Pengamanan katalog publik K-06 (hanya field publik, hanya partner terverifikasi) | T37 | Jalan di production |
| Login lewat Modul 1 dan hak akses admin M3 | T21 | Jalan di production |
| Verifikasi pendaftaran: daftar, setujui, tolak, akun login partner di Modul 1 | T22 | Jalan di production |
| Penangguhan, banding, laporan pembeli, aktifkan kembali, email | T23 | Jalan di production |
| Respons gagal seragam (JSON) untuk semua endpoint | - | Jalan di production |
| Event ke Modul 5, status partner untuk `guard.js` di Modul 4, ringkasan K-03 untuk Modul 2 | T24 | Belum dikerjakan |
| Halaman admin (verifikasi, kelola partner) dan halaman lapor dan banding | Frontend Sprint 2 | Belum dibuat |

Yang masih menunggu modul lain:
* **Role admin M3 dari Modul 1.** Selama belum ada, env `M3_ADMIN_ROLE` kosong dan belum ada pengguna yang dianggap admin M3.
* **Nilai `X-Service-Key` dari Modul 1** untuk membuat akun partner (env `M3_SERVICE_KEY`).
* **Kesepakatan dengan Modul 5** tentang penerimaan event (T24).

---

## 2. Roadmap & Ruang Lingkup per Sprint

### [SPRINT 1] Pendaftaran & Status Pendaftaran
* **M3-US1 (Pendaftaran Partner)**: Calon partner mendaftar sendiri. Isinya data usaha, foto KTP dan swafoto memegang KTP, NIK 16 digit, serta email dan password akun. Status awal `pending`. Nomor partner adalah `id` (angka); kode `PRT-...` sudah dihapus.
* **M3-US3 (Status Pendaftaran)**: Partner mengecek status pendaftaran (`pending`, `terverifikasi`, atau `ditolak` beserta alasannya) memakai email usaha.
* **Katalog partner untuk Modul 5 (Kontrak K-06)**: Daftar dan detail partner `terverifikasi`, hanya field publik.

### [SPRINT 2] Verifikasi, Akun Login, Penangguhan & Banding
* **M3-US2 (Verifikasi Pendaftaran)**: Admin M3 menyetujui atau menolak pendaftaran. Alasan penolakan wajib. Saat disetujui, M3 membuat akun login partner di Modul 1.
* **M3-US4 (Penangguhan, Laporan Pembeli, Banding & Pengaktifan Kembali)**: Admin menangguhkan partner dengan alasan wajib. Bahan pertimbangannya bisa datang dari laporan pembeli lewat ikon bendera di katalog Modul 5. Partner mengajukan banding, lalu admin mengaktifkan kembali atau menolak banding.
* **Integrasi Modul 1 (User & Auth)**:
  * Admin dan partner login di Modul 1. Modul 3 mengecek token lewat `GET /api/m1/v1/me` dan mengenali admin dari role admin M3.
  * Saat partner disetujui, Modul 3 membuat akun partner lewat `POST /api/m1/v1/users` dengan header `X-Service-Key` milik M3 (API Contract Integrasi M3 ke M1).
  * Permission mengikuti **Kontrak Standar Penulisan Slug Hak Akses (RBAC) Modul 1 v1.1**: format `partner.entitas.aksi`, misalnya `partner.registration.approve` dan `partner.vendor.suspend`.
* **Modul 4 (Penjualan & Produk)**: Modul 4 hanya memasang script `guard.js` milik Modul 3. Partner yang ditangguhkan melihat layar penangguhan di halaman Modul 4.
* **Modul 5 (Katalog)**: Menerima event status partner, dan memasang ikon bendera di setiap toko berupa link ke halaman lapor Modul 3.
* **Modul 2 (Dashboard Eksekutif)**: Jumlah partner per status (K-03) untuk dashboard pimpinan.

---

## 3. Tabel User Story & Acceptance Criteria Resmi

| Sprint | Kode US | User Story | Acceptance Criteria (Lengkap) |
| :--- | :--- | :--- | :--- |
| **[SPRINT 1]** | **M3-US1** | Sebagai Partner, saya ingin mendaftar ke platform, supaya bisa memasarkan produk/jasa saya. | 1. Given Partner mengisi form pendaftaran lengkap, When Partner mengirim form, Then status pendaftaran menjadi “Menunggu Persetujuan”.<br/>2. Given Partner mengisi form pendaftaran tidak lengkap, When Partner mengirim form, Then sistem menolak pendaftaran dan menampilkan field yang kurang.<br/>*Tambahan (sudah ada di Dokumen Teknis):*<br/>3. Given Partner mengisi password dan konfirmasi password yang berbeda pada tahap Akun, When Partner menekan tombol Lanjutkan, Then sistem menolak proses dan menampilkan pesan bahwa konfirmasi password tidak sesuai.<br/>4. Given Partner memasukkan email dengan format tidak valid, When Partner menekan tombol Lanjutkan pada tahap Akun, Then sistem menolak proses dan menampilkan pesan bahwa format email tidak valid.<br/>5. Given Partner memasukkan email yang sudah terdaftar pada sistem, When Partner menekan tombol Lanjutkan, Then sistem menolak proses dan menampilkan notifikasi bahwa email sudah digunakan. |
| **[SPRINT 1]** | **M3-US3** | Sebagai Partner, saya ingin melihat status pendaftaran saya, supaya tahu perkembangan verifikasi. | 1. Given Partner telah mengirimkan formulir pendaftaran, When Partner membuka fitur Cek Status Pendaftaran, memasukkan Email Usaha, dan menekan tombol Cek Status, Then sistem menampilkan status terkini pendaftaran (Menunggu Persetujuan, Terverifikasi, atau Ditolak) sesuai data pendaftaran.<br/>2. Given pendaftaran Partner ditolak, When Partner melakukan pengecekan status menggunakan Email Usaha dan membuka halaman status, Then sistem menampilkan alasan penolakan.<br/>*Tambahan (sudah ada di Dokumen Teknis):*<br/>3. Given Partner berada pada halaman status Ditolak, When menekan tombol Coba Mendaftar Kembali, Then sistem mengarahkan Partner ke halaman pendaftaran.<br/>4. Given Partner berada pada halaman status Terverifikasi, When menekan tombol Login ke Akun, Then sistem mengarahkan Partner ke halaman login akun Partner.<br/>5. Given Partner memasukkan Email Usaha yang tidak terdaftar pada data pendaftaran, When Partner menekan tombol Cek Status, Then sistem menampilkan notifikasi bahwa data pendaftaran tidak ditemukan dan tetap berada pada halaman Cek Status Pendaftaran.<br/>6. Given Partner tidak mengisi Email Usaha, When Partner menekan tombol Cek Status, Then sistem menampilkan pesan bahwa Email Usaha wajib diisi dan tetap berada pada halaman Cek Status Pendaftaran. |
| **[SPRINT 2]** | **M3-US2** | Sebagai Administrator, saya ingin memverifikasi (menyetujui/menolak) pendaftaran Partner, supaya hanya partner terverifikasi yang tampil di platform. | 1. Given status pending, When admin setujui, Then status “terverifikasi” & tampil di platform<br/>2. Given status pending, When admin tolak, Then status “ditolak” + alasan tercatat<br/>*Tambahan Sprint 2:*<br/>3. Given terdapat pendaftaran Partner, When Admin membuka halaman Verifikasi Partner, Then sistem menampilkan daftar pendaftaran beserta status dan berkas pendaftarannya.<br/>4. Given Admin menyetujui pendaftaran Partner, When status berubah menjadi “terverifikasi”, Then sistem membuatkan akun login untuk Partner.<br/>5. Given Admin tidak mengisi alasan penolakan, When Admin menekan tombol Tolak, Then sistem menolak proses dan menampilkan pesan bahwa alasan penolakan wajib diisi. |
| **[SPRINT 2]** | **M3-US4** | Sebagai Administrator, saya ingin menangguhkan dan mengaktifkan kembali Partner, supaya partner bermasalah tidak tampil di platform. | 1. Given partner terverifikasi, When admin tangguhkan + isi alasan, Then partner tidak tampil di platform & alasan tercatat<br/>2. Given partner ditangguhkan, When admin aktifkan kembali, Then partner kembali tampil di platform<br/>*Tambahan Sprint 2:*<br/>3. Given terdapat Partner terverifikasi atau ditangguhkan, When Admin membuka halaman Kelola Partner, Then sistem menampilkan daftar Partner beserta status, banding, dan laporan pembeli yang masuk.<br/>4. Given Partner ditangguhkan, When Partner mengisi penjelasan banding dan menekan tombol Kirim Banding, Then sistem mencatat banding dengan status “menunggu” dan memberi tahu Admin.<br/>5. Given Partner ditangguhkan dan belum mengajukan banding, When Admin menekan tombol Aktifkan Kembali, Then sistem menolak proses dan menampilkan pesan bahwa Partner belum mengajukan banding.<br/>6. Given terdapat banding yang menunggu, When Admin menolak banding dan mengisi alasan, Then status Partner tetap “ditangguhkan” dan Partner menerima alasan penolakan banding.<br/>7. Given Admin tidak mengisi alasan penangguhan atau alasan penolakan banding, When Admin menekan tombol konfirmasi, Then sistem menolak proses dan menampilkan pesan bahwa alasan wajib diisi. |

AC-1–2 di setiap story berasal dari studi kasus. AC M3-US1 dan M3-US3 mengikuti Dokumen Teknis terbaru (validasi di tahap Akun dan cek status pakai Email Usaha). AC-3 dan seterusnya di M3-US2 dan M3-US4 adalah tambahan Sprint 2.

---

## 4. Arsitektur Komunikasi Antarmodul

Garis putus-putus belum dikerjakan (T24).

```mermaid
flowchart LR
    Calon["Calon partner<br/>(tanpa login)"]
    Pembeli["Pembeli di katalog M5<br/>(tanpa login)"]
    Admin["Admin M3<br/>(login di M1)"]
    Partner["Partner<br/>(login di M1)"]

    subgraph M3["Modul 3 · Manajemen Partner (Django di Vercel)"]
        API["API /api/m3/v1"]
        DB[("Supabase Postgres<br/>partners, status log, banding,<br/>laporan, antrean event")]
        Files[("Supabase Storage<br/>berkas KTP dan swafoto (privat)")]
        Mail["Email SMTP"]
    end

    M1["Modul 1<br/>User & Auth"]
    M2["Modul 2<br/>Dashboard"]
    M4["Modul 4<br/>Penjualan"]
    M5["Modul 5<br/>Katalog"]

    Calon -->|"daftar, cek status"| API
    Pembeli -->|"lapor toko (ikon bendera)"| API
    Admin -->|"verifikasi, tangguhkan, kelola banding<br/>(Bearer token M1)"| API
    Partner -->|"ajukan banding<br/>(link email atau login)"| API
    Partner -->|"buka halaman partner"| M4

    API -->|"GET /me: cek token"| M1
    API -->|"POST /users + X-Service-Key:<br/>akun partner saat disetujui"| M1
    M5 -->|"K-06: katalog partner terverifikasi"| API

    API -.->|"event partner.approved,<br/>suspended, activated"| M5
    M2 -.->|"K-03: dashboard-summary"| API
    M4 -.->|"guard.js: GET /partners/me/status"| API

    API --- DB
    API --- Files
    API -->|"penangguhan, banding,<br/>aktif kembali"| Mail
```

### Rincian Keterkaitan Antarmodul

#### 1. Modul 1 (User & Autentikasi)
* **Pendaftar belum punya akun.** Selama `pending`, email dan password pendaftar disimpan di M3. Password disimpan terenkripsi (Fernet, kunci `M3_PASSWORD_KEY`), bukan hash, karena M1 meminta password asli saat membuat akun.
* **Akun dibuat saat disetujui.** Server M3 memanggil `POST /api/m1/v1/users` dengan header `X-Service-Key` (env `M3_SERVICE_KEY`). Isinya `partner_id` (`id` partner M3), `name`, `email`, `password`, `role: "partner"`, dan `unit_usaha_id`, tanpa `division`. Kunci M3 hanya bisa membuat akun role partner.
  * 201: `id` akun M1 disimpan ke `m1_user_id`, password terenkripsi dihapus.
  * 409 `EMAIL_DUPLICATE`: akun kemungkinan sudah dibuat sebelumnya; M3 mencoba menautkannya.
  * 401, 400/422, timeout, atau 500: status tetap `terverifikasi`, partner ditandai "menunggu akun M1", dan admin bisa menekan Coba Lagi.
* **Login.** M3 tidak punya halaman login. Token dari M1 dikirim lewat `Authorization: Bearer <token>`. M3 mengecek token ke `GET /api/m1/v1/me` (hasil disimpan 5 menit) dan mengenali admin dari `role` yang sama dengan env `M3_ADMIN_ROLE`.
* **Permission (Kontrak Slug RBAC Modul 1 v1.1)**: `partner.vendor.view`, `partner.registration.approve`, `partner.registration.reject`, `partner.vendor.suspend`, `partner.vendor.activate`, `partner.appeal.view`, `partner.appeal.reject`, `partner.appeal.submit`, `partner.report.view`, `partner.report.reject`.
* **Penangguhan tidak mengubah akun M1.** Partner yang ditangguhkan tetap bisa login.

#### 2. Modul 2 (Dashboard Eksekutif)
* **K-03 (T24, belum dikerjakan)**: Modul 2 memanggil `GET /api/m3/v1/dashboard-summary?from&to&unit_usaha_id` untuk jumlah partner per status. Isinya hanya angka.
* Pilihan unit usaha dari Modul 2 belum dipasang di form pendaftaran. Kategori usaha saat ini `Produk` atau `Jasa`.

#### 3. Modul 4 (Penjualan, Produk & Jasa)
* **Layar penangguhan dari `guard.js` (T24, belum dikerjakan)**: Modul 4 hanya memasang satu baris `<script src="/m3/static/partners/guard.js" defer></script>` di layout halaman partner. Script itu memanggil `GET /api/m3/v1/partners/me/status` dengan token login partner. Kalau partner `ditangguhkan`, halaman Modul 4 ditutup layar penangguhan berisi alasan dan tombol Ajukan Banding.

#### 4. Modul 5 (Katalog Publik)
* **K-06**: Modul 5 mengambil `GET /api/m3/v1/partners` (filter `q`, `unit_usaha_id`, `category`, `page`, `per_page`) dan `GET /api/m3/v1/partners/{id}`. Hanya partner `terverifikasi` dan hanya field publik berbahasa Inggris. NIK, tanggal lahir, dan berkas KTP tidak pernah dikirim.
* **Ikon bendera**: Di setiap toko, Modul 5 memasang link ke halaman lapor Modul 3 (`/m3/lapor/{id}`, `id` dari K-06).
* **Event (T24, belum dikerjakan)**: `partner.approved`, `partner.suspended`, dan `partner.activated` dikirim ke `POST /api/m5/v1/events` dengan header `X-Service-Key` untuk menampilkan atau menyembunyikan toko.

---

## 5. Diagram Alur

### 5.1 Pendaftaran dan cek status (Sprint 1)

```mermaid
sequenceDiagram
    actor C as Calon partner
    participant M3 as Modul 3
    participant S as Supabase Storage
    participant M5 as Modul 5

    C->>M3: POST /partners (data usaha, KTP, swafoto, email, password)
    M3->>M3: validasi (email dan NIK belum terdaftar, password sesuai aturan M1)
    M3->>S: simpan berkas di bucket privat
    M3-->>C: 201, status pending
    C->>M3: GET /registrations?email=email usaha
    M3-->>C: 200 status, tanggal, alasan penolakan (kalau ada)
    M5->>M3: GET /partners (K-06)
    M3-->>M5: hanya partner terverifikasi, field publik
```

### 5.2 Verifikasi dan akun login partner (T21, T22)

```mermaid
sequenceDiagram
    actor A as Admin M3
    participant M1 as Modul 1
    participant M3 as Modul 3

    A->>M1: login
    M1-->>A: token
    A->>M3: GET /admin/partners (Bearer token)
    M3->>M1: GET /me (disimpan 5 menit)
    M1-->>M3: user_id, role
    M3-->>A: daftar partner + link berkas sementara
    A->>M3: POST /admin/partners/{id}/approve
    M3->>M3: pending → terverifikasi, catat admin di log
    M3->>M1: POST /users + X-Service-Key (role partner, partner_id)
    alt 201 akun dibuat
        M1-->>M3: id akun
        M3->>M3: simpan m1_user_id, hapus password terenkripsi
    else 409 EMAIL_DUPLICATE
        M3->>M1: cari akun lewat partner_id lalu tautkan
    else gagal (401, 422, timeout, 500)
        M3->>M3: tandai "menunggu akun M1"
        Note over A,M3: admin menekan Coba Lagi (POST .../m1-account)
    end
    M3-->>A: 200 + hasil pembuatan akun
```

### 5.3 Laporan pembeli, penangguhan, banding, dan aktifkan kembali (T23)

```mermaid
sequenceDiagram
    actor B as Pembeli
    actor A as Admin M3
    actor P as Partner
    participant M3 as Modul 3
    participant E as Email

    B->>M3: POST /partners/{id}/reports (kategori)
    M3-->>B: 201 (sekali sehari per perangkat per toko)
    A->>M3: GET /admin/partners (laporan_baru, banding_menunggu)
    A->>M3: POST /admin/partners/{id}/suspend (alasan wajib)
    M3->>M3: terverifikasi → ditangguhkan, laporan baru → ditindaklanjuti
    M3->>E: email penangguhan + link banding bertoken
    P->>M3: GET /appeals/form?token=... (atau Bearer login partner)
    P->>M3: POST /appeals (isi banding)
    M3->>E: kabar "banding baru" ke admin
    alt banding diterima
        A->>M3: POST /admin/partners/{id}/activate
        M3->>M3: banding diterima, ditangguhkan → terverifikasi
        M3->>E: email aktif kembali
    else banding ditolak
        A->>M3: POST /admin/appeals/{id}/reject (alasan wajib)
        M3->>E: email alasan penolakan, partner boleh banding lagi
    end
```

---

## 6. Siklus Status Partner

```mermaid
stateDiagram-v2
    [*] --> pending: daftar
    pending --> terverifikasi: approve (akun M1 dibuat)
    pending --> ditolak: reject (alasan wajib)
    terverifikasi --> ditangguhkan: suspend (alasan wajib)
    ditangguhkan --> terverifikasi: activate (wajib ada banding menunggu)
```

| Status | Akun Modul 1 | Katalog Modul 5 | Halaman Modul 4 | Catatan |
| :--- | :--- | :--- | :--- | :--- |
| **`pending`** | Belum dibuat | Tidak tampil | - | Menunggu verifikasi admin. |
| **`terverifikasi`** | Dibuat saat disetujui (atau "menunggu akun M1") | Tampil | Normal | Password terenkripsi dihapus setelah akun dibuat. |
| **`ditolak`** | Tidak dibuat | Tidak tampil | - | Alasan penolakan tampil di cek status. Password dihapus. |
| **`ditangguhkan`** | Tetap aktif, masih bisa login | Disembunyikan (event T24) | Ditutup layar penangguhan (`guard.js`, T24) | Hanya bisa diaktifkan kembali kalau ada banding yang menunggu. |

---

## 7. Ringkasan Endpoint API

Prefix: `/api/m3/v1`. Semua path diterima dengan atau tanpa garis miring akhir. Rincian lengkap ada di [Scalar](https://araya-m3-api-docs.vercel.app).

| Method | Endpoint | Akses | Keterangan | Status |
| :--- | :--- | :--- | :--- | :--- |
| `POST` | `/partners` | Publik | Pendaftaran partner (M3-US1). 409 `EMAIL_DUPLICATE` / `NIK_DUPLICATE`, 422 isian tidak valid. | Jalan |
| `GET` | `/partners` | Publik (M5) | Katalog K-06: hanya `terverifikasi`, field publik, paginasi. | Jalan |
| `GET` | `/partners/{id}` | Publik (M5) | Detail K-06. Partner yang tidak `terverifikasi` dijawab 404. | Jalan |
| `GET` | `/registrations?email=` | Publik | Cek status pendaftaran pakai email usaha (M3-US3). | Jalan |
| `GET` | `/admin/partners` | Admin M3 | Daftar partner dengan filter `status`, `q`, `unit_usaha_id`, paginasi, `banding_menunggu`, `laporan_baru`. | Jalan |
| `POST` | `/admin/partners/{id}/approve` | Admin M3 | `pending` → `terverifikasi`, lalu buat akun di M1. | Jalan |
| `POST` | `/admin/partners/{id}/reject` | Admin M3 | `pending` → `ditolak`, alasan wajib. | Jalan |
| `POST` | `/admin/partners/{id}/m1-account` | Admin M3 | Coba Lagi membuat akun M1. | Jalan |
| `POST` | `/admin/partners/{id}/suspend` | Admin M3 | `terverifikasi` → `ditangguhkan`, alasan wajib, email + link banding. | Jalan |
| `POST` | `/admin/partners/{id}/activate` | Admin M3 | `ditangguhkan` → `terverifikasi`, hanya kalau ada banding menunggu. | Jalan |
| `POST` | `/admin/partners/{id}/emails` | Admin M3 | Kirim ulang email penangguhan. | Jalan |
| `GET` | `/appeals/form` | Partner (link email atau login) | Data halaman banding. | Jalan |
| `POST` | `/appeals` | Partner (link email atau login) | Ajukan banding. 409 `APPEAL_PENDING` kalau masih ada yang menunggu. | Jalan |
| `GET` | `/admin/appeals` | Admin M3 | Daftar banding. | Jalan |
| `POST` | `/admin/appeals/{id}/reject` | Admin M3 | Tolak banding, alasan wajib. | Jalan |
| `POST` | `/partners/{id}/reports` | Publik | Laporan pembeli. 409 `REPORT_DUPLICATE`, 429 terlalu banyak laporan. | Jalan |
| `GET` | `/admin/reports` | Admin M3 | Daftar laporan pembeli. | Jalan |
| `POST` | `/admin/partners/{id}/reports/reject` | Admin M3 | Abaikan laporan baru satu partner. | Jalan |
| `GET` | `/partners/me/status` | Partner | Status untuk `guard.js` di Modul 4. | T24 |
| `GET` | `/dashboard-summary` | M2 (Bearer atau `X-Service-Key`) | K-03 jumlah partner per status. | T24 |

### Format respons

Berhasil: `{"success": true, "data": ..., "meta": ...}`. Gagal: `{"success": false, "error": {"code": "...", "message": "...", "fields": {...}}}`. `error.message` berbahasa Indonesia dan bisa langsung ditampilkan ke pengguna; `error.fields` hanya ada di 422.

| HTTP | `error.code` | Kapan |
| :--- | :--- | :--- |
| 400 | `BAD_REQUEST` | Body bukan JSON yang valid, atau filter tidak valid |
| 401 | `UNAUTHENTICATED` | Token tidak ada atau tidak valid, atau link banding tidak berlaku |
| 403 | `FORBIDDEN` | Login sah tetapi bukan admin M3 (atau bukan partner) |
| 404 | `NOT_FOUND` | Data tidak ada, atau alamat API salah |
| 405 | `METHOD_NOT_ALLOWED` | Metode HTTP salah |
| 409 | `EMAIL_DUPLICATE`, `NIK_DUPLICATE`, `INVALID_STATUS_TRANSITION`, `APPEAL_PENDING`, `REPORT_DUPLICATE` | Data bentrok atau status tidak sesuai |
| 415 | `UNSUPPORTED_MEDIA_TYPE` | `Content-Type` bukan JSON atau form |
| 422 | `VALIDATION_ERROR`, `EMAIL_INVALID` | Isian wajib kosong atau formatnya salah |
| 429 | `TOO_MANY_REQUESTS` | Terlalu banyak laporan dari satu jaringan |
| 500 | `INTERNAL_ERROR` | Error tak terduga (tanpa detail teknis) |
| 502 | `M1_ACCOUNT_FAILED`, `EMAIL_FAILED` | Modul 1 atau server email gagal |
| 503 | `M1_UNAVAILABLE` | Modul 1 tidak bisa dihubungi saat mengecek token |

---

## 8. Rute Halaman Web

| Rute | Pengguna | Keterangan | Status |
| :--- | :--- | :--- | :--- |
| `/` | Umum | Halaman utama | Jalan |
| `/pendaftaran-partner/` | Calon partner | Form pendaftaran bertahap (stepper) dengan unggah KTP dan swafoto | Jalan |
| `/pendaftaran-partner/status/` | Calon partner | Status pendaftaran dari sesi browser setelah mendaftar. Cek status pakai email usaha baru tersedia di API (`GET /registrations`) | Jalan |
| `/toko-saya/` | Partner | Status pendaftaran milik pengguna yang sedang login (session Django) | Jalan |
| `/m3/verifikasi` | Admin M3 | Verifikasi pendaftaran (M3-US2) | Belum dibuat |
| `/m3/kelola-partner` | Admin M3 | Tangguhkan, banding, laporan pembeli, aktifkan kembali (M3-US4) | Belum dibuat |
| `/m3/lapor/{id}` | Pembeli | Halaman lapor toko dari ikon bendera di Modul 5 | Belum dibuat |
| `/m3/banding` | Partner ditangguhkan | Form banding dari link email atau layar penangguhan di Modul 4 | Belum dibuat |

Awalan `/m3` dipakai saat M3 dibuka lewat portal satu website Modul 1 (env `M3_BASE_PATH=/m3`). Selama portal belum aktif, halaman dibuka langsung di domain M3 tanpa awalan.

---

## 9. Menjalankan, Konfigurasi & Deployment

### Lokal
```bash
git clone -b test https://github.com/AsfiCorp/PPL_A_KEL2_M3.git
cd PPL_A_KEL2_M3
./setup.sh                                  # venv, dependensi, migrasi
./run_test.sh                               # automated test
./venv/bin/python manage.py runserver       # http://127.0.0.1:8000
```
Tanpa `DATABASE_URL`, aplikasi memakai SQLite lokal. Env bisa ditaruh di file `.env` (tidak di-commit).

### Environment variable

Nilai rahasia hanya diisi di Vercel, tidak pernah di repo atau dokumen.

| Env | Untuk |
| :--- | :--- |
| `DATABASE_URL`, `SECRET_KEY` | Database Supabase dan kunci Django |
| `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, `SIGNED_URL_SECONDS` | Berkas KTP dan swafoto di bucket privat, link sementara untuk admin |
| `M1_BASE_URL` | Alamat Modul 1 (bawaan `https://ppl-m1-be.vercel.app`) |
| `M3_ADMIN_ROLE` | Kode role admin M3 di Modul 1. Kosong = belum ada admin |
| `M3_SERVICE_KEY` | `X-Service-Key` dari Modul 1 untuk membuat akun partner |
| `M3_PASSWORD_KEY` | Kunci Fernet untuk password pendaftar sampai akun M1 dibuat |
| `M3_PARTNER_ROLE`, `M3_PARTNER_DIVISION` | Role akun partner di M1 (bawaan `partner`, tanpa division) |
| `M3_BASE_PATH`, `CSRF_TRUSTED_ORIGINS` | Awalan `/m3` dan domain portal Modul 1 |
| `EMAIL_HOST`, `EMAIL_PORT`, `EMAIL_HOST_USER`, `EMAIL_HOST_PASSWORD`, `EMAIL_USE_TLS`, `DEFAULT_FROM_EMAIL` | SMTP. Tanpa `EMAIL_HOST`, email hanya dicetak ke log |
| `M3_ADMIN_EMAIL` | Penerima kabar "banding baru" |
| `M3_REPORT_LIMIT_PER_HOUR` | Batas laporan pembeli per jaringan per jam (bawaan 10) |

### Database production

Skema Supabase production diubah lewat file SQL di folder `supabase/` yang dijalankan di SQL Editor, bukan lewat `manage.py migrate`:

| File | Isi | Status |
| :--- | :--- | :--- |
| `sprint2_tahap1_tambah.sql` | Kolom akun M1, status baru, tabel banding dan antrean event | Sudah dijalankan |
| `sprint2_tahap2_saat_deploy.sql` | Hapus kolom lama (kode PRT, hash password) | Sudah dijalankan |
| `sprint2_tahap3_laporan_pembeli.sql` | Tabel laporan pembeli | Sudah dijalankan |

### Deployment

Production di Vercel (project `araya-m3`) dan dokumentasi Scalar (project `araya-m3-api-docs`) di-deploy dari branch `main` lewat Vercel CLI. Alur branch: `feature/T<n>-...` → PR ke `test` → PR ke `main`.

* **Web**: [https://araya-business-hub-m3.vercel.app](https://araya-business-hub-m3.vercel.app) (alias [araya-m3.vercel.app](https://araya-m3.vercel.app))
* **Form pendaftaran**: [/pendaftaran-partner/](https://araya-business-hub-m3.vercel.app/pendaftaran-partner/)
* **Katalog K-06**: [/api/m3/v1/partners](https://araya-business-hub-m3.vercel.app/api/m3/v1/partners)
* **Cek status (contoh)**: `https://araya-business-hub-m3.vercel.app/api/m3/v1/registrations?email=<email usaha>`
* **Dokumentasi Scalar**: [https://araya-m3-api-docs.vercel.app](https://araya-m3-api-docs.vercel.app)

---

## 10. Pengujian Otomatis

```bash
./run_test.sh
# atau
./venv/bin/python manage.py test partners
```

170 test, semuanya lulus. Modul 1 selalu di-mock, jadi test tidak pernah memanggil Modul 1 asli. Test yang sama dijalankan GitHub Actions di setiap PR.

| File | Isi |
| :--- | :--- |
| `partners/tests.py`, `partners/tests_qa.py` | Pendaftaran, stepper, cek status, katalog K-06, AC Sprint 1 |
| `partners/tests_auth.py` | Login M1, hak akses admin, `X-Service-Key` |
| `partners/tests_admin.py` | Verifikasi (T22), password terenkripsi, skema Sprint 2 |
| `partners/tests_suspension.py` | Penangguhan, banding, laporan pembeli, aktifkan kembali, email (T23) |
| `partners/tests_errors.py` | Respons gagal seragam (400, 404, 405, 415, 500, NIK ganda) |
| `partners/tests_base_path.py` | Awalan `/m3` untuk portal Modul 1 |
