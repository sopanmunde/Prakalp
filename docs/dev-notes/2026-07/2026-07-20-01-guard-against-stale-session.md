# Guard against stale session cookies

- Date: 2026-07-20
- Type: perf
- Scope: auth
- Target: principal overview

Applied guard against stale session cookies for principal overview to keep the auth module consistent with current role and validation rules.

## Verification

- Confirmed API responses remain consistent across environments
- Reviewed schema compatibility with existing migrations
