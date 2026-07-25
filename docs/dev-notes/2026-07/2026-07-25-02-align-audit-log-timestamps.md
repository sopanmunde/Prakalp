# Align audit log timestamps to utc

- Date: 2026-07-25
- Type: fix
- Scope: schemas
- Target: principal overview

Applied align audit log timestamps to UTC for principal overview to keep the schemas module consistent with current role and validation rules.

## Verification

- Confirmed API responses remain consistent across environments
- Ran targeted tests for the affected workflow
