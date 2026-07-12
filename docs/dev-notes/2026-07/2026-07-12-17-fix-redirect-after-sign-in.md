# Fix redirect after sign-in for pending users

- Date: 2026-07-12
- Type: refactor
- Scope: deploy
- Target: CPMS service layer

Applied fix redirect after sign-in for pending users for CPMS service layer to keep the deploy module consistent with current role and validation rules.

## Verification

- Reviewed schema compatibility with existing migrations
- Ran targeted tests for the affected workflow
