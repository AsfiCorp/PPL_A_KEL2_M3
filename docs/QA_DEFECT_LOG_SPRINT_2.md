# QA Defect Log Sprint 2 — Athaillah

| ID | Task | Severity | Summary | Evidence/status | Owner |
|---|---|---|---|---|---|
| DEF-001 | T29/T30 | Medium | Duplicate-email wording from historical Sprint 1 required exact AC wording | Latest Sprint 2 suite passes; exact live contract needs targeted retest | Backend |
| DEF-002 | T29/T33 | Low | Documentation historically mentioned SVG while implementation uses Pillow/ImageField | Requirement alignment needs owner decision | Backend/Docs |
| BUG-003 | T25/T39 (FE) | Major | No minimum-age (17+) validation on `tanggal_lahir`; date input has no `min`/`max`; no age validator exists in `validators.py` or `forms.py` | Confirmed on `origin/feature/partners` @ `944eb9c`: `validators.py` only has `validate_nik`, `validate_image_document`, `validate_strong_password`; `forms.py` only checks image size; `register_partner.html` date input has no `min`/`max` — under-17 registrant can pass the form | FE + Backend |
| BUG-004 | T25/T38 (FE) | Major | Home page has no entry point to "Cek Status Pendaftaran"; `home.html` only links "Daftar Sekarang"; the lookup entry (`?lookup=1`) exists only inside the status page itself, unreachable by new visitors | Confirmed in `home.html`, `base.html`, `registration_status.html` on `944eb9c` | FE |
| BUG-005 | T25/T39 (FE) | Major | Pending-registrant redirect only works on the same device (`session['partner_application_id']` in `register_partner`); from another device, re-submitting a pending email yields a generic duplicate error instead of pointing to the email-based status check | Confirmed in `views.py register_partner` on `944eb9c`; T38 email lookup exists but has no visible entry point (relates to BUG-004) | FE (+Backend message) |
| BUG-006 | T23/T25/T39 | Major | Alasan penangguhan/penolakan only checked for non-empty after `.strip()`; admin can suspend/reject with pure symbols like `@#`; no min/max length, no alnum requirement. Reason flows into audit log and the suspension/rejection email to the partner | Confirmed in `admin_ui.py` (lines 256/262, 291/297) and `admin_api.py` (lines 318-320); repro: suspend with `@#` succeeds, log stores `suspension_reason = "@#"`. Fix proposal + 8 required tests in `docs/QA_REPORT_BUG006_validasi_alasan.md` | Backend + FE |

## Current blockers, not confirmed defects

- T32: shared M1/M4/M5 environment/evidence unavailable.
- T33: Vercel acceptance evidence unavailable.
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
