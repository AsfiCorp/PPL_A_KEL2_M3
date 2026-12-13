# QA Strategy Sprint 2 — Athaillah

## Scope task QA

| Task | Scope | Dependency | Status |
|---|---|---|---|
| T29 | Test plan berdasarkan AC M3-US2, M3-US4, retro, kontrak, dan DoD | T14, T15, T17 | Ready for review |
| T30 | Automated test US2 dengan M1 mock | T21, T22 | Automated PASS |
| T31 | Automated test US4, banding, email | T23, T24 | Automated PASS; external pending |
| T32 | Integration test M1/M4/M5, K-03/K-06 | T17, T21–T24, T37 | Blocked |
| T33 | Acceptance test URL Vercel | T21–T28, T37–T39 | Pending |
| T42 | Automated test status email dan privacy K-06 | T37, T38 | Automated coverage; acceptance pending |

## Test levels

1. Automated unit/API: deterministic dan memakai mock M1 jika dependency eksternal belum tersedia.
2. Integration: M1/M4/M5 staging, event, status, dan kontrak antarmodul.
3. Acceptance: URL Vercel, UI, email, dan data uji aman.

## Acceptance coverage

- M3-US2: `401`, `403`, M1 `503`, daftar, approve, reject, alasan wajib, sinkronisasi akun M1.
- M3-US4: suspend, appeal, duplicate appeal `409`, reactivate transition, reject appeal, email, status/catalog visibility.
- T42: status email, unknown email `404`, K-06 verified-only, tanpa NIK/tanggal lahir/private-file URL.

## Status policy

- PASS: test dijalankan dan expected terpenuhi.
- BLOCKED: dependency belum tersedia; bukan PASS.
- PENDING: test manual/environment belum dijalankan.
- FAIL: actual menyimpang dan memiliki evidence.
- VERIFIED: perbaikan diretest dan regression lulus.

## Exit criteria

- Automated suite dan migration check lulus.
- T32/T33 selesai dengan evidence eksternal.
- Tidak ada blocker/critical/high terbuka.
- Report, matrix, defect log, dan retest evidence diperbarui.
- QA sign-off setelah merge candidate di `test` diverifikasi ulang.

## Branch policy

```text
feature/T29-* / feature/T42-* -> test -> main
```

QA tidak push langsung ke `test` atau `main`.