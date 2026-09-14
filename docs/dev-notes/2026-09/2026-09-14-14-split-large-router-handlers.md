# Split large router handlers into helpers

- Date: 2026-09-14
- Type: perf
- Scope: tests
- Target: test fixtures

Applied split large router handlers into helpers for test fixtures to keep the tests module consistent with current role and validation rules.

## Verification

- Verified role-based access rules against seeded accounts
- Confirmed form validation matches server-side constraints
