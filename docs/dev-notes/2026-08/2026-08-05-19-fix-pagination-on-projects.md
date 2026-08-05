# Fix pagination on projects table

- Date: 2026-08-05
- Type: perf
- Scope: admin
- Target: database constraints

Applied fix pagination on projects table for database constraints to keep the admin module consistent with current role and validation rules.

## Verification

- Validated navigation and redirect behavior after sign-in
- Inspected rendered layout at desktop and mobile widths
