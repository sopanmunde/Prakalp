# Split large router handlers into helpers

- Date: 2026-08-21
- Type: docs
- Scope: coordinator
- Target: backend proxy routes

Applied split large router handlers into helpers for backend proxy routes to keep the coordinator module consistent with current role and validation rules.

## Verification

- Confirmed API responses remain consistent across environments
- Verified role-based access rules against seeded accounts
