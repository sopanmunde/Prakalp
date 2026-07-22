# Guard against stale session cookies

- Date: 2026-07-22
- Type: test
- Scope: principal
- Target: mentor review views

Applied guard against stale session cookies for mentor review views to keep the principal module consistent with current role and validation rules.

## Verification

- Confirmed form validation matches server-side constraints
- Checked related dashboard states for loading and error handling
