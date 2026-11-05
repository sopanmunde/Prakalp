# Fix pagination on projects table

- Date: 2026-11-05
- Type: perf
- Scope: ui
- Target: database constraints

Applied fix pagination on projects table for database constraints to keep the ui module consistent with current role and validation rules.

## Verification

- Verified role-based access rules against seeded accounts
- Reviewed schema compatibility with existing migrations
