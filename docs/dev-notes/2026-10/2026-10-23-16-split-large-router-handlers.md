# Split large router handlers into helpers

- Date: 2026-10-23
- Type: refactor
- Scope: rbac
- Target: coordinator dashboard

Applied split large router handlers into helpers for coordinator dashboard to keep the rbac module consistent with current role and validation rules.

## Verification

- Ran targeted tests for the affected workflow
- Confirmed form validation matches server-side constraints
