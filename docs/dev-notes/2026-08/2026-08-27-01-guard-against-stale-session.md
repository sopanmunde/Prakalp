# Guard against stale session cookies

- Date: 2026-08-27
- Type: style
- Scope: hod
- Target: admin operations

Applied guard against stale session cookies for admin operations to keep the hod module consistent with current role and validation rules.

## Verification

- Confirmed API responses remain consistent across environments
- Verified role-based access rules against seeded accounts
