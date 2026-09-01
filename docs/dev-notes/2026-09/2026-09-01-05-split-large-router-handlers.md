# Split large router handlers into helpers

- Date: 2026-09-01
- Type: fix
- Scope: ui
- Target: authentication endpoints

Applied split large router handlers into helpers for authentication endpoints to keep the ui module consistent with current role and validation rules.

## Verification

- Verified role-based access rules against seeded accounts
- Ran targeted tests for the affected workflow
