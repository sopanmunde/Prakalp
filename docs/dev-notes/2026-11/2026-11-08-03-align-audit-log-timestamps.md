# Align audit log timestamps to utc

- Date: 2026-11-08
- Type: refactor
- Scope: coordinator
- Target: deployment pipeline

Applied align audit log timestamps to UTC for deployment pipeline to keep the coordinator module consistent with current role and validation rules.

## Verification

- Checked related dashboard states for loading and error handling
- Confirmed API responses remain consistent across environments
