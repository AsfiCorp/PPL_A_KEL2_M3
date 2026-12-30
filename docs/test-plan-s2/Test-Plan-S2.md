# TEST PLAN — SPRINT 2
## Modul 3: Manajemen Partner · Araya Business Hub

**Kelompok:** A3 · **Mata Kuliah:** Proyek Perangkat Lunak (Capstone) — IF21W0705
**Product Owner:** Dr. Ayi Purbasari, ST., MT. · **Institusi:** S1 Teknik Informatika, Universitas Pasundan
**Periode Sprint 2:** 7 Desember 2026 – 9 Januari 2027 (Senin–Sabtu, libur 24–25 Des)
**Perencana QA:** Athailah · **Tanggal Dokumen:** 7 Desember 2026 · **Versi:** 1.0

> **Acuan metodologi:** ISTQB CTFL Syllabus v4.0.1 (2024) & ISO/IEC/IEEE 29119-3:2021.
> Dokumen ini adalah **Bab 4.1 (Test Plan)** dari Dokumen Teknis dan menjadi rujukan untuk **Bab 4.2 (Test Case Specification)**, **Bab 4.3 (Test Status & Incident Report)**, dan **Bab 4.4 (Test Completion Report)**.

---

## 0. Ringkasan Eksekutif

Sprint 2 menguji dua user story tata kelola partner: **M3-US2** (verifikasi/persetujuan/penolakan oleh Administrator) dan **M3-US4** (penangguhan & pengaktifan kembali partner). Total **29 task / 118 jam**. Karena Sprint 1 sudah selesai 100%, pengujian Sprint 2 memikul dua beban sekaligus:

1. **Menguji fitur baru** M3-US2 & M3-US4 (endpoint verifikasi, penangguhan, reaktivasi, dashboard admin, dan sinkronisasi akun ke Modul 1).
2. **Regression test** menjaga agar fitur Sprint 1 (pendaftaran, status, katalog K-06) tidak rusak akibat perubahan.

**Temuan penting (baseline):** per tanggal dokumen ini dibuat, endpoint Sprint 2 (`/admin/partners/`, `/admin/partners/{id}/verify/`, `/suspend/`, `/reactivate/`) **sudah dikontrak di OpenAPI namun belum diimplementasi di kode** (`partners/views.py`, `api_urls.py` belum memuatnya). Maka Test Plan ini disusun sebagai *test-first*: Test Case dirancang sebelum coding selesai, sesuai Prinsip Testing #3 (ISTQB).

---

## 1. Ruang Lingkup Pengujian (Scope)

### 1.1 Yang Diuji (In Scope)

| Kode | User Story / Area | Acceptance Criteria yang Diuji |
|:---|:---|:---|
| **M3-US2** | Administrator memverifikasi (setujui/tolak) pendaftaran Partner | AC1 setujui → `terverifikasi` & tampil platform; AC2 tolak → `ditolak` + alasan tercatat; AC3 halaman verifikasi menampilkan daftar partner + status; AC4 tolak tanpa alasan → sistem menolak permintaan |
| **M3-US4** | Administrator menangguhkan & mengaktifkan kembali Partner | AC1 tangguhkan + alasan → `ditangguhkan` & alasan tercatat; AC2 aktifkan kembali → `terverifikasi` & tampil lagi; AC3 halaman kelola menampilkan partner terverifikasi; AC4 tangguhkan tanpa alasan → sistem menolak permintaan |
| **Integrasi Keluar (M1)** | Sinkronisasi akun saat approve | `POST /api/m1/v1/users` dipanggil otomatis; `user_id` balasan M1 disimpan di Modul 3 |
| **Integrasi Keluar (M5)** | Dampak status ke katalog K-06 | Partner `ditangguhkan`/`ditolak` **hilang** dari `GET /api/m3/v1/partners/?status=terverifikasi` |
| **Regression** | Fitur Sprint 1 | Pendaftaran, status tracking, validasi NIK/password/dokumen, katalog K-06 tetap lulus (52 test baseline) |

### 1.2 Yang Tidak Diuji (Out of Scope)

- **Beta testing / penggunaan di lokasi pengguna nyata** — sesuai materi, belum dilakukan semester ini.
- **Non-functional mendalam** (beban/load, uji penetrasi, portabilitas) — hanya *security smoke* (JWT, tanpa-token ditolak) yang dicakup.
- Implementasi internal Modul 1, 2, 4, 5 — hanya **kontrak antarmukanya** yang diverifikasi.
- Perangkat keras / browser tak terdukung.

