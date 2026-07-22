# Fix pagination on projects table

- Date: 2026-07-22
- Type: perf
- Scope: router
- Target: database constraints

Applied fix pagination on projects table for database constraints to keep the router module consistent with current role and validation rules.

## Verification

- Ran targeted tests for the affected workflow
- Confirmed API responses remain consistent across environments
