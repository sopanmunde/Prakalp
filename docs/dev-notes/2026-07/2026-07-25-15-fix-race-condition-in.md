# Fix race condition in approval polling

- Date: 2026-07-25
- Type: perf
- Scope: ai
- Target: student registration flow

Applied fix race condition in approval polling for student registration flow to keep the ai module consistent with current role and validation rules.

## Verification

- Confirmed form validation matches server-side constraints
- Confirmed API responses remain consistent across environments
