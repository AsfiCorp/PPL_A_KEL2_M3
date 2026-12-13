# QA Test Matrix Sprint 2 — Athaillah

| Task | Test/evidence | Expected | Current result | Status |
|---|---|---|---|---|
| T29 | Review AC, dependency, DoD, data, exit criteria | Traceable plan | Dokumen QA | PASS |
| T30 | `tests_auth.py`, `tests_admin.py` | 401/403/503, list, approve, reject, M1 mock | Lulus | PASS automated |
| T31 | `tests_suspension.py`, `tests_errors.py` | Suspend, appeal, reactivate, transition, email contract | Lulus backend test | PASS automated; external pending |
| T32 | Postman/K-03/K-06 + M1/M4/M5 staging | Login, approve, events, suspend, `me/status`, catalog | Environment belum tersedia | BLOCKED |
| T33 | Vercel browser acceptance | UI, approval, suspend, appeal, email | Belum dijalankan | PENDING |
| T42 | `tests_qa.py` + privacy assertions | Email `404`, verified-only K-06, no sensitive fields | Local coverage lulus | PASS automated; acceptance pending |
| REG | `manage.py test partners` | No regression | 170 passed | PASS |
| CI | check + migration + workflow | No drift | Passed locally | PASS |

## Evidence

- Focused T30/T31/T42-related suite: **123 passed, 0 failure, 0 error**.
- Full regression: **170 passed, 0 failure, 0 error**.
- System check passed; migration check: `No changes detected`.

Mock tests do not prove live M1/M4/M5 communication, deployed Vercel behavior, real email delivery, or post-merge integration.