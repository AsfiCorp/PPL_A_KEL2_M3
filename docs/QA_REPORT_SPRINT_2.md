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

### Run 4 — `origin/test` @ `93c6495` (2026-12-30, full re-QA on latest code)

- QA branch `feature/T29-rencana-uji-qa-sprint-2` merged with `origin/test` (no conflict). Local only, not pushed.
- `manage.py check`: PASS. `makemigrations --check --dry-run`: PASS, `No changes detected`.
- Official repo suite (15 test files): **315 passed, 0 failure, 0 error**.
- QA-authored tests in `partners/tests_nfr.py` (NFR-01/02/03 + K-06): **11 passed**.
- QA-authored regression for BUG-003/BUG-005 in `partners/tests_retro.py`: **4 passed**.
- Total after QA fixes: **330 passed, 0 failure, 0 error**.
- Smoke test (`runserver`, no admin login): `/` 200, `/pendaftaran-partner/` 200, `/pendaftaran-partner/status/` 200, `/toko-saya/` 200, `/admin-login/` 200; `/admin-dashboard/`, `/verifikasi-partner/`, `/kelola-partner/` redirect to `/admin-login/?next=…`; unknown page 404. No 500.
- Finding: PR #55 (`feature/T25-login-lewat-m1`) **conflicts** with `test` in `admin_login.html`, `admin_dashboard.css`, `tests_admin_ui.py`. Not tested in merged state; author must resolve first.
- Finding: branch T42 (`537b6ae`) only changes `ci.yml` + README and narrows CI from `test partners` to a subset. Do not merge that `ci.yml`; use `partners/tests_nfr.py` instead.
- Finding: first load of `/pendaftaran-partner/` waits for M2 `/unit-usaha` (measured 2.8 s; worst case about 12 s when M2 is unreachable with an empty cache, because `TIMEOUT_SECONDS = 6` × `ATTEMPTS = 2`). The status page (NFR-02) is not affected.
- Manual browser test on 2026-12-30 (local build, seeded data) raised three new defects, each checked against the code — details in `QA_DEFECT_LOG_SPRINT_2.md`, section "Temuan uji manual — 2026-12-30":
  - **BUG-007 (Major, FE M3 + M2):** the Unit Usaha dropdown is not filtered by Kategori Usaha (Produk/Jasa). M2 data carries no Produk/Jasa attribute, so M3 has nothing to filter on.
  - **BUG-008 (Minor, FE M3):** the banner "Menunggu akun M1. Partner sudah terverifikasi…" and the Coba Lagi button are still shown for a suspended partner (`admin_ui.py:62` includes the `inactive` class).
  - **BUG-009 (Major, FE M3):** the partner appeal page is missing. The suspension email links to `/banding/?token=…`, which returns 404; only the JSON APIs exist.
- Manual browser test by Athaillah on 2026-12-30 (local build, seeded data), areas without admin login — **7 of 7 tested areas PASS, no defect**: (1) 4-step registration flow and per-step validation, (2) document upload checks, (3) password show/hide buttons on both fields, (4) BUG-005 negative cases (no pending notice for a rejected or new email), (5) Cek Status validation and privacy, (6) rejection reason shown on Cek Status, (7) navigation. **Not tested:** narrow/mobile layout and keyboard navigation. Admin pages and emails were not part of this run.
- Final automated gate on 2026-12-30 after all QA changes (commit `96fd7cb` + manual results): `manage.py check` PASS, `makemigrations --check --dry-run` PASS (`No changes detected`), `manage.py test partners` **330 passed, 0 failure, 0 error**, and project-wide `manage.py test` **330 passed, 0 failure, 0 error**.

### QA fixes applied in Run 4 (need dev review before merge)

