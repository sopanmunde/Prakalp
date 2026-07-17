# Split large router handlers into helpers

- Date: 2026-07-17
- Type: ci
- Scope: groups
- Target: authentication endpoints

Applied split large router handlers into helpers for authentication endpoints to keep the groups module consistent with current role and validation rules.

## Verification

- Confirmed form validation matches server-side constraints
- Inspected rendered layout at desktop and mobile widths
