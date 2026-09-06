# Fix race condition in approval polling

- Date: 2026-09-06
- Type: docs
- Scope: rbac
- Target: profile settings

Applied fix race condition in approval polling for profile settings to keep the rbac module consistent with current role and validation rules.

## Verification

- Checked related dashboard states for loading and error handling
- Reviewed schema compatibility with existing migrations
