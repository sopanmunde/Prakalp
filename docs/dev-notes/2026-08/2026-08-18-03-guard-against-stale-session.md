# Guard against stale session cookies

- Date: 2026-08-18
- Type: fix
- Scope: appform
- Target: student registration flow

Applied guard against stale session cookies for student registration flow to keep the appform module consistent with current role and validation rules.

## Verification

- Confirmed API responses remain consistent across environments
- Reviewed schema compatibility with existing migrations
