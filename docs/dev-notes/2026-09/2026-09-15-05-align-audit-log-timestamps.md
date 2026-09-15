# Align audit log timestamps to utc

- Date: 2026-09-15
- Type: fix
- Scope: auth
- Target: group management panels

Applied align audit log timestamps to UTC for group management panels to keep the auth module consistent with current role and validation rules.

## Verification

- Confirmed API responses remain consistent across environments
- Confirmed form validation matches server-side constraints
