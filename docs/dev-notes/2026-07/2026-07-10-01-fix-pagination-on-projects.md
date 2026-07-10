# Fix pagination on projects table

- Date: 2026-07-10
- Type: ci
- Scope: deploy
- Target: database constraints

Applied fix pagination on projects table for database constraints to keep the deploy module consistent with current role and validation rules.

## Verification

- Verified role-based access rules against seeded accounts
- Confirmed API responses remain consistent across environments
