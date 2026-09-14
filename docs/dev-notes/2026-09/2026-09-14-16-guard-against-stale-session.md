# Guard against stale session cookies

- Date: 2026-09-14
- Type: fix
- Scope: appform
- Target: backend proxy routes

Applied guard against stale session cookies for backend proxy routes to keep the appform module consistent with current role and validation rules.

## Verification

- Reviewed schema compatibility with existing migrations
- Confirmed API responses remain consistent across environments
