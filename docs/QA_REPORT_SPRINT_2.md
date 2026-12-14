# QA Report Sprint 2 — T29/T30/T31/T32/T33/T42

## Scope

This report covers only Athaillah's QA tasks. T29 is based on new Sprint 2 AC for M3-US2, M3-US4, and retrospective T37/T42. Sprint 1 tests are regression protection, not the Sprint 2 acceptance specification.

## Baseline and results

### Run 1 — `origin/test` @ `dd7953e`

- T21, T22, T23, T37 are present in `test`.
- `manage.py check`: PASS.
- Migration check: PASS, no changes detected.
- Focused US2/US4/retro suite: **123 passed, 0 failure, 0 error**.
- Full regression: **170 passed, 0 failure, 0 error**.

### Run 2 — `origin/test` @ `2218b26` (re-gate after new merges)

`test` moved from `dd7953e` to `2218b26` (12 commits). New content since Run 1:

| PR | Branch | Content |
|---|---|---|
| #32 | `fix/berkas-ktp-privat` | `partners/storage.py` hardening + `partners/tests_storage.py` |
| #35 | `docs/nama-hak-akses-rbac` | RBAC permission slug alignment with M1 contract |
| #31 | `test` | README rewrite for Sprint 2 scope |

Results on `2218b26`:

- `manage.py check`: PASS.
- `makemigrations --check --dry-run`: PASS, `No changes detected`.
- Focused QA suite (`tests_auth`, `tests_admin`, `tests_suspension`, `tests_errors`, `tests_qa`, `tests_storage`): **127 passed**.
- Full regression: **174 passed, 0 failure, 0 error**.

### Run 3 — `origin/feature/partners` @ `944eb9c` (FE branch review)

- Branch is **12 commits behind** `origin/test` (merge-base `1f606a4`), 1 commit ahead.
- Contribution is additive only: admin UI (`admin_auth.py`, `admin_forms.py`, `admin_ui.py`), 6 admin templates, 2 admin static files, `tests_admin_ui.py`, and updates to `ui_urls.py`, `views.py`, `base.html`, `site.css/js`, `tests.py`, `tests_qa.py`.
- Standalone run on `944eb9c`: `check` PASS, **150 passed**.
- Merge gate (`origin/test` + `feature/partners`, no conflict): `check` PASS, migration PASS, **187 passed, 0 failure, 0 error**.
- Route smoke test on merged tree (`runserver`): `/` 200, `/pendaftaran-partner/` 200, `/toko-saya/` 200, `/admin-login/` 200; `/pendaftaran-partner/status/` redirects to `/pendaftaran-partner/` (no session partner); `/admin-dashboard/`, `/verifikasi-partner/`, `/kelola-partner/` redirect to `/admin-login/` (auth guard works). No 500 and no `TemplateDoesNotExist`.
- T38 verified implemented on the branch: `registration_status` supports `?email=` lookup plus the "Pendaftaran dengan email tersebut tidak ditemukan." message.

## Decisions

| Task | Decision |
|---|---|
| T29 | PASS draft — plan/matrix derived from new Sprint 2 AC |
| T30 | PASS automated — US2 auth/permission/approve/reject/M1 mock |
| T31 | PASS automated / external pending — US4 transitions pass; email/event pending |
| T32 | BLOCKED — M1/M4/M5 staging and K-03/K-06 evidence required |
| T33 | PENDING — Vercel browser acceptance required |
| T42 | PASS automated / acceptance pending — local status/privacy/K-06 pass |
| FE `feature/partners` | **PASS with condition** — merge with `test` is clean and 187 tests pass, but branch must merge/rebase `test` before opening the PR |
| BUG-003 | **Open (Major)** — no 17+ age validation on `tanggal_lahir` (no validator, no `min`/`max` on date input) |
| BUG-004 | **Open (Major)** — home page has no entry point to "Cek Status Pendaftaran" |
| BUG-005 | **Open (Major)** — pending-registrant flow breaks across devices; only session-based redirect exists |
| BUG-006 | **Open (Major)** — alasan penangguhan/penolakan hanya dicek non-kosong; simbol murni seperti `@#` diterima; detail fix di `docs/QA_REPORT_BUG006_validasi_alasan.md` |

Full details and action items for the frontend developer are in
`docs/QA_REPORT_FE_feature_partners.md`.

Do not mark all tasks Done from local automated results alone. Keep T32 blocked, T33 pending, and T31/T42 in review until external evidence is attached. See `QA_DEFECT_LOG_SPRINT_2.md`; no new defect is declared without reproducible actual-vs-expected evidence.

## Branch verification — US2 backend and retro tasks

Confirmed merged into `origin/test` via pull request history:

| PR | Branch | Task |
|---|---|---|
| #19 | `feature/T21-login-m1-hak-akses-admin` | T21 login M1 + admin authorization |
| #21 | `feature/T22-api-verifikasi-admin` | T22 admin verification API |
| #26 | `feature/T22-service-key-m1` | T22 service key M1 |
| #28 | `feature/T22-pesan-akun-partner` | T22 account message wording |
| #20 | `feature/T37-cek-status-email-pengamanan-k06` | T37 retro: status by email + K-06 |
| #30 | `feature/T23-api-penangguhan-banding-laporan` | T23 suspend/appeal/reactivate |

Conclusion: US2 backend and the retro tasks **are already in `test` and have been QA-gated twice** (`dd7953e` and `2218b26`), both green.

## Manual review guide for `feature/partners`

QA review branches created locally (not pushed):

- `qa/review-fe-partners` — exact FE branch `944eb9c`.
- `qa/review-fe-merge` — `test` + `feature/partners` merged (commit `e8ec08a`), the realistic integration state.

```powershell
cd C:\PPL_A_KEL2_M3
git switch qa/review-fe-merge
.\venv\Scripts\python.exe manage.py migrate
.\venv\Scripts\python.exe manage.py runserver
```

Pages to inspect: `/`, `/pendaftaran-partner/`, `/pendaftaran-partner/status/`,
`/toko-saya/`, `/admin-login/`, `/admin-dashboard/`, `/verifikasi-partner/`,
`/kelola-partner/`.

Expected: public pages 200; admin pages redirect to `/admin-login/` when not
authenticated. Manual checklist: layout, responsive breakpoints, stepper order,
per-step error messages, console errors, network failures, and console warning
for missing static assets.