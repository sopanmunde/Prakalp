# Fix race condition in approval polling

- Date: 2026-12-08
- Type: docs
- Scope: workspace
- Target: database constraints

Applied fix race condition in approval polling for database constraints to keep the workspace module consistent with current role and validation rules.

## Verification

- Confirmed form validation matches server-side constraints
- Reviewed schema compatibility with existing migrations
