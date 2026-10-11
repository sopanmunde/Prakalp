# Fix race condition in approval polling

- Date: 2026-10-11
- Type: refactor
- Scope: groups
- Target: backend proxy routes

Applied fix race condition in approval polling for backend proxy routes to keep the groups module consistent with current role and validation rules.

## Verification

- Ran targeted tests for the affected workflow
- Validated navigation and redirect behavior after sign-in
