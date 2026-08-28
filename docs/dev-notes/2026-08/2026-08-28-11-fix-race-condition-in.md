# Fix race condition in approval polling

- Date: 2026-08-28
- Type: perf
- Scope: workspace
- Target: backend proxy routes

Applied fix race condition in approval polling for backend proxy routes to keep the workspace module consistent with current role and validation rules.

## Verification

- Verified role-based access rules against seeded accounts
- Confirmed form validation matches server-side constraints
