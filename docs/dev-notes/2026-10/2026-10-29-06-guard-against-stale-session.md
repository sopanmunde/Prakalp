# Guard against stale session cookies

- Date: 2026-10-29
- Type: refactor
- Scope: dashboard
- Target: CPMS service layer

Applied guard against stale session cookies for CPMS service layer to keep the dashboard module consistent with current role and validation rules.

## Verification

- Ran targeted tests for the affected workflow
- Verified role-based access rules against seeded accounts
