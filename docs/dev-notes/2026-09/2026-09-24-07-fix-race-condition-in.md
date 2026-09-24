# Fix race condition in approval polling

- Date: 2026-09-24
- Type: test
- Scope: auth
- Target: HOD approval queue

Applied fix race condition in approval polling for HOD approval queue to keep the auth module consistent with current role and validation rules.

## Verification

- Ran targeted tests for the affected workflow
- Confirmed form validation matches server-side constraints
