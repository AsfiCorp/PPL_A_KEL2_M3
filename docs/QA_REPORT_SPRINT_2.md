# QA Report Sprint 2 — T29/T30/T31/T32/T33/T42

## Scope

This report covers only Athaillah's QA tasks. T29 is based on new Sprint 2 AC for M3-US2, M3-US4, and retrospective T37/T42. Sprint 1 tests are regression protection, not the Sprint 2 acceptance specification.

## Baseline and results

- Baseline: `origin/test` commit `dd7953e`.
- T21, T22, T23, T37 are present in `test`.
- `manage.py check`: PASS.
- Migration check: PASS, no changes detected.
- Focused US2/US4/retro suite: **123 passed, 0 failure, 0 error**.
- Full regression: **170 passed, 0 failure, 0 error**.

## Decisions

| Task | Decision |
|---|---|
| T29 | PASS draft — plan/matrix derived from new Sprint 2 AC |
| T30 | PASS automated — US2 auth/permission/approve/reject/M1 mock |
| T31 | PASS automated / external pending — US4 transitions pass; email/event pending |
| T32 | BLOCKED — M1/M4/M5 staging and K-03/K-06 evidence required |
| T33 | PENDING — Vercel browser acceptance required |
| T42 | PASS automated / acceptance pending — local status/privacy/K-06 pass |

Do not mark all tasks Done from local automated results alone. Keep T32 blocked, T33 pending, and T31/T42 in review until external evidence is attached. See `QA_DEFECT_LOG_SPRINT_2.md`; no new defect is declared without reproducible actual-vs-expected evidence.