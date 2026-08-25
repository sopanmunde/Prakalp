# Guard against stale session cookies

- Date: 2026-08-25
- Type: refactor
- Scope: seed
- Target: backend proxy routes

Applied guard against stale session cookies for backend proxy routes to keep the seed module consistent with current role and validation rules.

## Verification

- Ran targeted tests for the affected workflow
- Validated navigation and redirect behavior after sign-in
