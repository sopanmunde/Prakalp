# Align audit log timestamps to utc

- Date: 2026-10-01
- Type: ci
- Scope: api
- Target: group management panels

Applied align audit log timestamps to UTC for group management panels to keep the api module consistent with current role and validation rules.

## Verification

- Confirmed form validation matches server-side constraints
- Confirmed API responses remain consistent across environments
