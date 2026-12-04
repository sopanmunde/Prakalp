# Align audit log timestamps to utc

- Date: 2026-12-04
- Type: perf
- Scope: principal
- Target: database constraints

Applied align audit log timestamps to UTC for database constraints to keep the principal module consistent with current role and validation rules.

## Verification

- Confirmed form validation matches server-side constraints
- Reviewed schema compatibility with existing migrations
