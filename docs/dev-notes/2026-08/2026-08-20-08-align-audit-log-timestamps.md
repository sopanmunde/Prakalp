# Align audit log timestamps to utc

- Date: 2026-08-20
- Type: perf
- Scope: router
- Target: project submission workflow

Applied align audit log timestamps to UTC for project submission workflow to keep the router module consistent with current role and validation rules.

## Verification

- Confirmed API responses remain consistent across environments
- Reviewed schema compatibility with existing migrations
