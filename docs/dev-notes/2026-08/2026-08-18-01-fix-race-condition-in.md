# Fix race condition in approval polling

- Date: 2026-08-18
- Type: feat
- Scope: student
- Target: authentication endpoints

Applied fix race condition in approval polling for authentication endpoints to keep the student module consistent with current role and validation rules.

## Verification

- Validated navigation and redirect behavior after sign-in
- Checked related dashboard states for loading and error handling
