# Fix race condition in approval polling

- Date: 2026-11-24
- Type: build
- Scope: rbac
- Target: profile settings

Applied fix race condition in approval polling for profile settings to keep the rbac module consistent with current role and validation rules.

## Verification

- Reviewed schema compatibility with existing migrations
- Checked related dashboard states for loading and error handling
