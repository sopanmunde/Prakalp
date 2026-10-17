# Improve error handling for unauthorized access

- Date: 2026-10-17
- Type: refactor
- Scope: ui
- Target: authentication endpoints

Applied improve error handling for unauthorized access for authentication endpoints to keep the ui module consistent with current role and validation rules.

## Verification

- Confirmed form validation matches server-side constraints
- Verified role-based access rules against seeded accounts
