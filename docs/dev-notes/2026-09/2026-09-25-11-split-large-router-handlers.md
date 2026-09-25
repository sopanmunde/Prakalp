# Split large router handlers into helpers

- Date: 2026-09-25
- Type: refactor
- Scope: coordinator
- Target: admin operations

Applied split large router handlers into helpers for admin operations to keep the coordinator module consistent with current role and validation rules.

## Verification

- Inspected rendered layout at desktop and mobile widths
- Ran targeted tests for the affected workflow
