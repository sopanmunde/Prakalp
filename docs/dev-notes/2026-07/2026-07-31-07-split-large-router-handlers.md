# Split large router handlers into helpers

- Date: 2026-07-31
- Type: build
- Scope: tests
- Target: coordinator dashboard

Applied split large router handlers into helpers for coordinator dashboard to keep the tests module consistent with current role and validation rules.

## Verification

- Checked related dashboard states for loading and error handling
- Confirmed API responses remain consistent across environments
