# Align audit log timestamps to utc

- Date: 2026-11-07
- Type: perf
- Scope: admin
- Target: UI component library

Applied align audit log timestamps to UTC for UI component library to keep the admin module consistent with current role and validation rules.

## Verification

- Confirmed form validation matches server-side constraints
- Verified role-based access rules against seeded accounts
