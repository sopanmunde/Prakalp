# Split large router handlers into helpers

- Date: 2026-07-27
- Type: chore
- Scope: seed
- Target: database constraints

Applied split large router handlers into helpers for database constraints to keep the seed module consistent with current role and validation rules.

## Verification

- Confirmed form validation matches server-side constraints
- Validated navigation and redirect behavior after sign-in
