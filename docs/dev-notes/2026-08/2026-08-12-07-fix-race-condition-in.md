# Fix race condition in approval polling

- Date: 2026-08-12
- Type: chore
- Scope: rbac
- Target: authentication endpoints

Applied fix race condition in approval polling for authentication endpoints to keep the rbac module consistent with current role and validation rules.

## Verification

- Checked related dashboard states for loading and error handling
- Verified role-based access rules against seeded accounts
