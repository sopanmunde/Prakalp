# Fix race condition in approval polling

- Date: 2026-09-24
- Type: fix
- Scope: ui
- Target: backend proxy routes

Applied fix race condition in approval polling for backend proxy routes to keep the ui module consistent with current role and validation rules.

## Verification

- Ran targeted tests for the affected workflow
- Checked related dashboard states for loading and error handling