---

## 2. Pendekatan Pengujian (Test Approach)

Mengacu **Test Pyramid** (Cohn, 2009; Vocke, 2018): banyak di bawah, sedang di tengah, sedikit di atas.

| Level (ISTQB 2.2.1) | Porsi Target | Penguji | Siapa menulis |
|:---|:---|:---|:---|
| **Unit / Component** | 45% | Developer pembuat kode | Hari (Backend), Trimeldawani (Frontend) |
| **Integration / API** | 40% | Developer + modul lawan | Hari + tim M1 (kontrak) |
| **System (functional via UI)** | 12% | QA (bukan penulis kode) | Athailah |
| **Acceptance (UAT)** | 3% | Product Owner | Sprint Review II |

**Koreksi dari Sprint 1:** pada Sprint 1 porsi unit test nyaris nol (test pyramid terbalik). Sprint 2 **mewajibkan** unit test white-box untuk logika baru (fungsi transisi status, guard alasan wajib, idempoten reaktivasi) agar piramida kembali sehat.

### 2.1 Matriks Teknik Desain Test Case

| Teknik (ISTQB 4.1–4.4) | Kapan dipakai | Kandidat di Sprint 2 |
|:---|:---|:---|
| **Equivalence Partitioning** | Memetakan input ke kelas valid/tidak valid | `action ∈ {approve, reject}`; `status ∈ {pending, terverifikasi, ditolak, ditangguhkan}` |
| **Boundary Value Analysis** | Batas nilai | `alasan_penolakan` panjang 0 / 1 / maks; `id` = 0, 1, 99999 |
| **Decision Table** | Kombinasi kondisi | `action` × `status saat ini` × `alasan diisi?` → 8+ aturan (inti Sprint 2) |
| **State Transition** | Perpindahan status | `pending → terverifikasi/ditolak`, `terverifikasi → ditangguhkan → terverifikasi`; transisi ilegal harus ditolak |
| **Black-box (dari AC)** | Functional & acceptance | Semua TC diturunkan dari AC, bukan dari kode |
| **White-box (branch coverage)** | Unit test logika transisi | Guard clause status invalid, idempoten reaktivasi |

**State Transition Diagram (inti Sprint 2):**

```
  pending
    |  approve            reject
    v                      v
terverifikasi <--reactivate-- ditangguhkan
    |                            ^
    +---------- suspend ---------+
```

Transisi yang **harus ditolak**: verify pada status ≠ pending; suspend pada status ≠ terverifikasi; reactivate pada status ≠ ditangguhkan.

---

## 3. Test Plan — Enam Pertanyaan (Bab 4.1)

### 3.1 APA yang diuji? (Ruang lingkup / item uji)

Endpoint dan fitur berikut (kontrak dari `docs/openapi.yaml`):

| # | Endpoint / Fitur | Method | Otorisasi | AC |
|:--|:---|:---|:---|:---|
| E1 | `/api/m3/v1/admin/partners/` | GET | Bearer JWT `role:admin` | M3-US2 AC3, M3-US4 AC3 |
| E2 | `/api/m3/v1/admin/partners/{id}/verify/` | POST | Bearer JWT `role:admin` | M3-US2 AC1, AC2, AC4 |
| E3 | `/api/m3/v1/admin/partners/{id}/suspend/` | POST | Bearer JWT `role:admin` | M3-US4 AC1, AC4 |
| E4 | `/api/m3/v1/admin/partners/{id}/reactivate/` | POST | Bearer JWT `role:admin` | M3-US4 AC2 |
| E5 | Panggilan ke M1 `POST /api/m1/v1/users` | Internal | Machine-to-machine | M3-US2 AC1 (integrasi) |
| E6 | Dampak status ke katalog `GET /api/m3/v1/partners/?status=terverifikasi` (K-06) | GET | Publik | Dampak M3-US4 AC1 & AC2 |
| E7 | Halaman UI `/admin/verifikasi-partner/` & `/admin/kelola-partner/` | GET | Admin | M3-US2 AC3, M3-US4 AC3 |

### 3.2 BAGAIMANA mengujinya? (Pendekatan)

Kombinasi **functional (black-box dari AC) + integration (kontrak API) + unit/white-box (logika transisi status) + smoke test** setiap deploy. Teknik desain pada §2.1.

