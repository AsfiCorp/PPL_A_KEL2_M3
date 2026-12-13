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
| RETRO-1 | `tests_qa.py` status/privacy | PASS automated | Deployed endpoint |
| RETRO-2 | Unknown-email case | PASS automated | Deployed endpoint |
| RETRO-3 | K-06 filtering | PASS automated | M5 deployment |
| RETRO-4 | Privacy assertions | PASS automated | Manual deployed inspection |

## Task status

| Task | Status | Reason |
|---|---|---|
| T29 | PASS draft | New AC-based plan |
| T30 | PASS automated | US2 with M1 mock |
| T31 | PASS automated / external pending | US4 local tests pass |
| T32 | BLOCKED | M1/M4/M5 staging and K-03/K-06 evidence |
| T33 | PENDING | Vercel browser acceptance |
| T42 | PASS automated / acceptance pending | Local status/privacy/K-06 coverage |

Evidence: focused suite **123 passed**, full regression **170 passed**, system check PASS, migration check `No changes detected`.