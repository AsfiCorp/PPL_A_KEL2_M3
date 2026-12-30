# QA Test Matrix Sprint 2 — T29

| AC | Automated evidence | Result | Gap |
|---|---|---|---|
| US2-1 | `tests_admin.py` approve/M1 mock | PASS automated | Live M1 |
| US2-2 | `tests_admin.py` reject/reason | PASS automated | Vercel UI |
| US2-3 | Admin list/filter contract | PASS where API exists | UI/filter acceptance |
| US2-4 | M1 failure/mock | PASS automated | Live retry |
| US2-5 | Admin validation/error | PASS automated | None locally |
| US2-6 | List/search coverage | PASS where available | Complete filter matrix |
| US4-1 | `tests_suspension.py` suspend | PASS automated | M5/notification |
| US4-2 | Transition tests | PASS automated | M4/M5 |
| US4-3 | Management/list contract | PASS where API exists | UI |
| US4-4 | Appeal tests | PASS automated | Admin email/event |
| US4-5 | Invalid transition | PASS automated | None locally |
| US4-6 | Appeal rejection | PASS automated | Real email |
| US4-7 | Error tests | PASS automated | None locally |
| Manual 1 (registration) | Unit Usaha dropdown follows Kategori Usaha (Produk/Jasa) | None | **FAIL — BUG-007** (manual browser test 2026-12-30) |
| Manual 2 (admin detail) | "Menunggu akun M1" banner only fits a verified partner | `tests_admin_ui.py` covers the list page only, not the suspended case | **FAIL — BUG-008** (manual browser test 2026-12-30) |
| Manual 3 (appeal) | Suspension email link opens the partner appeal form | `tests_suspension.py` (API only) | **FAIL — BUG-009** (page `/banding/` returns 404) |
| Manual 4 (registration) | 4-step flow and per-step validation | Manual browser test 2026-12-30 | **PASS** |
| Manual 5 (registration) | Document upload checks (non-image, oversized, required files) | Manual browser test 2026-12-30 | **PASS** |
| Manual 6 (registration) | Password show/hide on both fields | Manual browser test 2026-12-30 | **PASS** |
| Manual 7 (registration) | No pending notice for rejected or new email (BUG-005 negative) | Manual browser test 2026-12-30 | **PASS** |
| Manual 8 (status page) | Cek Status input validation and privacy | Manual browser test 2026-12-30 | **PASS** |
| Manual 9 (status page) | Rejection reason shown on Cek Status | Manual browser test 2026-12-30 | **PASS** |
| Manual 10 (navigation) | Header/drawer links, logout, my-store page, 404 page | Manual browser test 2026-12-30 | **PASS** |
| Manual 11 (layout) | Narrow/mobile layout and keyboard navigation | None | **NOT TESTED** |
| Vercel 1 (HTTP) | Public pages, admin redirects, 404, CORS from M4 | HTTP checks 2026-12-30 on the Vercel build | **PASS** |
| Vercel 2 (HTTP) | Admin login, wrong password, other-module accounts rejected | HTTP checks 2026-12-30 on the Vercel build | **PASS** |
| Vercel 3 (HTTP) | List filters, detail pages, document links, buttons per status | HTTP checks 2026-12-30 on the Vercel build | **PASS** |
| Vercel 4 (HTTP) | "Menunggu akun M1" banner on suspended partners | HTTP checks 2026-12-30 on the Vercel build | **FAIL — BUG-008** (confirmed on Vercel) |
| Vercel 5 (HTTP) | `/banding/` and `/lapor/` | HTTP checks 2026-12-30 on the Vercel build | **FAIL — BUG-009**; `/lapor/` not built |
| Vercel 8 (HTTP) | Search, category filter, sort, invalid page number and partner ID | HTTP checks 2026-12-30 on the Vercel build | **PASS** |
| Vercel 6 | Admin write actions (reject, suspend, approve) and dialogs | Not run — QA limited to Module 3; approve and suspend call other modules | **NOT TESTED** |
| Vercel 7 | Browser behaviour: JS validation, NIK reveal, previews, mobile | None | **NOT TESTED** |
| RETRO-1 | `tests_qa.py` status/privacy | PASS automated | Deployed endpoint |
| RETRO-2 | Unknown-email case | PASS automated | Deployed endpoint |
| RETRO-3 | K-06 filtering | PASS automated — `tests_nfr.py::NFR01KeamananKepemilikanDataTest` (404 for non-verified, no private fields) | M5 deployment |
| RETRO-4 | Privacy assertions | PASS automated — `tests_nfr.py::K06CekStatusEmailTest` (status by email, no NIK/files, 404 unknown) | Manual deployed inspection |

## Task status

| Task | Status | Reason |
|---|---|---|
| T29 | PASS | New AC-based plan; artifacts in `docs/test-plan-s2/` |
| T30 | PASS automated | US2 with M1 mock |
| T31 | PASS automated / external pending | US4 local tests pass |
| T32 | PARTIAL — read-only admin flows PASS on Vercel (HTTP, M1 QA account) | Write actions, emails and M4/M5 flow untested |
| T33 | PARTIAL — public pages, redirects, 404 and CORS PASS on Vercel (HTTP) | Browser acceptance untested |
| T42 | PASS automated / acceptance pending | `tests_nfr.py` K-06 + status-by-email + NFR tests |

Evidence (Run 4, 2026-12-30, `origin/test` @ `93c6495`): official suite **315 passed**, QA tests `tests_nfr.py` **11 passed** and `tests_retro.py::PerbaikanDefectQATest` **4 passed**; total **330 passed**, system check PASS, migration check `No changes detected`.
Earlier runs: Run 1 focused **123 passed** / full **170 passed**; Run 2 focused **127 passed** / full **174 passed**.
Final automated gate 2026-12-30 (after QA fixes and manual results): `check` PASS, migration check PASS, `test partners` **330 passed**, project-wide `test` **330 passed**, 0 failure, 0 error.