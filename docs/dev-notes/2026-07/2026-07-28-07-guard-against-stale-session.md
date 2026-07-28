# Guard against stale session cookies

- Date: 2026-07-28
- Type: fix
- Scope: api
- Target: backend proxy routes

Applied guard against stale session cookies for backend proxy routes to keep the api module consistent with current role and validation rules.

## Verification

- Checked related dashboard states for loading and error handling
- Confirmed form validation matches server-side constraints
