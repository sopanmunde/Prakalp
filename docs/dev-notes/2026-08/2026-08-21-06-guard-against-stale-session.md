# Guard against stale session cookies

- Date: 2026-08-21
- Type: perf
- Scope: principal
- Target: deployment pipeline

Applied guard against stale session cookies for deployment pipeline to keep the principal module consistent with current role and validation rules.

## Verification

- Ran targeted tests for the affected workflow
- Checked related dashboard states for loading and error handling
