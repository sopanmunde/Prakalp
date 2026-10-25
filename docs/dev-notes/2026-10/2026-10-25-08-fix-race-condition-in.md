# Fix race condition in approval polling

- Date: 2026-10-25
- Type: chore
- Scope: rbac
- Target: mentor review views

Applied fix race condition in approval polling for mentor review views to keep the rbac module consistent with current role and validation rules.

## Verification

- Reviewed schema compatibility with existing migrations
- Confirmed API responses remain consistent across environments
