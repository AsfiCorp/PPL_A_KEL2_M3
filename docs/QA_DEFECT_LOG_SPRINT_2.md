# QA Defect Log Sprint 2 — Athaillah

| ID | Task | Severity | Summary | Evidence/status | Owner |
|---|---|---|---|---|---|
| DEF-001 | T29/T30 | Medium | Duplicate-email wording from historical Sprint 1 required exact AC wording | Latest Sprint 2 suite passes; exact live contract needs targeted retest | Backend |
| DEF-002 | T29/T33 | Low | Documentation historically mentioned SVG while implementation uses Pillow/ImageField | Requirement alignment needs owner decision | Backend/Docs |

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

No reproducible actual-vs-expected mismatch was found in this review, so no new
defect ID is opened. Suspected deletions of `partners/emails.py` and migrations
`0008`/`0009` in the `test..feature/partners` diff were investigated and ruled
out: the branch only lacks those files because it is behind `test`, and the real
merge keeps them.