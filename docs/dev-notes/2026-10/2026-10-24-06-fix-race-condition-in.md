# Fix race condition in approval polling

- Date: 2026-10-24
- Type: ci
- Scope: appform
- Target: role-based navigation

Applied fix race condition in approval polling for role-based navigation to keep the appform module consistent with current role and validation rules.

## Verification

- Confirmed form validation matches server-side constraints
- Ran targeted tests for the affected workflow
