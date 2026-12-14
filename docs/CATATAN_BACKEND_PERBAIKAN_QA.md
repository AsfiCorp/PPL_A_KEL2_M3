# Catatan Backend: Perbaikan Temuan QA Sprint 2

Dari: Hari (backend). Tolong dites ulang, ya.

| Temuan | Status | Yang dilakukan backend | Cara cek |
|---|---|---|---|
| BUG-006 | Sudah di prod (PR #49) | Alasan tolak, tangguhkan, dan tolak banding wajib jelas: 10–500 karakter dan ada huruf/angka. Kalau tidak, ditolak 422. | Coba alasan `"x"` atau `"....."` → harus 422. |
| BUG-003 | Sudah di prod (PR #49) | Pendaftar wajib minimal 17 tahun. Tanggal lahir di masa depan ditolak. | Daftar dengan lahir 2015 → 422 "Usia minimal 17 tahun sesuai syarat KTP." |
| DEF-001 | PR #51 ke `test`, belum merge | Email akun yang sudah dipakai sekarang dijawab sama seperti email usaha dobel: 409 `EMAIL_DUPLICATE` "Email sudah terdaftar." | Daftar dengan `account_email` yang sudah ada → harus 409. |
| BUG-005 | Backend sudah siap | `GET /api/m3/v1/registrations?email=...` sudah mengembalikan status `pending`. Pesan "pendaftaran masih diproses" dibuat di frontend. | Cek status pakai email pendaftar pending → status `pending`. |
| DEF-002 | Backend aman | Backend hanya menerima JPG/PNG, jadi SVG ditolak 422. Teks "SVG" masih ada di halaman daftar (frontend). | Upload file `.svg` → harus 422. |
| BUG-004 | Frontend | Tidak ada perubahan backend. | – |

Kalau hasil tes ulang DEF-001 oke, kabari, nanti PR #51 di-merge ke `test` lalu `main`.
