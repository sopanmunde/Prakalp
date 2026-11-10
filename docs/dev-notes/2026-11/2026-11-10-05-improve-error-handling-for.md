# Improve error handling for unauthorized access

- Date: 2026-11-10
- Type: perf
- Scope: rbac
- Target: HOD approval queue

Applied improve error handling for unauthorized access for HOD approval queue to keep the rbac module consistent with current role and validation rules.

## Verification

- Confirmed form validation matches server-side constraints
- Checked related dashboard states for loading and error handling
