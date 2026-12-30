# Araya Business Hub – Modul 3: Manajemen Partner

Araya Business Hub adalah platform yang menghubungkan unit usaha Araya, pelaku usaha (partner), dan pembeli dalam satu website. Platform ini dikerjakan bersama oleh lima kelompok, satu modul per kelompok.

Repositori ini berisi **Modul 3 – Manajemen Partner** (Kelompok A3). Modul ini mengurus perjalanan partner dari awal sampai akhir:

1. Pelaku usaha mendaftar sendiri.
2. Admin memeriksa identitasnya lalu menyetujui atau menolak.
3. Partner yang disetujui mendapat akun login dan tokonya tampil di katalog.
4. Kalau ada masalah, admin bisa menangguhkan partner. Partner bisa mengajukan banding.

| | Tautan |
| :--- | :--- |
| Website Modul 3 | [araya-business-hub-m3.vercel.app](https://araya-business-hub-m3.vercel.app) |
| Form pendaftaran partner | [/pendaftaran-partner/](https://araya-business-hub-m3.vercel.app/pendaftaran-partner/) |
| Dokumentasi API | [araya-m3-api-docs.vercel.app](https://araya-m3-api-docs.vercel.app) |

---

## Daftar Isi

1. [Posisi Modul 3 di Araya Business Hub](#1-posisi-modul-3-di-araya-business-hub)
2. [Pengguna dan Fitur](#2-pengguna-dan-fitur)
3. [Progres per Sprint](#3-progres-per-sprint)
4. [User Story dan Acceptance Criteria](#4-user-story-dan-acceptance-criteria)
5. [Alur Partner](#5-alur-partner)
6. [Arsitektur dan Integrasi Antarmodul](#6-arsitektur-dan-integrasi-antarmodul)
7. [Teknologi](#7-teknologi)
8. [Struktur Repositori](#8-struktur-repositori)
9. [Menjalankan Proyek](#9-menjalankan-proyek)
10. [Cara Kerja Tim](#10-cara-kerja-tim)
11. [Dokumentasi Lain](#11-dokumentasi-lain)

---

## 1. Posisi Modul 3 di Araya Business Hub

| Modul | Nama | Hubungan dengan Modul 3 |
| :--- | :--- | :--- |
| Modul 1 | User & Autentikasi | Tempat semua pengguna login. Modul 3 membuat akun login partner di sini saat pendaftaran disetujui. |
| Modul 2 | Master Unit Usaha & Dashboard Eksekutif | Menampilkan jumlah partner per status di dashboard pimpinan. |
| **Modul 3** | **Manajemen Partner** | **Sumber data partner: pendaftaran, verifikasi, penangguhan, banding.** |
| Modul 4 | Penjualan, Produk & Jasa | Tempat partner berjualan. Partner yang ditangguhkan tidak bisa memakai halaman ini. |
| Modul 5 | Katalog Publik & Etalase Web | Menampilkan toko partner yang sudah terverifikasi kepada pembeli. |

---

## 2. Pengguna dan Fitur

| Pengguna | Yang bisa dilakukan di Modul 3 |
| :--- | :--- |
| **Calon partner** | Mendaftar lewat form 4 langkah (Informasi Usaha → Penanggung Jawab → Akun → Tinjau), mengunggah foto KTP dan swafoto memegang KTP, lalu mengecek status pendaftaran. |
| **Admin M3** | Memeriksa pendaftaran beserta berkasnya, menyetujui atau menolak dengan alasan, menangguhkan partner, meninjau laporan pembeli dan banding, lalu mengaktifkan kembali partner. |
| **Partner** | Login lewat Modul 1. Kalau ditangguhkan, partner menerima email berisi alasan dan link untuk mengajukan banding. |
| **Pembeli** | Melaporkan toko bermasalah lewat link "Laporkan Toko" di footer Modul 5, tanpa perlu login. Toko dipilih di halaman lapor Modul 3. |

Aturan penting yang dijaga sistem:
* Data pribadi (NIK, tanggal lahir, foto KTP) tidak pernah dikirim ke modul lain atau ke publik. Berkas KTP disimpan di penyimpanan privat dan hanya bisa dibuka admin lewat link sementara.
* Alasan wajib diisi setiap kali admin menolak, menangguhkan, atau menolak banding.
* Setiap perubahan status dicatat beserta admin yang melakukannya.

---

## 3. Progres per Sprint

### Sprint 1 – Pendaftaran dan Status (selesai)

| Fitur | Status |
| :--- | :--- |
| Halaman utama dan form pendaftaran 4 langkah dengan unggah berkas | ✅ Jalan |
| Validasi data (email dan NIK tidak boleh ganda, aturan password Modul 1) | ✅ Jalan |
| Halaman status setelah mendaftar | ✅ Jalan |
| Katalog partner terverifikasi untuk Modul 5 (Kontrak K-06) | ✅ Jalan |

### Sprint 2 – Verifikasi, Akun Login, Penangguhan dan Banding (7 Desember 2026 – 9 Januari 2027, berjalan)

| Fitur | Status |
| :--- | :--- |
| Login lewat Modul 1 dan hak akses admin M3 | ✅ Backend jalan |
| Verifikasi pendaftaran dan pembuatan akun partner di Modul 1 | ✅ Backend jalan |
| Cek status pendaftaran memakai email usaha | ✅ Backend jalan |
| Penangguhan, laporan pembeli, banding, aktifkan kembali, dan email pemberitahuan | ✅ Backend jalan |
| Halaman admin: verifikasi dan kelola partner | ⏳ Belum dibuat |
| Halaman lapor toko dan halaman banding | ⏳ Belum dibuat |
| Status partner untuk layar penangguhan Modul 4 (`/partners/me/status`) dan ringkasan untuk dashboard Modul 2 (K-03) | ✅ Backend jalan |
| Kabar status partner ke Modul 5 (event `partner.approved`, `partner.suspended`, `partner.activated`) | ✅ Backend jalan, menunggu uji bersama Modul 5 |

Yang masih ditunggu dari modul lain:
* **Modul 1:** mendaftarkan 6 hak akses `partner.*` dan memasangnya ke role admin M3, supaya admin bisa memakai halaman admin Modul 3. Kunci layanan untuk membuat akun partner sudah aktif.
* **Modul 5:** penerima event `POST /api/m5/v1/events` aktif dan menyimpan kunci layanan M3, supaya event bisa diuji bersama.

---

## 4. User Story dan Acceptance Criteria

| Sprint | Kode US | User Story | Acceptance Criteria (Lengkap) |
| :--- | :--- | :--- | :--- |
| **[SPRINT 1]** | **M3-US1** | Sebagai Partner, saya ingin mendaftar ke platform, supaya bisa memasarkan produk/jasa saya. | 1. Given Partner mengisi form pendaftaran lengkap, When Partner mengirim form, Then status pendaftaran menjadi “Menunggu Persetujuan”.<br/>2. Given Partner mengisi form pendaftaran tidak lengkap, When Partner mengirim form, Then sistem menolak pendaftaran dan menampilkan field yang kurang.<br/>*Tambahan (sudah ada di Dokumen Teknis):*<br/>3. Given Partner mengisi password dan konfirmasi password yang berbeda pada tahap Akun, When Partner menekan tombol Lanjutkan, Then sistem menolak proses dan menampilkan pesan bahwa konfirmasi password tidak sesuai.<br/>4. Given Partner memasukkan email dengan format tidak valid, When Partner menekan tombol Lanjutkan pada tahap Akun, Then sistem menolak proses dan menampilkan pesan bahwa format email tidak valid.<br/>5. Given Partner memasukkan email yang sudah terdaftar pada sistem, When Partner menekan tombol Lanjutkan, Then sistem menolak proses dan menampilkan notifikasi bahwa email sudah digunakan. |
| **[SPRINT 1]** | **M3-US3** | Sebagai Partner, saya ingin melihat status pendaftaran saya, supaya tahu perkembangan verifikasi. | 1. Given Partner telah mengirimkan formulir pendaftaran, When Partner membuka fitur Cek Status Pendaftaran, memasukkan Email Usaha, dan menekan tombol Cek Status, Then sistem menampilkan status terkini pendaftaran (Menunggu Persetujuan, Terverifikasi, atau Ditolak) sesuai data pendaftaran.<br/>2. Given pendaftaran Partner ditolak, When Partner melakukan pengecekan status menggunakan Email Usaha dan membuka halaman status, Then sistem menampilkan alasan penolakan.<br/>*Tambahan (sudah ada di Dokumen Teknis):*<br/>3. Given Partner berada pada halaman status Ditolak, When menekan tombol Coba Mendaftar Kembali, Then sistem mengarahkan Partner ke halaman pendaftaran.<br/>4. Given Partner berada pada halaman status Terverifikasi, When menekan tombol Login ke Akun, Then sistem mengarahkan Partner ke halaman login akun Partner.<br/>5. Given Partner memasukkan Email Usaha yang tidak terdaftar pada data pendaftaran, When Partner menekan tombol Cek Status, Then sistem menampilkan notifikasi bahwa data pendaftaran tidak ditemukan dan tetap berada pada halaman Cek Status Pendaftaran.<br/>6. Given Partner tidak mengisi Email Usaha, When Partner menekan tombol Cek Status, Then sistem menampilkan pesan bahwa Email Usaha wajib diisi dan tetap berada pada halaman Cek Status Pendaftaran. |
| **[SPRINT 2]** | **M3-US2** | Sebagai Administrator, saya ingin memverifikasi (menyetujui/menolak) pendaftaran Partner, supaya hanya partner terverifikasi yang tampil di platform. | 1. Given status pending, When admin setujui, Then status “terverifikasi” & tampil di platform<br/>2. Given status pending, When admin tolak, Then status “ditolak” + alasan tercatat<br/>*Tambahan Sprint 2:*<br/>3. Given terdapat pendaftaran Partner, When Admin membuka halaman Verifikasi Partner, Then sistem menampilkan daftar pendaftaran beserta status dan berkas pendaftarannya.<br/>4. Given Admin menyetujui pendaftaran Partner, When status berubah menjadi “terverifikasi”, Then sistem membuatkan akun login untuk Partner.<br/>5. Given Admin tidak mengisi alasan penolakan, When Admin menekan tombol Tolak, Then sistem menolak proses dan menampilkan pesan bahwa alasan penolakan wajib diisi. |
| **[SPRINT 2]** | **M3-US4** | Sebagai Administrator, saya ingin menangguhkan dan mengaktifkan kembali Partner, supaya partner bermasalah tidak tampil di platform. | 1. Given partner terverifikasi, When admin tangguhkan + isi alasan, Then partner tidak tampil di platform & alasan tercatat<br/>2. Given partner ditangguhkan, When admin aktifkan kembali, Then partner kembali tampil di platform<br/>*Tambahan Sprint 2:*<br/>3. Given terdapat Partner terverifikasi atau ditangguhkan, When Admin membuka halaman Kelola Partner, Then sistem menampilkan daftar Partner beserta status, banding, dan laporan pembeli yang masuk.<br/>4. Given Partner ditangguhkan, When Partner mengisi penjelasan banding dan menekan tombol Kirim Banding, Then sistem mencatat banding dengan status “menunggu” dan memberi tahu Admin.<br/>5. Given Partner ditangguhkan dan belum mengajukan banding, When Admin menekan tombol Aktifkan Kembali, Then sistem menolak proses dan menampilkan pesan bahwa Partner belum mengajukan banding.<br/>6. Given terdapat banding yang menunggu, When Admin menolak banding dan mengisi alasan, Then status Partner tetap “ditangguhkan” dan Partner menerima alasan penolakan banding.<br/>7. Given Admin tidak mengisi alasan penangguhan atau alasan penolakan banding, When Admin menekan tombol konfirmasi, Then sistem menolak proses dan menampilkan pesan bahwa alasan wajib diisi. |

AC-1–2 di setiap story berasal dari studi kasus. AC M3-US1 dan M3-US3 mengikuti Dokumen Teknis terbaru (validasi di tahap Akun dan cek status pakai Email Usaha). AC-3 dan seterusnya di M3-US2 dan M3-US4 adalah tambahan Sprint 2.

---

## 5. Alur Partner

```mermaid
flowchart TD
    A([Calon partner mengisi form pendaftaran]) --> B[Status: pending]
    B --> C{Admin M3 memeriksa<br/>data dan berkas KTP}
    C -->|Ditolak, dengan alasan| D[Status: ditolak<br/>alasan tampil saat cek status]
    C -->|Disetujui| E[Status: terverifikasi<br/>akun login dibuat di Modul 1]
    E --> F[Toko tampil di katalog Modul 5<br/>partner berjualan di Modul 4]
    F --> G[Pembeli melaporkan toko<br/>lewat link di footer Modul 5]
    G --> H{Admin M3 menilai laporan}
    H -->|Diabaikan| F
    H -->|Ditangguhkan, dengan alasan| I[Status: ditangguhkan<br/>partner menerima email + link banding]
    I --> J[Partner mengajukan banding]
    J --> K{Admin M3 menilai banding}
    K -->|Ditolak, dengan alasan| I
    K -->|Diterima| E
```

Admin juga bisa menangguhkan partner tanpa laporan pembeli. Partner yang ditangguhkan tetap bisa login, tetapi tokonya tidak lagi muncul di data katalog. Penutupan halaman jualan di Modul 4 menyusul setelah integrasinya selesai.

| Status | Artinya | Toko di katalog |
| :--- | :--- | :--- |
| `pending` | Menunggu pemeriksaan admin | Tidak tampil |
| `terverifikasi` | Disetujui, akun login sudah dibuat | Tampil |
| `ditolak` | Tidak disetujui, alasan bisa dilihat pendaftar | Tidak tampil |
| `ditangguhkan` | Dibekukan sementara, bisa mengajukan banding | Tidak tampil |

---

## 6. Arsitektur dan Integrasi Antarmodul

```mermaid
flowchart LR
    Calon["Calon partner"]
    Pembeli["Pembeli"]
    Admin["Admin M3"]
    Partner["Partner"]

    subgraph M3["Modul 3 · Manajemen Partner"]
        Web["Website + API<br/>(Django di Vercel)"]
        DB[("Database dan<br/>penyimpanan berkas<br/>(Supabase)")]
        Mail["Email pemberitahuan"]
    end

    M1["Modul 1<br/>User & Autentikasi"]
    M2["Modul 2<br/>Dashboard Eksekutif"]
    M4["Modul 4<br/>Penjualan"]
    M5["Modul 5<br/>Katalog Publik"]

    Calon -->|daftar, cek status| Web
    Pembeli -->|lapor toko| Web
    Admin -->|verifikasi, tangguhkan,<br/>kelola banding| Web
    Partner -->|ajukan banding| Web

    Web -->|cek login,<br/>buat akun partner| M1
    M5 -->|ambil daftar partner<br/>terverifikasi| Web
    Web -.->|kabar perubahan status| M5
    M2 -.->|jumlah partner per status| Web
    M4 -.->|cek status partner| Web

    Web --- DB
    Web --> Mail
```

Garis putus-putus belum dikerjakan.

* **Login.** Modul 3 tidak punya halaman login sendiri. Admin dan partner login di Modul 1, lalu Modul 3 mengecek login tersebut ke Modul 1.
* **Akun partner.** Saat admin menyetujui pendaftaran, Modul 3 meminta Modul 1 membuat akun login partner. Kalau Modul 1 sedang gangguan, partner tetap disetujui dan admin bisa mencoba lagi nanti.
* **Katalog.** Modul 5 hanya menerima data publik partner yang terverifikasi.
* **Laporan pembeli.** Modul 5 cukup memasang satu link "Laporkan Toko" di footer yang mengarah ke halaman lapor Modul 3. Di halaman itu pembeli memilih toko yang dilaporkan.
* **Penangguhan di Modul 4.** Modul 4 cukup memasang satu script dari Modul 3. Script itu menutup halaman jualan partner yang ditangguhkan.

Rincian endpoint, format data, dan kode error ada di [dokumentasi API](https://araya-m3-api-docs.vercel.app).

---

## 7. Teknologi

| Bagian | Teknologi |
| :--- | :--- |
| Backend dan API | Python 3.12, Django 6.1, Django REST Framework |
| Frontend | Template Django, CSS dan JavaScript tanpa framework |
| Database dan berkas | Supabase (PostgreSQL dan Storage privat) |
| Hosting | Vercel |
| Email | SMTP (Gmail) |
| Dokumentasi API | OpenAPI + Scalar |
| Pengujian | Django test runner, GitHub Actions |
| Manajemen proyek | Scrum, Linear, Sprint Backlog di Google Sheets |

---

## 8. Struktur Repositori

| Folder / File | Isi |
| :--- | :--- |
| `config/` | Pengaturan Django dan rute utama |
| `partners/` | Seluruh fitur Modul 3: model data, API, halaman, email, dan test |
| `partners/templates/`, `partners/static/` | Tampilan halaman (HTML, CSS, JavaScript) |
| `api/`, `vercel.json` | Konfigurasi deploy di Vercel |
| `supabase/` | Skrip SQL perubahan database production |
| `scalar-docs/` | Website dokumentasi API |
| `docs/` | Laporan QA dan panduan Supabase Sprint 1 |
| `flow/` | Panduan alur dan roadmap Modul 3, skrip uji koneksi antarmodul |
| `.github/workflows/` | Test otomatis di GitHub Actions |
| `setup.sh`, `run_test.sh` | Skrip persiapan dan menjalankan test |

---

## 9. Menjalankan Proyek

```bash
git clone -b test https://github.com/AsfiCorp/PPL_A_KEL2_M3.git
cd PPL_A_KEL2_M3
./setup.sh                                  # buat venv, pasang dependensi, siapkan database
./run_test.sh                               # jalankan test otomatis
./venv/bin/python manage.py runserver       # buka http://127.0.0.1:8000
```

* Tanpa pengaturan tambahan, aplikasi memakai database SQLite lokal dan email hanya dicetak ke terminal.
* Pengaturan seperti database, Modul 1, dan email diisi lewat environment variable, di file `.env` saat lokal atau di Vercel saat production. Daftarnya ada di `config/settings.py`. Nilai rahasia tidak boleh masuk repositori.
* Test otomatis (170 test) tidak pernah memanggil Modul 1 yang asli, jadi aman dijalankan kapan saja.

---

## 10. Cara Kerja Tim

* **Scrum.** Pekerjaan dibagi per sprint dan per task (T1, T2, dan seterusnya). Backlog dikelola di Linear dan Sprint Backlog.
* **Alur branch.** Setiap task dikerjakan di branch `feature/T<nomor>-<nama>`, lalu masuk ke `test` lewat pull request, lalu dari `test` ke `main`.
* **Test otomatis.** GitHub Actions menjalankan semua test di setiap push dan pull request ke `main`, `test`, dan `feature/**`.
* **Deploy.** Branch `main` di-deploy ke Vercel. Perubahan struktur database production dijalankan lewat skrip di folder `supabase/`.
* **Kontrak antarmodul.** Perubahan yang menyangkut modul lain disepakati dulu dengan kelompok terkait sebelum dikerjakan.

---

## 11. Dokumentasi Lain

* [Dokumentasi API (Scalar)](https://araya-m3-api-docs.vercel.app): semua endpoint, contoh request dan response, kode error.
* `flow/Panduan_Resmi_Alur_dan_Roadmap_Modul_3.pdf`: panduan alur dan roadmap Modul 3.
* `docs/QA_REPORT_M3_US1.md`, `docs/QA_REPORT_M3_T7_1.md`: laporan pengujian Sprint 1.
* `supabase/`: urutan skrip SQL Sprint 2. Tahap 1 sampai 3 sudah dijalankan di production. Tahap 4 (berkas identitas privat) dijalankan setelah kunci service role Supabase terisi.
