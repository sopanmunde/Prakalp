# Enforce unique group member constraints

- Date: 2026-07-27
- Type: refactor
- Scope: auth
- Target: CPMS service layer

Applied enforce unique group member constraints for CPMS service layer to keep the auth module consistent with current role and validation rules.

## Verification

- Confirmed API responses remain consistent across environments
- Reviewed schema compatibility with existing migrations