### 3.3 SIAPA yang menguji? (Peran)

| Peran | Nama | Tanggung jawab uji |
|:---|:---|:---|
| **Backend Developer** | Hari | Unit test logika transisi status, guard alasan, idempoten; integration test ke M1 |
| **Frontend Developer** | Trimeldawani | UI test halaman admin (render, tombol, validasi form) |
| **Database/Design** | Akbar | Seed data & fixture, konsistensi status di DB, log status |
| **Analis** | Milda | Verifikasi TC selaras AC, menyiapkan data uji & skenario, mengisi Bab 4.2 |
| **QA / Tester** | Athailah | System test, acceptance pendampingan PO, regression, menyusun Bab 4.3–4.4, memimpin bug triage |
| **Product Owner** | Dr. Ayi Purbasari | Acceptance (UAT) di Sprint Review II |

> **Aturan independensi:** functional/system test **dikerjakan anggota yang tidak menulis kode fitur** (Athaillah), sesuai prinsip Agile Testing "seluruh tim ikut menguji".

### 3.4 KAPAN diuji? (Jadwal — 6 task QA / 24 jam)

Task diestimasi mengikuti kapasitas 24 jam QA pada Scrum Board. Integrasi lintas modul dijadwalkan **setelah** modul lawan (M1) siap, sebelum Sprint Review II.

| Minggu | Tanggal | Aktivitas QA | Deliverable |
|:---|:---|:---|:---|
| W1 | 7–12 Des | Finalisasi Test Plan + review AC M3-US2/M3-US4 bersama PO | Bab 4.1 (dok ini) |
| W1–W2 | 8–15 Des | Menulis Test Case Specification (black-box + decision table + state transition) | Bab 4.2 |
| W2 | 12–19 Des | Siapkan seed data & fixture (`fixtures/Kxx.json`) | data uji siap |
| W3 | 15–26 Des | **System test** endpoint E1–E4 & UI E7 (fitur selesai dikode) | hasil uji harian |
| W3 | 22–26 Des | **Integration test** E5 (M1) + E6 (M5 katalog) di server uji bersama | Bab 4.3 |
| W3 | 26 Des–2 Jan | **Regression** suite Sprint 1 (52 test) + retest bug | Bab 4.3 |
| W4 | 2–6 Jan | Bug triage, retest + confirmation test, susun laporan | Bab 4.3 final |
| W4 | 8 Jan | **Sprint Review II / UAT** dengan PO | Bab 4.4 |

### 3.5 DI MANA diuji? (Lingkungan & test data)

- **Lingkungan:** server uji bersama (bukan laptop lokal), Django 6.1.2 + DRF 3.18.3, database **SQLite in-memory** untuk otomatis; PostgreSQL staging untuk integration.
- **Endpoint staging M3:** `https://mochammadharifitrian.pythonanywhere.com/api/m3/v1`
- **Modul lawan:** M1 `https://ppl-m1-be-pied.vercel.app`; M5 (katalog) — sesuai kontrak K-06.
- **Test data (konkret, sesuai prinsip "satu data, satu tujuan"):**

| Nama data | Nilai | Dipakai untuk | Asal teknik |
|:---|:---|:---|:---|
| Partner PENDING | `PRT-20261207-AAAA` (seed) | verify approve/reject | EP valid |
| Partner TERVERIFIKASI | `PRT-20261207-BBBB` | suspend & katalog | EP valid |
| Partner DITANGGUHKAN | `PRT-20261207-CCCC` | reactivate | EP valid |
| Partner DITOLAK | `PRT-20261207-DDDD` | transisi ilegal (verify ulang) | EP tidak valid |
| Alasan penolakan kosong | `""` | verify reject tanpa alasan | BVA bawah |
| Alasan penolakan 1 char | `"x"` | batas minimum (atau tolak) | BVA |
| Alasan penangguhan kosong | `""` | suspend tanpa alasan | BVA bawah |
| ID tidak ada | `99999` | 404 semua endpoint | BVA |

- **Data dummy:** NIK/nama fiktif (bukan data orang sungguhan). **Seed & reset** sebelum regression agar hasil hari ini = besok.
- **Fixture antarmodul:** `fixtures/K01.json`, `fixtures/K06.json` sesuai Kontrak Antar Modul.

### 3.6 KAPAN SELESAI? (Exit criteria = Definition of Done Sprint 2)