| Defect | Fix | Files | Tests |
|---|---|---|---|
| BUG-003 | Date input now has `min` (17th birthday) and `max` (today), derived from `validators.USIA_MINIMAL`. Server validation unchanged. | `partners/views.py` (`_registration_context`, `_batas_usia_minimal`), `partners/templates/partners/register_partner.html` | `PerbaikanDefectQATest.test_bug003_input_tanggal_lahir_punya_batas_usia` |
| BUG-005 | Registering again with an email whose latest application is still **pending** shows a notice "…masih diproses" with a link to Cek Status for that email. Works on any device (no session needed). Not shown for new emails or rejected applications. | `partners/views.py` (`_pending_email_notice`, `register_partner`), `partners/templates/partners/register_partner.html` | 3 tests `test_bug005_*` in `partners/tests_retro.py` |

## Decisions

| Task | Decision |
|---|---|
| T29 | **PASS** — plan/matrix derived from Sprint 2 AC; artifacts in `docs/test-plan-s2/` (md, pdf, xlsx). Needs Milda's approval to move to Done |
| T30 | PASS automated — US2 auth/permission/approve/reject/M1 mock |
| T31 | PASS automated / external pending — US4 transitions pass; email/event pending |
| T32 | PARTIAL — admin pages PASS read-only on Vercel with the M1 QA account (login, wrong password, other-module accounts rejected, list filters, 10 detail pages, document links, buttons per status). Write actions (reject, suspend, approve), email content and M4/M5 cross-module flow still untested |
| T33 | PARTIAL — public pages, admin redirects, 404 handling and CORS from M4 PASS on the Vercel build via HTTP; browser behaviour (JS, dialogs, mobile) untested |
| T42 | PASS automated — K-06, status-by-email and NFR tests exist in `partners/tests_nfr.py` (11 passed). Branch `feature/T42-…` itself contains CI/README only |
| NFR-01 / INC-01 | **Fixed (T37/K-06)** — public detail answers 404 for non-verified partners and sends no NIK, birth date, files or rejection reason |
| BUG-003 | **Fixed by QA in Run 4, pending dev review** — `min`/`max` on `tanggal_lahir`; server-side validation was already in place |
| BUG-004 | **Fixed — can be closed** — home page has "Cek Status Pendaftaran" link (`home.html:11`) |
| BUG-005 | **Fixed by QA in Run 4, pending dev review** — pending notice + Cek Status link shown on re-registration |
| BUG-006 | Backend verified (reason validation, 422). Admin UI relies on the API error message; check its rendering during T33 |
| DEF-002 | **Fixed — can be closed** — stray "SVG" text removed |
| OBS-01 (new) | Open, Low–Medium — first load of registration page depends on M2 (up to about 12 s worst case) |
| OBS-02 (new) | Open, Medium — PR #55 conflicts with `test`; skipped by request, author must rebase |
| OBS-03 (new) | Open, Medium — branch T42 narrows CI; do not merge its `ci.yml` |
| BUG-007 (new, manual 30 Des) | **Open, Major — FE M3 + M2** — Unit Usaha dropdown not filtered by Kategori Usaha; M2 data has no Produk/Jasa attribute |
| BUG-008 (new, manual 30 Des) | **Open, Minor — FE M3** — "Menunggu akun M1" banner and Coba Lagi button shown for a suspended partner; owner decision needed |
| BUG-009 (new, manual 30 Des) | **Open, Major — FE M3** — partner appeal page `/banding/` missing; link in suspension email returns 404 |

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

### Manual test set (updated 2026-12-30, Run 4)

Start the local server from the QA branch:

```bash
cd "/Volumes/ssd atha/PPL_A_KEL2_M3"
./venv/bin/python manage.py migrate
./venv/bin/python manage.py runserver
```

Seed the demo applications into the local `db.sqlite3` (idempotent, local DB only):

```bash
./venv/bin/python -c "import os,django; os.environ.setdefault('DJANGO_SETTINGS_MODULE','config.settings'); django.setup(); exec(open('partners/qa_seed_demo.py').read())"
```

Do **not** use `manage.py shell < …` for this; it opens an interactive shell and hangs.

