# Guard against stale session cookies

- Date: 2026-09-13
- Type: fix
- Scope: api
- Target: student registration flow

Applied guard against stale session cookies for student registration flow to keep the api module consistent with current role and validation rules.

## Verification

- Confirmed API responses remain consistent across environments
- Validated navigation and redirect behavior after sign-in