- [ ] Semua Test Case di Bab 4.2 dijalankan (100% executed).
- [ ] Semua AC M3-US2 (4) & M3-US4 (4) **lulus**.
- [ ] Tidak ada incident **Kritis/Tinggi** berstatus *Open* (semua *Fixed & Verified* atau *Deferred* dengan alasan PO).
- [ ] Sinkronisasi akun M1 terbukti (user_id tersimpan) pada skenario approve.
- [ ] Partner ditangguhkan/ditolak **tidak muncul** di katalog K-06.
- [ ] Regression suite Sprint 1 **hijau** (52 test).
- [ ] Hasil uji tercatat di Bab 4.3; laporan penutup di Bab 4.4.

**Entry criteria (= Definition of Ready):**
- [ ] Story selesai dikode & di-*push* ke server uji.
- [ ] Test Case ditulis di Bab 4.2.
- [ ] Seed data & akun admin (JWT) siap.
- [ ] Kontrak OpenAPI E1–E4 final.
- [ ] Modul 1 M1 aktif (/health & /ready) untuk integration E5.

---

## 4. Matriks Test Case (Ringkas — detail di Bab 4.2)

Penomoran: `TC-US2-xx`, `TC-US4-xx`, `TC-REG-xx`.

### 4.1 M3-US2 — Verifikasi Partner

| TC ID | Skenario | Data Uji | Hasil Diharapkan | Teknik |
|:---|:---|:---|:---|:---|
| TC-US2-01 | Approve partner pending | `action=approve`, id pending | 200, status `terverifikasi`, panggil M1, `user_id` tersimpan | EP + State |
| TC-US2-02 | Reject partner pending + alasan | `action=reject`, `alasan_penolakan="Foto KTP buram"` | 200, status `ditolak`, alasan tercatat | EP + State |
| TC-US2-03 | Reject tanpa alasan | `action=reject`, alasan `""` | 400, pesan wajib alasan (AC4) | BVA + Decision |
| TC-US2-04 | Daftar partner admin tampil + status | GET list (JWT admin) | 200, semua status tampil | EP |
| TC-US2-05 | Approve partner yang **bukan** pending | id terverifikasi | 400/409 transisi ilegal | State Transition |
| TC-US2-06 | Verify tanpa token | Tanpa Authorization | 401 | Security |
| TC-US2-07 | Verify token role partner | JWT role:partner | 403 | Security |
| TC-US2-08 | Verify id tidak ada | id=99999 | 404, `PARTNER_NOT_FOUND` | BVA |
| TC-US2-09 | Approve tapi M1 gagal (down) | Mock M1 500 | Transaksi rollback / status konsisten (tidak setengah jadi) | Integration |

### 4.2 M3-US4 — Penangguhan & Reaktivasi

| TC ID | Skenario | Data Uji | Hasil Diharapkan | Teknik |
|:---|:---|:---|:---|:---|
| TC-US4-01 | Suspend partner terverifikasi + alasan | `alasan_penangguhan="Pelanggaran"` | 200, status `ditangguhkan`, alasan tercatat, hilang dari K-06 | EP + State |
| TC-US4-02 | Suspend tanpa alasan | alasan `""` | 400, wajib alasan (AC4) | BVA + Decision |
| TC-US4-03 | Reactivate partner ditangguhkan | id ditangguhkan | 200, kembali `terverifikasi`, muncul lagi di K-06 | State |
| TC-US4-04 | Reaktivasi idempoten | reactivate 2x | 200/204, tidak error, tetap `terverifikasi` | State + White-box |
| TC-US4-05 | Reactivate partner yang **tidak** ditangguhkan | id pending | 400/409 transisi ilegal | State |
| TC-US4-06 | Halaman kelola tampil partner terverifikasi | GET UI `/admin/kelola-partner/` | 200, hanya `terverifikasi` | Black-box UI |
| TC-US4-07 | Suspend tanpa token / role salah | — | 401 / 403 | Security |
| TC-US4-08 | Suspend id tidak ada | 99999 | 404 | BVA |

### 4.3 Decision Table Inti (Agregat)

