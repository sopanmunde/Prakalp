# Align audit log timestamps to utc

- Date: 2026-09-16
- Type: fix
- Scope: coordinator
- Target: project submission workflow

Applied align audit log timestamps to UTC for project submission workflow to keep the coordinator module consistent with current role and validation rules.

## Verification

- Confirmed form validation matches server-side constraints
- Reviewed schema compatibility with existing migrations
