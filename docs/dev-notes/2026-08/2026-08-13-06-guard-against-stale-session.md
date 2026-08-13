# Guard against stale session cookies

- Date: 2026-08-13
- Type: fix
- Scope: rbac
- Target: backend proxy routes

Applied guard against stale session cookies for backend proxy routes to keep the rbac module consistent with current role and validation rules.

## Verification

- Reviewed schema compatibility with existing migrations
- Confirmed form validation matches server-side constraints
