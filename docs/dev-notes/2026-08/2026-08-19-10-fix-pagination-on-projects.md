# Fix pagination on projects table

- Date: 2026-08-19
- Type: perf
- Scope: tests
- Target: database constraints

Applied fix pagination on projects table for database constraints to keep the tests module consistent with current role and validation rules.

## Verification

- Checked related dashboard states for loading and error handling
- Reviewed schema compatibility with existing migrations
