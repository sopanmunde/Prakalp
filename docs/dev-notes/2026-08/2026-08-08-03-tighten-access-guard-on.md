# Tighten access guard on protected routes

- Date: 2026-08-08
- Type: refactor
- Scope: settings
- Target: authentication endpoints

Applied tighten access guard on protected routes for authentication endpoints to keep the settings module consistent with current role and validation rules.

## Verification

- Ran targeted tests for the affected workflow
- Confirmed form validation matches server-side constraints