| Kondisi | R1 | R2 | R3 | R4 | R5 | R6 |
|:---|:--:|:--:|:--:|:--:|:--:|:--:|
| Status = pending | Y | Y | N | N | N | N |
| action = approve | Y | N | Y | N | — | — |
| alasan diisi | — | N | — | Y | — | — |
| Status = terverifikasi | N | N | N | N | Y | N |
| **Aksi yang valid** | approve→verif | **tolak** | **tolak** | reject→ditolak | suspend | — |
| **TC** | US2-01 | US2-03 | US2-05 | US2-02 | US4-01 | US4-05 |

> Aturan tanpa AC tersurat (mis. approve saat status ditolak) **ditanyakan ke PO** lalu ditambah AC, sesuai praktik decision table pada materi.

### 4.4 Regression (Sprint 1)

| TC ID | Skenario |
|:---|:---|
| TC-REG-01 | Seluruh 52 automated test Sprint 1 tetap lulus |
| TC-REG-02 | Pendaftaran partner baru → status pending (M3-US1 AC1) |
| TC-REG-03 | Status tracking menampilkan alasan penolakan (M3-US3 AC2) |
| TC-REG-04 | Katalog K-06 hanya menampilkan `terverifikasi` |

---

## 5. Kriteria Masuk & Keluar per Level

| Level | Entry (DoR) | Exit (DoD) |
|:---|:---|:---|
| Unit | Fungsi transisi status ditulis | Branch coverage ≥ 80% pada modul status |
| Integration | M1 siap, kontrak final | Amplop `success/error` selaras 100% dengan M1 |
| System | Feature deploy di server uji | Semua TC US2/US4 lulus |
| Acceptance | Sprint Review II dijadwalkan | PO menyetujui demo |

---

## 6. Manajemen Risiko Pengujian

| Risiko | Dampak | Mitigasi |
|:---|:---|:---|
| Endpoint S2 belum dikode saat jadwal uji | System test tak bisa jalan | Test-first: Bab 4.2 selesai sebelum coding; unit test oleh dev paralel |
| Modul 1 (M1) down saat integration | E5 gagal palsu | Mock/stub M1 + retry; catat sebagai incident, bukan defect M3 |
| Seed data tidak konsisten | Hasil uji tak reproducible | Fixture + reset DB sebelum tiap run |
| Test "aus" (prinsip #5) | Bug lolos | Review TC tiap akhir minggu; tambah kasus baru |
| Beban QA 24 jam terbatas | Cakupan kurang | Prioritaskan P1 (AC inti) dulu; non-functional ditunda |
| Regression terlupa | Fitur S1 rusak | TC-REG wajib tiap deploy |

---

## 7. Definisi Incident & Format Pelaporan (Bab 4.3)

Setiap hasil tak sesuai dicatat **dulu** sebagai incident (belum tentu bug):

```
INC-xx | Tanggal | TC | Kondisi | Hasil diharapkan vs aktual
Severity: Kritis / Tinggi / Sedang / Rendah
Status: Open / In Progress / Fixed / Verified / Deferred / Rejected
Penyebab awal: Defect kode / Test data salah / Test Case keliru
```

**Severity:** Kritis = blokir alur utama / kebocoran data; Tinggi = AC gagal; Sedang = kasus tepi; Rendah = kosmetik.

---

## 8. Deliverable & Traceability

| Deliverable | Isi | PIC |
|:---|:---|:---|
| Bab 4.1 (dok ini) | Test Plan | Athailah |
| Bab 4.2 | Test Case Specification (TC US2/US4/REG) | Athailah + Milda |
| Bab 4.3 | Test Status + Incident Report (INC-xx) | Athailah |
| Bab 4.4 | Test Completion Report | Athailah |

**Rantai pelacakan:** `User Story → AC → Skenario → Test Case → Incident → Hasil`.

---

## 9. Referensi

- ISTQB CTFL Syllabus v4.0.1 (2024) — konsep, 7 prinsip, proses, level, teknik (istqb.org).
- ISO/IEC/IEEE 29119-3:2021 — dokumentasi tes (dasar Bab 4).
- Myers, Badgett & Sandler (2011), *The Art of Software Testing*, 3rd ed.
- Crispin & Gregory (2009), *Agile Testing*; Cohn (2009), *Succeeding with Agile*; Vocke (2018), *The Practical Test Pyramid*.
- Kontrak internal: `docs/openapi.yaml` (OpenAPI 3.0.3), README Modul 3, Scrum Board Kelompok A3.

---

*Dokumen ini adalah Test Plan resmi Sprint 2 Modul 3 dan menjadi lampiran Bab 4.1 Dokumen Teknis.*
