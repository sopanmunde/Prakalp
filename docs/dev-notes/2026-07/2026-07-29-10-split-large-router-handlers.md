# Split large router handlers into helpers

- Date: 2026-07-29
- Type: feat
- Scope: db
- Target: analytics reporting

Applied split large router handlers into helpers for analytics reporting to keep the db module consistent with current role and validation rules.

## Verification

- Validated navigation and redirect behavior after sign-in
- Ran targeted tests for the affected workflow
