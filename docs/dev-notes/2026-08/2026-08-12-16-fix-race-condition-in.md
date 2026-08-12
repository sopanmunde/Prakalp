# Fix race condition in approval polling

- Date: 2026-08-12
- Type: fix
- Scope: seed
- Target: student registration flow

Applied fix race condition in approval polling for student registration flow to keep the seed module consistent with current role and validation rules.

## Verification

- Reviewed schema compatibility with existing migrations
- Checked related dashboard states for loading and error handling
