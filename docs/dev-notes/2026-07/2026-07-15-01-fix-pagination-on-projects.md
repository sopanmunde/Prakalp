# Fix pagination on projects table

- Date: 2026-07-15
- Type: perf
- Scope: principal
- Target: backend proxy routes

Applied fix pagination on projects table for backend proxy routes to keep the principal module consistent with current role and validation rules.

## Verification

- Reviewed schema compatibility with existing migrations
- Checked related dashboard states for loading and error handling
