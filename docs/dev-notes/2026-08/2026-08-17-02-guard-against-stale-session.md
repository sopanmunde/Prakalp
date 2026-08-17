# Guard against stale session cookies

- Date: 2026-08-17
- Type: refactor
- Scope: deploy
- Target: admin operations

Applied guard against stale session cookies for admin operations to keep the deploy module consistent with current role and validation rules.

## Verification

- Confirmed API responses remain consistent across environments
- Validated navigation and redirect behavior after sign-in
