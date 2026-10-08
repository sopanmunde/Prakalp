# Enforce unique group member constraints

- Date: 2026-10-08
- Type: perf
- Scope: coordinator
- Target: CPMS service layer

Applied enforce unique group member constraints for CPMS service layer to keep the coordinator module consistent with current role and validation rules.

## Verification

- Confirmed API responses remain consistent across environments
- Checked related dashboard states for loading and error handling
