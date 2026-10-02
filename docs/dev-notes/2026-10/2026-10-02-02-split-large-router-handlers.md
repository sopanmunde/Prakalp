# Split large router handlers into helpers

- Date: 2026-10-02
- Type: fix
- Scope: auth
- Target: analytics reporting

Applied split large router handlers into helpers for analytics reporting to keep the auth module consistent with current role and validation rules.

## Verification

- Confirmed API responses remain consistent across environments
- Verified role-based access rules against seeded accounts
