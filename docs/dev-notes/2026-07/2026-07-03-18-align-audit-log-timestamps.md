# Align audit log timestamps to utc

- Date: 2026-07-03
- Type: style
- Scope: db
- Target: test fixtures

Applied align audit log timestamps to UTC for test fixtures to keep the db module consistent with current role and validation rules.

## Verification

- Confirmed API responses remain consistent across environments
- Checked related dashboard states for loading and error handling