Manual test links (local server on port 8000):

| Purpose | Link | Email | Password |
|---|---|---|---|
| Home + link to Cek Status | http://127.0.0.1:8000/ | — | — |
| Registration form (BUG-003: date picker min/max) | http://127.0.0.1:8000/pendaftaran-partner/ | — | — |
| BUG-005: submit the form with `email_usaha` = `qa-pending@contoh.com` → notice + Cek Status link | http://127.0.0.1:8000/pendaftaran-partner/ | `qa-pending@contoh.com` | — |
| Cek Status — pending | http://127.0.0.1:8000/pendaftaran-partner/status/?email=qa-pending@contoh.com | `qa-pending@contoh.com` | — |
| Cek Status — rejected (reason must be shown) | http://127.0.0.1:8000/pendaftaran-partner/status/?email=qa-ditolak@contoh.com | `qa-ditolak@contoh.com` | — |
| Cek Status — unknown email → "tidak ditemukan" | http://127.0.0.1:8000/pendaftaran-partner/status/?email=tidakada@contoh.com | `tidakada@contoh.com` | — |
| Admin login | http://127.0.0.1:8000/admin-login/ | M1 admin account | M1 admin password |

- Partner pages above need **no password**: Cek Status is looked up by business email.
- Verified locally on 2026-12-30 (seed applied, `runserver`): `/pendaftaran-partner/` renders `min="2009-12-30" max="2026-12-30"` on `id_tanggal_lahir`; final submit with `email_usaha=qa-pending@contoh.com` renders `data-pending-email-notice` with text "…masih diproses" and link `/pendaftaran-partner/status/?email=qa-pending%40contoh.com`; the three seeded status pages show "Menunggu Persetujuan" / "Ditolak" / "Terverifikasi", unknown email shows "tidak ditemukan", and no NIK or password hash appears in the HTML. Full gate re-run after verification: **330 passed**, `check` and migration check PASS.
- **Admin login goes through M1** (`m1_client.login`). QA does not own an M1 admin account, so no admin email/password is listed here. Request one from the M1 team to run the admin flows below.
- **Caution:** approving a partner locally calls the real M1 `create_user`. Do not approve `qa-pending@contoh.com` locally unless a staging M1 account is configured.
- Admin flows waiting for an M1 account: `/admin-dashboard/`, `/verifikasi-partner/` (detail, setujui, tolak, akun-m1), `/kelola-partner/` (detail, tangguhkan, aktifkan, kirim ulang email).
- Vercel build and admin pages tested on 2026-12-30 over HTTP with the M1 QA account (credentials not stored in the repo) — details in `QA_DEFECT_LOG_SPRINT_2.md`, section "Hasil uji Vercel dan halaman admin":
  - **T33 PASS (HTTP level):** public pages 200, admin pages redirect to login when signed out, unknown page 404, CORS from the M4 origin answered on `/api/m3/v1/partners/me/status`, login POST without `Referer` rejected 403.
  - **T32 PASS (read-only):** admin login, wrong password and other-module admin accounts (M2/M4/M5) rejected with correct messages, list filters (status, partner ID, search), 10 partner detail pages with masked NIK, document links (signed, 10 min), and buttons matching each status.
  - **Confirmed on Vercel:** BUG-008 (banner and Coba Lagi shown for 2 suspended partners) and BUG-009 (`/banding/` returns 404). `/lapor/` also returns 404 (page not built yet, as listed in the README).
  - **Read-only filters PASS on Vercel:** list search (case-insensitive), invalid page numbers, category filter, sort by reports, invalid partner ID and combined filters.
  - **Scope (instruction of 2026-12-30):** QA is limited to Module 3. No data in other modules was created or changed, and M3 actions that call other modules (approve, suspend, reactivate) were not run. Reject was not run either, so BUG-006 is still unverified on the Vercel build. Browser-only behaviour is also untested.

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