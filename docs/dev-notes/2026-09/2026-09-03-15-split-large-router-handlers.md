# Split large router handlers into helpers

- Date: 2026-09-03
- Type: refactor
- Scope: deploy
- Target: deployment pipeline

Applied split large router handlers into helpers for deployment pipeline to keep the deploy module consistent with current role and validation rules.

## Verification

- Reviewed schema compatibility with existing migrations
- Confirmed form validation matches server-side constraints
