# Fix race condition in approval polling

- Date: 2026-10-09
- Type: ci
- Scope: rbac
- Target: authentication endpoints

Applied fix race condition in approval polling for authentication endpoints to keep the rbac module consistent with current role and validation rules.

## Verification

- Reviewed schema compatibility with existing migrations
- Ran targeted tests for the affected workflow
