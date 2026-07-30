# Add fallback for ai flow timeouts

- Date: 2026-07-30
- Type: fix
- Scope: db
- Target: principal overview

Applied add fallback for AI flow timeouts for principal overview to keep the db module consistent with current role and validation rules.

## Verification

- Checked related dashboard states for loading and error handling
- Confirmed API responses remain consistent across environments
