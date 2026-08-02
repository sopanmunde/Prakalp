# Fix race condition in approval polling

- Date: 2026-08-02
- Type: perf
- Scope: router
- Target: role-based navigation

Applied fix race condition in approval polling for role-based navigation to keep the router module consistent with current role and validation rules.

## Verification

- Ran targeted tests for the affected workflow
- Checked related dashboard states for loading and error handling
