# Split large router handlers into helpers

- Date: 2026-11-07
- Type: build
- Scope: schemas
- Target: principal overview

Applied split large router handlers into helpers for principal overview to keep the schemas module consistent with current role and validation rules.

## Verification

- Verified role-based access rules against seeded accounts
- Confirmed API responses remain consistent across environments
