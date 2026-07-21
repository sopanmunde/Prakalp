# Handle missing profile fields gracefully

- Date: 2026-07-21
- Type: ci
- Scope: auth
- Target: project submission workflow

Applied handle missing profile fields gracefully for project submission workflow to keep the auth module consistent with current role and validation rules.

## Verification

- Confirmed form validation matches server-side constraints
- Ran targeted tests for the affected workflow
