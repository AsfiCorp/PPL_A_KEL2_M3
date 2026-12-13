# QA Strategy Sprint 2 — T29

This plan is derived from the new Sprint 2 acceptance criteria, not the Sprint 1 registration matrix. It covers M3-US2, M3-US4, and retrospective T37–T42 assigned to Athaillah.

## M3-US2 — Verifikasi Pendaftaran

| AC | Scenario | Expected result | Level |
|---|---|---|---|
| US2-1 | Admin approves pending partner | `terverifikasi`, platform eligible, M1 account requested | Automated mock + integration pending |
| US2-2 | Admin rejects with reason | `ditolak`, reason stored/exposed | Automated + UI pending |
| US2-3 | Admin opens verification management | Partner list/status/filter/search contract works | API automated + UI pending |
| US2-4 | M1 account creation fails after approval | Verified with waiting-for-M1 marker/retry state | Automated mock |
| US2-5 | Reject without reason | Agreed `422` error contract | Automated |
| US2-6 | Filter/search registrations | Matching records only | API automated + UI pending |

Security: no token `401`, invalid token `401`, non-admin `403`, M1 unavailable `503`.

## M3-US4 — Suspend, Appeal, Reactivate

| AC | Scenario | Expected result | Level |
|---|---|---|---|
| US4-1 | Suspend verified partner with reason | `ditangguhkan`, reason stored, hidden from catalog, notification requested | Automated + integration pending |
| US4-2 | Reactivate after appeal | Active/verified and eligible for catalog | Automated transition + integration pending |
| US4-3 | Open management | Partners and pending appeals follow contract | API automated + UI pending |
| US4-4 | Submit appeal | One pending appeal stored; admin notified | Automated + integration pending |
| US4-5 | Reactivate without appeal | `409` transition error | Automated |
| US4-6 | Reject appeal with reason | Remains suspended; reason delivered/stored | Automated + email pending |
| US4-7 | Missing suspend/rejection reason | Agreed `422` error contract | Automated |

## Retrospective T37/T42

| AC | Scenario | Expected result | Level |
|---|---|---|---|
| RETRO-1 | Status lookup with registered email | Correct status without private data | Automated |
| RETRO-2 | Unknown email | `404` standard envelope | Automated |
| RETRO-3 | K-06 pending/rejected/suspended | Not listed publicly | Automated + deployed pending |
| RETRO-4 | K-06 response inspection | No NIK, birth date, or private-file URL | Automated privacy + deployed pending |

## Status policy

- PASS automated: deterministic local test passes.
- PENDING: manual/deployment evidence remains.
- BLOCKED: required external environment unavailable.
- FAIL: reproducible expected/actual mismatch.

Sprint 1 tests are regression protection only, not the Sprint 2 acceptance specification. Mocked tests do not prove live M1/M4/M5, real email, or Vercel behavior.